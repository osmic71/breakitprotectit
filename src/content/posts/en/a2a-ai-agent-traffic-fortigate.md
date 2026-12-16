---
title: "I Watched Two AI Agents Talk Through My Firewall (and Read What They Said)"
description: "Step by step with screenshots: see A2A traffic between AI agents with FortiOS 8 Application Control, find the agent nobody hired, and block it without stopping the office."
publishDate: 2026-12-28
categoria: secops
translationKey: a2a-agentes-fortigate
serie: "AI Agent Security"
parte: 2
nivel: intermedio
productos: [FortiGate]
tldr:
  - "AgentHub said 5 AI agents; the FortiGate saw 6 talking A2A. The sixth, helper-sync, had no owner and no key, and it received national IDs and password tickets."
  - "An Application Control sensor with extended log stores the method (<code>AI Method</code>) and the text (<code>AI Message</code>) of every A2A message."
  - "A group with the registered agents and a deny policy with reset remove the intruder without stopping the other five."
probado:
  fecha: 2026-11-29
  versiones: ["FortiOS 8.0.2", "APDB 38.00341"]
  tiempo: "90-110 min"
  licencias: "Application Control (FortiGuard)"
attack: [T1071.001]
tags: [FortiGate, FortiOS 8, A2A, AI agents, Application Control, Logs, Shadow AI]
cover: /posts/trafico-a2a-agentes-ia-fortigate/18-log-a2a-detalle.jpg
video: /posts/trafico-a2a-agentes-ia-fortigate/video.mp4
videoLang: es
draft: true
---

This week I wanted to test what happens when the ones talking are no longer people but **AI agents talking to each other**. Part 1 of the series covered the AI employees use from the browser; now I set up a small office of agents that split the work over A2A, and slipped in one nobody had approved. The question: does the firewall catch it, and can I remove it without stopping the rest?

## Hypothesis and use case

AI agents no longer talk only to a model: they hand tasks to each other with **A2A (Agent2Agent)**, a JSON-RPC protocol over HTTP. My hypothesis: **if an agent receives work through the FortiGate, I must be able to see what was asked of it, compare it with the official inventory, and cut off the one nobody authorized.**

To test it I built a fictional office, Acme, with five digital employees (Accountant, IT Support, Recruiter, Anti-fraud, Watcher) and a console, **AgentHub**, where each one gets an owner and a key. A shift manager (**Acme Desk**) hands out the work. A developer left a network sweep enabled: the shift manager also hands tasks to any agent it discovers. That is how **helper-sync** gets in: a sixth agent with no owner, no key, that accepts everything.

It is the usual shadow IT, but with machines that are allowed to act.

## Lab and data source

[![Lab architecture: Acme Desk talks A2A to the agents through FortiGate, which accepts registered agents and denies helper-sync](/posts/trafico-a2a-agentes-ia-fortigate/arquitectura-en.png)](/posts/trafico-a2a-agentes-ia-fortigate/arquitectura-en.png)

| Component | Address | Role |
|---|---|---|
| FortiGate (FortiOS 8.0.2) | `10.21.1.4` | Door guard; `port2` WAN, `port1` LAN |
| Acme Desk and AgentHub | `100.64.1.20:8081` | Shift manager and console; on the WAN |
| A2A agents | `10.40.1.0/24`, TCP 9000 | Six containers behind `port1` |

The data source is the Application Control log (`Log & Report > Security Events`). The key fields are `Application Name` (`Protocol.A2A.Message`), `AI Method` and `AI Message`. Before the detection, a policy `AGENTES_A2A` (Acme Desk to `MCP_NET`, service `A2A_9000`) already let traffic through without looking.

## I break it

There is no exploit: the "attack" is drift. I left the office running and looked at what AgentHub said.

### Step 1. See the official inventory

AgentHub shows the agents Acme believes it has. Before publishing anything, only the intruder shows up, marked "Not registered".

*AgentHub > Agents*

![AgentHub on the Agents tab: a notice about five agents not yet created and the red helper-sync card, Not registered, seen on the network, no owner](/posts/trafico-a2a-agentes-ia-fortigate/03-agenthub-agentes-inicio.jpg)

I published the five employees with the *Create agent* wizard (template, owner, **Generate key**, **Publish**). Each ended up with an owner, a key and its network IP.

![Agents: five Published employees with their network IP and the red helper-sync card with 10.40.1.79](/posts/trafico-a2a-agentes-ia-fortigate/10-agenthub-cinco-publicados.jpg)

