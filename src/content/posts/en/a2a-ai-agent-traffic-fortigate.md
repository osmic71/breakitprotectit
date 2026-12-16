---
title: "I Watched Two AI Agents Talk Through My Firewall (and Read What They Said)"
description: "How to detect A2A traffic between AI agents with FortiOS 8 Application Control, what ends up in the log, and how to cut it off when it isn't authorized."
publishDate: 2026-12-21
categoria: secops
translationKey: a2a-agentes-fortigate
serie: "AI Agent Security"
parte: 1
nivel: intermedio
productos: [FortiGate]
tldr:
  - "AI agents already talk to each other with A2A, a JSON-RPC protocol that runs over HTTP and rarely on a standard port."
  - "FortiOS 8 recognizes it as <code>Protocol.A2A.Message</code> and, with extended logging, stores the method and the full message text."
  - "That gives the SOC visibility and a policy to cut off agents nobody approved."
probado:
  fecha: 2026-11-21
  versiones: ["FortiOS 8.0.2", "APDB 38.00341"]
  tiempo: "40 min"
  licencias: "Application Control (FortiGuard)"
attack: [T1071.001]
tags: [FortiGate, FortiOS 8, A2A, AI agents, Application Control, Logs]
draft: true
---

## Hypothesis and use case

A year ago the question was which employees use ChatGPT. Today the uncomfortable question is different: **which AI agents run inside the network, and who are they talking to?**

Agents no longer talk only to a model. They also hand tasks to each other with **A2A (Agent2Agent)**, an open protocol based on JSON-RPC over HTTP. A purchasing agent asks an inventory agent for something, which in turn queries another one. If one of those agents belongs to a third party, or someone deployed it without going through security, information can leave through that channel without anyone noticing.

The lab hypothesis is simple: **if an agent sends an A2A message through the FortiGate, I should be able to see it in the log, know what it asked for, and cut it off if it isn't authorized.**

## Lab and data source

| Element | Detail |
|---|---|
| Firewall | FortiGate-VM running FortiOS 8.0.2 |
| Signatures | Application Control (APDB 38.00341, GenAI signatures 38.00340) |
| Client | Agent sending `message/send` over HTTP |
| Server | A2A agent listening on **TCP 9000**, a non-standard port |
| Data source | FortiGate Application Control log (`app-ctrl`) |

I used port 9000 on purpose. No real agent will bother using 443 unless someone requires it, and a port-based rule would miss it.

<!-- CAPTURA: diagrama del lab (cliente → FortiGate → agente A2A en 9000) -->

## Break it

The "attack" here isn't an exploit: it's an agent doing its job without anyone authorizing it. I sent the server agent a normal A2A message, the kind any orchestrator would send:

```json title="A2A message (message/send)"
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "message/send",
  "params": {
    "message": {
      "role": "user",
      "parts": [{ "kind": "text", "text": "Summarize the quarterly sales report" }]
    }
  }
}
```

With the default policy, which only allows and logs the session, the FortiGate let the traffic through and the log showed just a TCP connection to port 9000. To the SOC analyst it was just more web traffic, with nothing to set it apart.

## Watch it

### Before you start: make sure the signatures exist

This one cost me an afternoon. In FortiOS 8, Application Control signatures, including the generative AI ones, **are only downloaded if an Application Control profile is applied to some policy**. Without that, `execute update-now` replies "UPDATE successful" and the signatures stay at factory level.

```text title="FortiGate CLI"
diagnose autoupdate versions | grep -A2 "Application Definitions"
```

What you should see: a 38.x version, not 6.x. If you see the factory one, first apply the profile to a policy and run `execute update-now` again.

### The Application Control profile

In the GUI: *Security Profiles > Application Control > Create New*. What matters:

- Add an entry for the **GenAI** category with the **Monitor** action (in the CLI, `pass` with `log enable`).
- Turn on **extended logging**. Without it, the message fields don't show up.

```text title="FortiGate CLI"
config application list
    edit "ai-agents"
        set extended-log enable
        config entries
            edit 1
                set category <GENAI_ID>
                set action pass
                set log enable
            next
        end
    next
end
```

You can see the GenAI category ID with `set category ?` inside the entry. <!-- VERIFICAR: ID de la categoría GenAI en 8.0.2 -->

