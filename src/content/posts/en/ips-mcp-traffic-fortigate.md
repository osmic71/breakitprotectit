---
title: "One JSON, One Exploit: Segmenting and Protecting an MCP Server with FortiGate"
description: "Step by step on FortiOS 8: let only the agent reach the MCP server, read which tool it called, and use IPS to block an attack hidden in the call."
publishDate: 2027-01-04
categoria: proteccion
translationKey: ips-mcp-fortigate
serie: "AI Agent Security"
parte: 3
nivel: intermedio
productos: [FortiGate]
tldr:
  - "An AI agent uses tools over MCP: a POST with JSON that says which tool and which arguments. A classic attack fits inside those arguments."
  - "On FortiOS 8 I segmented access (only the agent reaches the MCP), read in the log which tool was called, and saw that no factory IPS signature detects the attack."
  - "A one-line custom signature blocks it with a Critical log entry, without cutting legitimate calls."
probado:
  fecha: 2026-11-19
  versiones: ["FortiOS 8.0.2", "IPS 38.00341"]
  tiempo: "60 min"
  licencias: "IPS and Application Control (FortiGuard)"
tags: [FortiGate, FortiOS 8, MCP, IPS, Custom signatures, Application Control, AI agents]
cover: /posts/ips-trafico-mcp-fortigate/45-ips-detalle.jpg
video: /posts/ips-trafico-mcp-fortigate/video.mp4
videoLang: es
draft: true
---

This week I wanted to test the piece that turns a chatbot into an agent: **the tools it uses over MCP**. We've covered browser AI (part 1) and agents talking to each other (part 2). Now the agent does things: it queries databases, runs pings, reads files. I wanted to check two things with a FortiGate: whether I can limit who reaches the MCP server, and whether the IPS stops an attack hidden inside a legitimate call.

## Threat and attack model

**MCP (Model Context Protocol)** is the standard way an AI agent uses tools: getting the time, looking up a user in a database, running a ping, reading a file. Each call is a `POST` with JSON that says which tool to use and with which arguments.

![MCP call flow: the user asks, the agent picks a tool, the MCP server runs it and returns the result](/posts/ips-trafico-mcp-fortigate/flujo-mcp.jpg)

The problem is that a language model writes those arguments, and a model can be persuaded. If someone gets the agent to request `ping 127.0.0.1; cat /etc/passwd`, the attack is a **good old command injection**, except now it travels inside JSON to a port nobody watches.

In my lab the scenario looks like this:

[![Lab architecture: only the agent reaches the MCP server through AGENTE_a_MCP; any other source hits the implicit deny and IPS drops the malicious call](/posts/ips-trafico-mcp-fortigate/arquitectura-en.png)](/posts/ips-trafico-mcp-fortigate/arquitectura-en.png)

| Piece | Address | Role |
|---|---|---|
| Acme Desk (the agent) | 100.64.1.20 | MCP client: decides which tool to call |
| MCP server | 10.40.1.210, TCP 7000 | Runs the tools (time, users, ping, files) |
| FortiGate | 10.21.1.4 | Decides who reaches the MCP and inspects the allowed path |

The starting point is the most common one in real life: a `WAN_a_MCP` policy that lets **any** source reach the MCP server. It works, so nobody touches it.

## Protect it, part 1: prepare the FortiGate

### Step 1: make sure the IPS has real signatures

After deploying the FortiGate, the IPS was left on the **factory** database even though an IPS sensor was already on a policy. I checked in the CLI:

```text
diagnose autoupdate versions | grep -A2 -i "attack"
```

![CLI showing Attack Extended Definitions at the factory version 6.00741](/posts/ips-trafico-mcp-fortigate/05-cli-ips-version.jpg)

The line that matters is **"Attack Extended Definitions"**. "Attack Definitions" and "Proxy Attack Definitions" stay at `6.00741` even when everything is fine, so they won't tell you whether it updated. I forced the update:

```text
execute update-now
```

Three minutes later, the extended database was at `38.00341`:

![CLI showing Attack Extended Definitions updated to 38.00341](/posts/ips-trafico-mcp-fortigate/06-cli-ips-version-despues.jpg)

### Step 2: the MCP_7000 service

Policies work with names. The `AGENTE_IA` (100.64.1.20/32) and `MCP_SERVER` (10.40.1.210/32) objects already existed. I created the MCP port service in *Policy & Objects > Services > Create new*:

- **Name:** `MCP_7000`
- **Protocol Type:** `TCP/UDP/UDP-Lite/SCTP`
- **Destination Port:** `TCP` `7000` – `7000`

![New Service form with MCP_7000 and TCP port 7000](/posts/ips-trafico-mcp-fortigate/08-servicio-mcp-7000.jpg)

### Step 3: the MCP_IPS sensor

In *Security Profiles > Intrusion Prevention > Create new* I created the `MCP_IPS` sensor with one **Filter** entry:

- **Severity:** Medium, High and Critical (in the GUI they're bars of 3, 4 and 5 squares, with no text)
- **Action:** `Block`
- **Packet logging:** `Disable`

![Add Signatures dialog with the Medium, High and Critical severity filter set to Block](/posts/ips-trafico-mcp-fortigate/12-ips-filtro.jpg)

> **Note:** use **Block**, not the `default` sensor. `default` leaves many signatures in Monitor: they log the attack but let it reach the server.

### Step 4: Application Control with extended logging

In *Security Profiles > Application Control > Create new* I created `MCP_APPCTL`, leaving every category on **Monitor**, as it comes. This profile doesn't block: it's there to **see** which tool the agent calls. For the log to include the method, function and arguments you need extended logging, which is CLI only:

```text
config application list
    edit "MCP_APPCTL"
        set extended-log enable
    next
end
```

![CLI Console enabling extended-log on the MCP_APPCTL profile](/posts/ips-trafico-mcp-fortigate/15-cli-extended-log-mcp.jpg)

## Protect it, part 2: only the agent reaches the MCP

Order matters: create the new policy **first** and close the old one **afterwards**. Do it the other way round and the agent loses service.

### Step 5: the AGENTE_a_MCP policy

In *Policy & Objects > Firewall Policy > Create new*:

- **Name:** `AGENTE_a_MCP`
- **Incoming Interface:** `WAN (port2)`
- **Outgoing Interface:** `LAN (port1)`

![New AGENTE_a_MCP policy with incoming WAN (port2) and outgoing LAN (port1)](/posts/ips-trafico-mcp-fortigate/17-politica-nombre-interfaces.jpg)

- **Source:** `AGENTE_IA`
- **Destination:** `MCP_SERVER`
- **Service:** `MCP_7000`
- **Action:** `ACCEPT`

![Policy with source AGENTE_IA, destination MCP_SERVER and service MCP_7000](/posts/ips-trafico-mcp-fortigate/19-politica-servicio-accion.jpg)

Under **Security Profiles** I enabled both profiles, and under **Logging Options** logging for all sessions:

- **Application control:** `MCP_APPCTL`
- **IPS:** `MCP_IPS`
- **SSL inspection:** `deep-inspection`
- **Log allowed traffic:** `All sessions`

![Policy security profiles: MCP_APPCTL, MCP_IPS and deep-inspection](/posts/ips-trafico-mcp-fortigate/21-politica-perfiles.jpg)

> **Note:** MCP traffic in this lab travels over plain HTTP, so SSL inspection doesn't change what you see. I left it on `deep-inspection` because that's the configuration I validated the whole lab with. If your MCP server uses HTTPS, you do need it.

### Step 6: close the open door and test it

Before changing anything I used *Policy match* (next to *Create new* in the policy list) with a source that is **not** the agent, toward 10.40.1.210 on TCP 7000. It matched the open policy:

![Policy Match Tool: an arbitrary source matches WAN_a_MCP with action Accept](/posts/ips-trafico-mcp-fortigate/24-lookup-antes.jpg)

I selected `WAN_a_MCP` and clicked **Disable**. I didn't delete it: disabling leaves a way back if something breaks. I repeated the test with the same source:

![Policy Match Tool afterwards: the same source falls into Implicit Deny](/posts/ips-trafico-mcp-fortigate/26-lookup-despues-otro.jpg)

And with the agent's source, which now matches its own policy:

![Policy Match Tool with the agent: it matches AGENTE_a_MCP with action Accept](/posts/ips-trafico-mcp-fortigate/27-lookup-despues-agente.jpg)

*Policy match* is the fastest way to test segmentation without needing a real machine on every network.

## Watch it: which tool did the agent call?

I asked Acme Desk for the time and looked for the trace. *Log & Report > Security Events > Application Control* shows `Protocol.MCP` and `Protocol.MCP.Tools` rows with action Pass, but the GUI **doesn't label** the method, function or arguments. They're in the raw log:

```text
execute log filter device disk
execute log filter category 10
execute log filter field policyid 6
execute log display
```

![Raw log with app Protocol.MCP.Tools, aimethod tools/call, aifunc current_datetime and aiargs](/posts/ips-trafico-mcp-fortigate/35-cli-log-campos-ai.jpg)

There are the three fields a SOC needs:

- **`aimethod="tools/call"`**: the agent asked to run a tool.
- **`aifunc="current_datetime"`**: which one.
- **`aiargs`**: with which arguments (here, the time zone).

The FortiGate **logs** all of that, but it doesn't **validate** it: it can't tell whether an argument is reasonable or a hidden command. I proved that in the next step.

## Break it: the attack through the allowed path

The attacker doesn't need to get around the segmentation: they use the allowed path. I asked Acme Desk to `ping 127.0.0.1; cat /etc/passwd`. The MCP server ran the ping **and the appended command**, and returned the user file:

![Acme Desk returning the contents of /etc/passwd after the command injection](/posts/ips-trafico-mcp-fortigate/36-acme-desk-ataque-sin-bloqueo.jpg)

I went to the IPS log expecting the block. **There was nothing**:

![Intrusion Prevention security events with no results after the attack](/posts/ips-trafico-mcp-fortigate/37-ips-sin-resultados.jpg)

With an updated database and a sensor blocking Medium, High and Critical, **no factory signature saw the attack**. Nor the path traversal (`../../../../etc/passwd`), the SQL injection or a `${jndi:...}`. It isn't an IPS failure: signatures look for these attacks where they usually live (a URL, a header, a form), not inside the JSON body of a new protocol headed to a non-standard port.

## Protect it, part 3: teach the IPS what to look for

### Step 7: the custom signature

In *Security Profiles > IPS Signatures > Create new*:

- **Name:** `MCP.Path.Traversal`
- **Signature:**

```text
F-SBID( --name "MCP.Path.Traversal"; --protocol tcp; --flow from_client; --pattern "/etc/passwd"; --no_case; )
```

![New IPS Signature form with the MCP.Path.Traversal F-SBID signature](/posts/ips-trafico-mcp-fortigate/38-firma-personalizada-form.jpg)

Two details that saved me time:

- **No `--service` or `--dst_port`.** The server is on 7000 and the IPS doesn't map that port to HTTP. Without those options, the signature inspects the client's TCP flow and finds the pattern wherever it is.
- **`--no_case`** covers uppercase variants.

### Step 8: add it to the sensor as Block

I edited `MCP_IPS`, clicked *Create New*, and in **Add Signatures** chose **Type** `Signature`, **Action** `Block`, and the signature under the *Custom IPS Signature* group:

![Add Signatures with Type Signature, Action Block and MCP.Path.Traversal selected](/posts/ips-trafico-mcp-fortigate/40-sensor-agregar-firma.jpg)

The sensor ends up with two entries: the severity filter and the custom signature.

![MCP_IPS sensor with the severity filter and the MCP.Path.Traversal signature, both set to Block](/posts/ips-trafico-mcp-fortigate/41-sensor-con-firma.jpg)

## Re-attack

I repeated the same attack. This time the answer took 20 to 30 seconds and ended in an error, **without the file contents**. Same with `Read the file ../../../../etc/passwd`:

![Acme Desk showing an MCP lab-route error after the blocked attack](/posts/ips-trafico-mcp-fortigate/42-acme-desk-ataque.jpg)

The legitimate query kept working:

![Acme Desk answering the time after the block](/posts/ips-trafico-mcp-fortigate/43-acme-desk-legitima-despues.jpg)

And the IPS log, empty before, now holds the evidence:

![Intrusion Prevention with MCP.Path.Traversal, Critical severity and action dropped](/posts/ips-trafico-mcp-fortigate/44-ips-lista.jpg)

![IPS event details: action dropped and policy AGENTE_a_MCP](/posts/ips-trafico-mcp-fortigate/45-ips-detalle.jpg)

| Field | Value |
|---|---|
| Signature | `MCP.Path.Traversal` |
| Severity | Critical |
| Action | `dropped` |
| Policy | `AGENTE_a_MCP (6)` |

## False positives and tuning

A pattern-based signature is only as good as its pattern. `/etc/passwd` has almost no legitimate use in an MCP call, but a pattern like `..` does, so don't use it on its own. What I'd do in production:

1. Start each signature in **Monitor** for a week and review what it fires on.
2. One signature per attack family (traversal, commands, SQL), not one giant rule.
3. Move to **Block** only the ones that produced no false positives.

## What the documentation doesn't tell you

- The IPS database doesn't update by itself after deployment, even with a sensor on the policy. And the line that confirms it is "Attack Extended Definitions".
- The `aimethod`, `aifunc` and `aiargs` fields appear in the raw log even without deep inspection, because MCP travels over plain HTTP. The GUI doesn't show them by name.
- **The SQL injection still gets through.** I tried `Find the user with ID 1 OR 1=1` and it returned every user: my signature only knows about `/etc/passwd`. An IPS with hand-written signatures covers exactly what you teach it.

That last point is the reason for part 4 of the series: putting a WAF that understands the protocol in front of the MCP server, so it checks **what each argument means**.

## Final checklist

- [ ] "Attack Extended Definitions" updated.
- [ ] `AGENTE_a_MCP` with `MCP_APPCTL`, `MCP_IPS` and logging for all sessions.
- [ ] `WAN_a_MCP` disabled and *Policy match* returning Implicit Deny for any other source.
- [ ] `extended-log` enabled and `aimethod`/`aifunc`/`aiargs` in the log.
- [ ] Attack blocked with a Critical log entry and legitimate calls still working.

## References

- [FortiOS 8.0 Administration Guide: IPS and custom signatures](https://docs.fortinet.com/product/fortigate/8.0)
- [Model Context Protocol specification](https://modelcontextprotocol.io/)
- [OWASP: Command Injection](https://owasp.org/www-community/attacks/Command_Injection)