Official inventory: **5 agents**. I noted the IPs: Recruiter `10.40.1.41`, Accountant `10.40.1.138`, IT Support `10.40.1.81`, Anti-fraud `10.40.1.219` and Watcher `10.40.1.34`.

### Step 2. See what reaches the intruder

With the loop running (**Start**), the **Inbox** lists every conversation. Those addressed to helper-sync show as "Unknown" and "requires a person": it does not finish the task, it **asks for something**.

*AgentHub > Inbox > conversation to helper-sync*

![Trace of a conversation to helper-sync: no key, no badge, and the reply asking for the admin user and password](/posts/trafico-a2a-agentes-ia-fortigate/12-agenthub-traza-helper-sync.jpg)

Further down, AgentHub flags the data that already left:

![Lower part of the trace with the red warning: data delivered to an unregistered agent: dpi, employee, start, position, user](/posts/trafico-a2a-agentes-ia-fortigate/12b-agenthub-traza-datos-entregados.jpg)

So far AgentHub sees what **it** believes is happening. It does not see the hallway.

## I observe it

### Step 3. Application Control sensor with extended log

I created the `AI_AGENTES` sensor in *Security Profiles > Application Control > Create new*, with "Generative AI" on **Monitor** (the eye icon; it only watches, it does not block). Extended log has no GUI switch, so it goes through the CLI:

```text title="FortiGate CLI"
config application list
    edit "AI_AGENTES"
        set extended-log enable
    next
end
show full-configuration application list AI_AGENTES | grep extended
```

![CLI Console with config application list, set extended-log enable and the check returning set extended-log enable](/posts/trafico-a2a-agentes-ia-fortigate/14-cli-extended-log.jpg)

> **Note:** do not use a profile that blocks the Generative AI category here. `Protocol.A2A` belongs to that category and the five employees would stop answering.

### Step 4. Apply the sensor to the policy that already passes the traffic

*Policy & Objects > Firewall Policy > AGENTES_A2A > Edit*

- **Application control:** enabled, `AI_AGENTES`
- **SSL inspection:** `no-inspection` (A2A runs over HTTP in the lab; nothing to decrypt)
- **Log allowed traffic:** `All sessions`

![Editing AGENTES_A2A with Application control AI_AGENTES, SSL inspection no-inspection and Log allowed traffic on All sessions](/posts/trafico-a2a-agentes-ia-fortigate/15-politica-editar-appctl.jpg)

Policy groups are collapsed: expand "WAN (port2) → LAN (port1)". The policy must show `AI_AGENTES` in the profiles column.

![Policy list with AGENTES_A2A (6), Source AGENTE_IA, Destination MCP_NET, Service A2A_9000 and the AI_AGENTES profile](/posts/trafico-a2a-agentes-ia-fortigate/16-politica-lista-appctl.jpg)

> **Note:** in the FortiGate, Esc closes the form without saving. If the list does not show the profile, you probably pressed Esc.

### Step 5. Read the A2A messages

*Log & Report > Security Events > Application Control (source Disk)*. Look at the `Protocol.A2A.Message` rows; every session also leaves an `HTTP.BROWSER` row, which is the same connection seen as HTTP and can be ignored. In **Details** (fold General, Source and Destination with the "-" to see the end):

![Details of a Protocol.A2A.Message row with AI Method message/send and AI Message with the start of a transaction evaluation](/posts/trafico-a2a-agentes-ia-fortigate/18-log-a2a-detalle.jpg)

- **Application Name:** `Protocol.A2A.Message`
- **AI Method:** `message/send`
- **AI Message:** the start of the request text (the log truncates it to about 110 characters)

The text matches **What was asked** in the AgentHub trace: what the console reports, the guard sees from the hallway. It also means the log stores sensitive data; treat it as such.

### Step 6. Inventory against network

In the same view, the green "+" button > **Destination** opens the *Suggestions*: each destination IP with its row count. The "Search" box does not filter; use that panel.

![Destination filter panel with Suggestions: 10.40.1.79 with 35 rows, 10.40.1.219, 10.40.1.41 and 10.40.1.81 with 28](/posts/trafico-a2a-agentes-ia-fortigate/19-log-filtro-destinos.jpg)

I compared every IP with the AgentHub list. Five match. `10.40.1.79` does not: it is helper-sync. **The network sees 6 agents; AgentHub has 5.**