Apply the profile to the policy the traffic crosses. Deep SSL inspection wasn't needed because the agent spoke plain HTTP. If your agents use HTTPS, you do need it to see the content.

### What ends up in the log

I repeated the same message. This time the Application Control log showed this (trimmed):

```text title="app-ctrl log (trimmed)"
app="Protocol.A2A.Message" appcat="GenAI" usecase="Utility_Tools"
aimethod="message/send"
aimessage="Summarize the quarterly sales report"
agent="<client User-Agent>" hostname="10.10.20.50" dstport=9000
```

Three fields change the SOC's job:

- **`app="Protocol.A2A.Message"`**: the FortiGate recognizes the protocol even on a port that isn't its own.
- **`aimethod`**: which operation the agent requested.
- **`aimessage`**: **the full message text**. It's exactly what an investigation needs, which is also why it's sensitive data worth protecting.

Each session also leaves an `HTTP.BROWSER` row. That's normal and doesn't mean there's a second agent.

<!-- CAPTURA: Log & Report > Security Events > Application Control con la fila Protocol.A2A.Message -->

To filter from the CLI:

```text title="FortiGate CLI"
execute log filter category 10
execute log filter field dstport 9000
execute log display
```

## Detection logic

The SOC rule comes from those fields:

| Condition | Severity | Why |
|---|---|---|
| `app = Protocol.A2A.Message` to a destination outside the approved agent inventory | High | Unauthorized or third-party agent |
| `aimessage` contains sensitive-data terms (customers, salaries, credentials) | High | Possible data leaving through an agent |
| A2A from a user endpoint rather than a server | Medium | Agent installed outside the IT process |
| A2A on a port other than the ones published by the owning team | Medium | Service deployed without registration |

## Tests

| Test | Expected | Result |
|---|---|---|
| Legitimate `message/send` to the approved agent | Log with `aimethod` and `aimessage`, no alert | Passed |
| Same message to an unregistered agent | High-severity alert | Passed |
| Normal HTTP traffic to port 9000 | Only `HTTP.BROWSER`, no `Protocol.A2A.Message` | Passed |

## False positives and tuning

The most common false positive is your own orchestrator. Before alerting, build an **inventory of approved agents** (source, destination, port and owner) and exclude them from the "unknown agent" rule. Don't exclude them from the sensitive-data rule: an approved agent can leak information too.

## Triage

1. Is the destination in the approved agent inventory? If not, find the owner of the source machine.
2. Read `aimessage`: what did one agent ask the other? Does it move customer data or credentials?
3. Check `agent` (User-Agent) to learn which framework or library sent it.
4. If there's no owner and no justification, apply the block policy and open a case.

## Protect it

Visibility without control only helps you document the incident. For unauthorized agents I created a **deny** policy with *Send ICMP/TCP reset* enabled (`send-deny-packet enable`):

```text title="FortiGate CLI"
config firewall policy
    edit 0
        set name "Block unauthorized A2A"
        set srcintf "port1"
        set dstintf "port2"
        set srcaddr "all"
        set dstaddr "Unapproved-agents"
        set action deny
        set schedule "always"
        set service "A2A-9000"
        set send-deny-packet enable
        set logtraffic all
    next
end
```

Mind how it looks from the agent's side: the client gets **"connection refused"**, because the reset answers the first SYN, not the middle of the conversation. Whoever debugs the agent will think the service is down. Let the development team know so they don't spend hours hunting for a bug in their code.

## Metrics and blind spots

- **Useful metrics:** distinct agents seen per week, the share of them in the approved inventory, and messages containing sensitive data.
- **Blind spots:** A2A over HTTPS without SSL inspection (you see the session, not the message), and agents talking to each other on the same server without crossing the firewall.
- **Privacy:** `aimessage` stores text that may contain personal data. Decide who can read those logs and how long they're kept.

In the next post of the series I move from watching to blocking: what happens when the attack travels **inside** the MCP JSON, and why factory IPS signatures don't see it.

## References

- [FortiOS 8.0 Administration Guide: Application Control](https://docs.fortinet.com/product/fortigate/8.0)
- [A2A (Agent2Agent) protocol](https://a2a-protocol.org/)
- [MITRE ATT&CK T1071.001: Application Layer Protocol: Web Protocols](https://attack.mitre.org/techniques/T1071/001/)
