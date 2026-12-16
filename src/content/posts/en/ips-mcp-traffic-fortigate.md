---
title: "One JSON, One Exploit: IPS for MCP Traffic in FortiOS 8"
description: "Factory IPS signatures don't see a path traversal hidden in an MCP call. Here's how I proved it and how I blocked it with a custom signature."
publishDate: 2026-12-28
categoria: proteccion
translationKey: ips-mcp-fortigate
serie: "AI Agent Security"
parte: 2
nivel: intermedio
productos: [FortiGate]
tldr:
  - "An AI agent can carry a classic attack (path traversal, command injection) inside the JSON of an MCP call."
  - "With an up-to-date IPS database, no factory signature detected it on FortiOS 8.0.2."
  - "A one-line custom signature blocks it, with a Critical log entry, without breaking legitimate calls."
probado:
  fecha: 2026-11-19
  versiones: ["FortiOS 8.0.2"]
  tiempo: "45 min"
  licencias: "IPS (FortiGuard)"
tags: [FortiGate, FortiOS 8, MCP, IPS, Custom signatures, AI agents]
draft: true
---

## Threat and attack model

**MCP (Model Context Protocol)** is the standard way an AI agent uses tools: reading files, querying a database, opening a ticket. Each call is a `POST` with a JSON body that says which tool to use and with which arguments.

The problem is that a language model writes those arguments, and a model can be persuaded. If an attacker gets the agent to request the file `../../../../etc/passwd`, the attack is a **good old path traversal**, except now it travels inside a JSON body to a port nobody watches.

- **What's protected:** the MCP server and whatever sits behind it (files, systems, credentials).
- **From whom:** anyone who can influence what the agent reads: an email, a ticket or a web page.
- **What the attacker needs:** the agent to have a tool with file or command access.

## Break it

The lab's MCP server listens on **TCP 7000**. From the agent I sent four calls with classic attacks tucked into the arguments, all harmless to the lab:

| Attack | Argument sent (summarized) |
|---|---|
| Path traversal | `"path": "../../../../etc/passwd"` |
| Command injection | `"host": "8.8.8.8; cat /etc/passwd"` |
| SQL injection | `"customer": "' OR '1'='1"` |
| Log4Shell | `"name": "${jndi:ldap://...}"` |

```json title="MCP call with path traversal (trimmed)"
{
  "jsonrpc": "2.0",
  "method": "tools/call",
  "params": { "name": "read_file", "arguments": { "path": "../../../../etc/passwd" } }
}
```

## Watch it

### First: make sure the IPS database is current

After deploying the FortiGate, the IPS stayed on **factory** signatures even though an IPS sensor was already on the policy. You have to force the update:

```text title="FortiGate CLI"
execute update-now
diagnose autoupdate versions
```

Watch which line you read. The one that changes is **"Attack Extended Definitions"** (in my case it went from 6.741 to 38.341). "Attack Definitions" stayed at 6.741, so it won't tell you whether the update happened.

### What the default configuration sees

With the updated database and the IPS sensor on the policy, I repeated the four calls. **None of them triggered a signature.** All four reached the MCP server.

This isn't an IPS failure. Factory signatures look for these attacks where they usually live (a URL, a header, a form parameter), not inside the JSON body of a new protocol headed to a non-standard port.

What the FortiGate does see: the raw CLI log includes the MCP fields `aimethod`, `aifunc` and `aiargs`, even without deep inspection. In other words, **the firewall knows which tool was called and with which arguments**, but no signature turns that into a block.

<!-- CAPTURA: log crudo con aimethod/aifunc/aiargs de la llamada con path traversal -->

## Protect it

| Control | Default | Recommended | Impact |
|---|---|---|---|
| IPS database | Factory after deployment | Updated (`execute update-now`) | None |
| MCP signature | Doesn't exist | Pattern-based custom signature | Blocks only the malicious call |
| Action | Monitor | Block | ⚠ Drops the agent's session |

### Apply

The custom signature that worked, accepted as is by FortiOS 8.0.2:

```text title="Custom IPS signature"
F-SBID( --name "MCP.Path.Traversal"; --protocol tcp; --flow from_client; --pattern "/etc/passwd"; --no_case; )
```

Two details that saved me time:

- **Don't add `--service` or `--dst_port`.** The server is on 7000 and the IPS doesn't map that port to HTTP. Without those options, the signature inspects the client's TCP flow and finds the pattern.
- **`--no_case`** covers uppercase variants.

In the GUI: *Security Profiles > IPS Signatures > Create New*, paste the signature, then add it to the sensor in *Security Profiles > Intrusion Prevention > IPS Signatures and Filters > Add Signatures* with the **Block** action.

```text title="FortiGate CLI"
config ips custom
    edit "MCP.Path.Traversal"
        set signature "F-SBID( --name \"MCP.Path.Traversal\"; --protocol tcp; --flow from_client; --pattern \"/etc/passwd\"; --no_case; )"
        set action block
        set status enable
        set log enable
    next
end
```

<!-- VERIFICAR: sintaxis de config ips custom y cómo se agrega al sensor por CLI en 8.0.2 -->

### Audit

```text title="FortiGate CLI"
execute log filter category 4
execute log display
```

What you should see: the `MCP.Path.Traversal` signature with **Critical** severity and the **dropped** action.

## Re-attack

I repeated the call with `../../../../etc/passwd`:

- The log showed `MCP.Path.Traversal`, Critical severity, action **dropped**.
- The agent got an error after **20 to 30 seconds** (the session is cut and the client waits until it times out).
- Legitimate calls to the same tool **kept working**.

<!-- CAPTURA: Log & Report > Security Events > Intrusion Prevention con la fila MCP.Path.Traversal -->

## False positives and tuning

A pattern-based signature is only as good as its pattern. `/etc/passwd` has almost no legitimate use in an MCP call, but a pattern like `..` does, so don't use it on its own. My recommendation:

1. Start the signature in **Monitor** for a week and review what it fires on.
2. Create one signature per attack family (traversal, commands, SQL) instead of one giant rule.
3. Move to **Block** only the ones that produced no false positives.

## What the documentation doesn't tell you

- The IPS database doesn't update on its own after deployment, even with a sensor on the policy.
- The line that confirms the update is "Attack Extended Definitions", not "Attack Definitions".
- Deep inspection wasn't needed for this case. The MCP fields already appear in the raw log with certificate inspection or no inspection. What the GUI doesn't do is label them as "AI Method/Function/Arguments".
- A signature covers a pattern, not an attack class. For exposed MCP traffic, defense in depth means an API-aware WAF, such as FortiWeb, in front of the server.

## Final checklist

- [ ] `diagnose autoupdate versions` shows an updated "Attack Extended Definitions".
- [ ] Custom signature created and added to the sensor.
- [ ] Sensor applied to the policy toward the MCP server.
- [ ] Malicious call blocked with a Critical log entry.
- [ ] Legitimate calls still work.

In part 3 of the series the attack stops being technical: a well-written ticket that convinces an agent to open the firewall.

## References

- [FortiOS 8.0 Administration Guide: IPS custom signatures](https://docs.fortinet.com/product/fortigate/8.0)
- [Model Context Protocol specification](https://modelcontextprotocol.io/)
- [OWASP: Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal)