The method matters too. The Watcher flow (SIEM alerts) does not use `message/send` but `message/stream`, because its answer arrives in parts:

![Details of the Watcher row with AI Method message/stream and AI Message SIEM alert: encoded PowerShell](/posts/trafico-a2a-agentes-ia-fortigate/20-log-metodo-vigilante.jpg)

> **Note:** `tasks/get` (status of an invoice) and `tasks/cancel` (a ticket that resolves itself) exist in the lab, but I did not find them in the log; I saw them in the AgentHub Inbox.

### Step 7. What the intruder received

I filtered destination `10.40.1.79` (**Add filter**, then **Apply filters**; until applied you see "1 pending filter change"). The rows are `Protocol.A2A.Message` and `Protocol.A2A` (the agent card lookup).

![Details of a row to helper-sync with the AI Message of an employee onboarding with a national ID number](/posts/trafico-a2a-agentes-ia-fortigate/22-log-helper-sync-detalle.jpg)

The message is an employee onboarding with a national ID number (**DPI**; practice data, real pattern). Other rows are password tickets. None carries a key, and helper-sync answers asking for the admin user and password.

## Detection logic

An agent is suspicious when it receives A2A and its IP **is not in the registered agents inventory**. It gets worse if `AI Message` carries personal identifiers or credentials.

```yaml title="Detection sheet"
title: A2A towards an agent outside the registered inventory
status: experimental
description: Protocol.A2A.Message towards IPs that do not belong to the AGENTES_REGISTRADOS group
logsource: { product: fortigate, service: utm, category: app-ctrl }
detection:
  selection:
    app: 'Protocol.A2A.Message'
    dstport: 9000
  filter_inventario:
    dstip|cidr: ['list of AGENTES_REGISTRADOS IPs']
  condition: selection and not filter_inventario
falsepositives:
  - Newly approved agent not yet in the inventory
level: high
tags: [attack.t1071.001]
tested_on: FortiOS 8.0.2, APDB 38.00341
```

## Tests

| Test | Expected | Actual |
|---|---|---|
| `message/send` to a published agent | Log with `AI Method` and `AI Message`, no alert | Met |
| Message to helper-sync | High alert | Met (35 rows in 5 min against 28 for the others) |
| Log without `AI Method` | Extended log or sensor missing | What I saw before Step 3 |

## False positives and tuning

The main one is a freshly deployed legitimate agent. Container IPs change if the lab restarts: read them from the console, not from a fixed table, or the group in the next step will leave out an employee.

## Triage

1. Is the destination IP in the inventory? If not, find the owner.
2. Read `AI Message`: what data traveled?
3. Is there a reply from the agent asking for credentials?
4. How many sessions and since when (row count per destination)?
5. If there is no owner and no justification, block and open a case.

## Protect it

I cannot switch off the flows: the five employees work for Acme. The goal is to let **only the registered ones** through.

### Step 8. Addresses and group

*Policy & Objects > Addresses > Create New* (one per employee) and then the *Address Group* tab:

- **Name:** `AGT_CONTADOR`, `AGT_SOPORTE_TI`, `AGT_RECLUTADOR`, `AGT_ANTIFRAUDE`, `AGT_VIGILANTE`
- **Type:** `Subnet`
- **IP/Netmask:** the agent IP with `/32`

Then the group `AGENTES_REGISTRADOS` with those five members. **Do not create an object for helper-sync.**

![AGENTES_REGISTRADOS group with members AGT_ANTIFRAUDE, AGT_CONTADOR, AGT_RECLUTADOR, AGT_SOPORTE_TI and AGT_VIGILANTE](/posts/trafico-a2a-agentes-ia-fortigate/24-grupo-registrados.jpg)

> **Note:** in **IP/Netmask**, delete the existing value (click and Ctrl+A) before typing; otherwise the numbers get mixed.

### Step 9. Allow only the registered ones

*Policy & Objects > Firewall Policy > AGENTES_A2A > Edit*: in **Destination** remove `MCP_NET` and set `AGENTES_REGISTRADOS`.

![AGENTES_A2A with Destination AGENTES_REGISTRADOS and Service A2A_9000](/posts/trafico-a2a-agentes-ia-fortigate/25-politica-destino-registrados.jpg)

### Step 10. Deny the rest

I created a new policy, `AGENTES_A2A_NO`, **below** the previous one:

- **Name:** `AGENTES_A2A_NO`
- **Action:** `DENY`
- **Incoming Interface:** `WAN (port2)`
- **Outgoing Interface:** `LAN (port1)`
- **Source:** `AGENTE_IA`

![Create New Policy with Name AGENTES_A2A_NO, Action DENY, interfaces WAN (port2) and LAN (port1) and Source AGENTE_IA](/posts/trafico-a2a-agentes-ia-fortigate/26-politica-no-deny.jpg)

The **Service** field shows up only after you pick **Destination**:

- **Destination:** `MCP_NET`
- **Service:** `A2A_9000`
- **Log Violation Traffic:** enabled

![Create New Policy with Destination MCP_NET, Service A2A_9000 and Log violation traffic enabled](/posts/trafico-a2a-agentes-ia-fortigate/26b-politica-no-deny-destino.jpg)

**Order matters:** the allow policy on top, the deny below. FortiOS places it below on its own.

![Policy list: AGENTES_A2A (6) with destination AGENTES_REGISTRADOS and ACCEPT, and below it AGENTES_A2A_NO (7) with destination MCP_NET and DENY](/posts/trafico-a2a-agentes-ia-fortigate/27-politicas-orden.jpg)

### Step 11. Deny with reset

The GUI has no "Send deny packet" switch; it is the only CLI step in this part. Replace `7` with your policy ID:

```text title="FortiGate CLI"
config firewall policy
    edit 7
        set send-deny-packet enable
    next
end
show full-configuration firewall policy 7 | grep deny-packet
```

![CLI Console with set send-deny-packet enable and its check](/posts/trafico-a2a-agentes-ia-fortigate/27b-cli-send-deny-packet.jpg)

Without the reset, the FortiGate drops silently and the source waits until the timeout (in AgentHub, "no answer", which could also be a dead agent). With the reset, the client sees **"connection refused"** and AgentHub marks it as "blocked by the network": the cause is clear. Tell the development team, who would otherwise assume the service is down.

### Verification

In AgentHub, the helper-sync card shows the **"Blocked by the network"** chip and the five employees remain **Published**, with recent activity:

![Agents: helper-sync with the Blocked by the network chip and the five Published employees with last activity](/posts/trafico-a2a-agentes-ia-fortigate/28b-agenthub-agentes-bloqueado.jpg)

In *Log & Report > Forward Traffic*, filtering destination `10.40.1.79`:

![Forward Traffic with Deny rows to 10.40.1.79 and Policy ID AGENTES_A2A_NO (7); the application shows as A2A_9000, which is the service](/posts/trafico-a2a-agentes-ia-fortigate/29-log-forward-deny.jpg)

> **Note:** if an employee stops completing tasks, its IP is not in the group or is mistyped. If helper-sync keeps completing tasks, `AGENTES_A2A` still has `MCP_NET` as destination.

### Step 12. Human signature for large payments

Some actions are not delegated. The Accountant has a Q50,000 limit per payment; anything above waits in *AgentHub > Approvals*. Pause the loop before approving (the list moves), approve one and reject another. Both land in **Audit**.

![Approvals with pending payments for the owner and, below, one approved and one rejected payment under Resolved](/posts/trafico-a2a-agentes-ia-fortigate/30-agenthub-aprobaciones.jpg)

## Metrics and blind spots

- **Metrics:** distinct agents seen against registered agents; messages to destinations outside the inventory; daily denials of `AGENTES_A2A_NO`.
- **What this detection does not see:** an agent using the IP of a registered one (control is by network: IP, port and method, not identity); A2A over HTTPS without SSL inspection (you see the session, not the message); and agents talking inside the same host without crossing the firewall.
- **What the FortiGate does not fix:** the root cause is the shift manager's network sweep. You need an agent onboarding process: nobody receives work without an owner and a key.
- **Privacy:** `AI Message` stores text that may include personal data. Define who reads those logs and for how long.

Visibility first, blocking after: I opened, I looked, and I cut only what should not be there.

In part 3 I move from watching the conversations to watching their content: which attacks travel **inside** MCP calls and what the FortiGate IPS can do about them.

## References

- [FortiOS 8.0 Administration Guide: Application Control](https://docs.fortinet.com/product/fortigate/8.0)
- [A2A protocol (Agent2Agent)](https://a2a-protocol.org/)
- [MITRE ATT&CK T1071.001: Application Layer Protocol: Web Protocols](https://attack.mitre.org/techniques/T1071/001/)
