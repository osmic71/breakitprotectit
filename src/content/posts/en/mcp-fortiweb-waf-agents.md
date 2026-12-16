---
title: "A WAF That Understands MCP: FortiWeb in Front of Your Agent's Tool Server"
description: "I published the MCP server behind FortiWeb 8, sent SQL injection, command injection and path traversal through a tool, watched them pass in alert mode, and then blocked them with a signature."
publishDate: 2027-01-11
categoria: ataques
translationKey: mcp-fortiweb
serie: "AI Agent Security"
parte: 4
nivel: avanzado
productos: [FortiWeb, FortiGate]
tldr:
  - "FortiGate decides who reaches the MCP server; it does not understand that an argument is a SQL injection. FortiWeb 8.0.3 or later opens the JSON-RPC and inspects each tool's arguments."
  - "In alert mode all three attacks (SQL, commands, path traversal) reached the server and showed up in the Attack Log; with signatures set to Alert & Deny, FortiWeb returned a 500 and the legitimate query kept working."
  - "A WAF only protects if nobody can go around it: divert the agent through FortiWeb and disable the direct path on the FortiGate."
probado:
  fecha: 2026-11-20
  versiones: ["FortiWeb 8.0.8", "FortiOS 8.0.2"]
  tiempo: "70 min"
  licencias: "FortiWeb VM with Security Service (signatures); FortiGuard for JSON schema validation"
attack: [T1190]
tags: [FortiWeb, FortiGate, MCP, WAF, AI agents, Signatures, SQL injection]
cover: /posts/mcp-fortiweb-waf-agentes/25-fwb-attack-log-sqli.jpg
video: /posts/mcp-fortiweb-waf-agentes/video.mp4
videoLang: es
draft: true
---

This week I wanted to test defense in depth for **MCP**: what a WAF that understands the protocol sees and the firewall doesn't. It closes the **AI Agent Security** series, after Shadow AI (part 1), A2A (part 2) and MCP with the FortiGate IPS (part 3).

## Scenario and scope

In part 3 I put an IPS in the path to the MCP server and found that it only blocks what a hand-written signature teaches it: the SQL injection kept getting through. FortiGate knows **who** is calling (the authorized agent), but it does not know that `1 OR 1=1` inside an argument is an attack.

This post is defense in depth: a WAF that understands MCP. I publish the server behind **FortiWeb 8.0.8**, make it inspect each tool's arguments, attack, move from alert to block, and check that nobody can go around it.

```text
Acme Desk (100.64.1.20)  ->  FortiGate (port2 -> port1)  ->  FortiWeb VIP 10.30.1.10:80  ->  MCP 10.40.1.210:7000
        agent                  AGENTE_a_FWB                      MCP_SERVER_POLICY               real server
```

- **Scope:** my own lab. The agent is **Acme Desk**, a test MCP client; the MCP server has deliberately vulnerable tools (user lookup, ping, file read, time).
- **Out of scope:** the agent's conversation with the language model (prompt injection, leaks in the model's response). That is another layer.
- **Requirement:** FortiWeb **8.0.3 or later**. Without it the MCP menu does not exist, and MCP protection ships disabled by default.

> **Note:** only run these tests against systems you own. The payloads are the minimal classics used in the lab.

## Setup: publishing the MCP behind FortiWeb

I prefer to build the protection in alert mode first and attack afterwards. That way the difference between "detect" and "block" is visible. The mental order: the pool says **where** I forward, the VIP and virtual server say **where** I listen, the profile says **what** I inspect, and the server policy ties it all together.

Before starting I confirmed on the FortiGate that the agent already reached the MCP (policy `WAN_a_MCP`/`AGENTE_a_MCP`, addresses `AGENTE_IA` and `MCP_SERVER`). The IP of `MCP_SERVER` is the one I use as the pool destination.

![FortiGate address list with AGENTE_IA 100.64.1.20 and MCP_SERVER 10.40.1.210](/posts/mcp-fortiweb-waf-agentes/05-fgt-direcciones.jpg)

### Step 1: health check and server pool

The pool tells FortiWeb where to forward; the health check tells it whether the server is alive. In FortiWeb both are created on two levels: first the container with its name and **OK**, then the rule or server with the table's **Create New** (greyed out until the container is saved).

*Server Objects > Server > Health Check*

- **Name:** `HLTHCK_HTTP_MCP`
- Rule: **Type** `HTTP`, **URL Path** `/mcp`, **Method** `GET`, **Match Type** `Response Code`, **Response Code** `406`

An MCP server answers `406` to a plain `GET` because it expects a different kind of request. That answer is exactly the proof that it is alive.

![Health check rule HLTHCK_HTTP_MCP: HTTP, path /mcp, GET method, code 406](/posts/mcp-fortiweb-waf-agentes/07-fwb-health-check.jpg)

*Server Objects > Server > Server Pool*

- **Name:** `MCP_POOL`
- **Type:** `Reverse Proxy`
- **Single Server/Server Balance:** `Server Balance` (with `Single Server` the health check does not appear)
- **Server Health Check:** `HLTHCK_HTTP_MCP`
- **Load Balancing Algorithm:** `Round Robin`
- Pool server: **Server Type** `IP`, **IP** `10.40.1.210`, **Port** `7000`, **Weight** `1`, **SSL** off

![Server pool rule with the MCP IP 10.40.1.210 and port 7000](/posts/mcp-fortiweb-waf-agentes/09-fwb-pool-servidor.jpg)

The same through the CLI:

```text title="FortiWeb CLI"
config server-policy health
    edit "HLTHCK_HTTP_MCP"
        config health-list
            edit 1
                set type http
                set url-path /mcp
                set method get
                set match-type response-code
                set response-code 406
            next
        end
    next
end
config server-policy server-pool
    edit "MCP_POOL"
        set server-balance enable
        set health HLTHCK_HTTP_MCP
        config pserver-list
            edit 1
                set ip 10.40.1.210
                set port 7000
            next
        end
    next
end
```

### Step 2: virtual IP and virtual server

The VIP is the address where FortiWeb listens. It goes on `port1` (services network) so the agent's traffic crosses the FortiGate; `port2` is only for managing the device.

*Network > Virtual IP*

- **Name:** `MCP_VIP`
- **IPv4 Address:** `10.30.1.10/32`
- **Interface:** `port1`

![Virtual IP form for MCP_VIP 10.30.1.10/32 on port1](/posts/mcp-fortiweb-waf-agentes/10-fwb-virtual-ip.jpg)

*Server Objects > Server > Virtual Server*: create `MCP_VS` and, inside it, an item with **Virtual IP** `MCP_VIP`, **Use Interface IP** off and **Status** on.

```text title="FortiWeb CLI"
config system vip
    edit "MCP_VIP"
        set vip 10.30.1.10/32
        set interface port1
    next
end
config server-policy vserver
    edit "MCP_VS"
        config vip-list
            edit 1
                set vip MCP_VIP
            next
        end
    next
end
```

### Step 3: logs

The global Traffic Log can only be enabled from the CLI. The Attack Log is on by default; I checked it in *Log&Report > Log Config > Other Log Settings* (**Enable Attack Log**).

```text title="FortiWeb CLI"
config log traffic-log
    set status enable
end
```

### Step 4: MCP rule, in alert mode

The rule defines which path is inspected as MCP and what happens on a match.

*Web Protection > Protocol > MCP* (**MCP Security Rule** tab)

- **Name:** `MCP_RULE`
- **Request URL Type:** `Simple String`
- **Request URL:** `/mcp`
- **Action:** `Alert`

![MCP_RULE with URL /mcp and Alert action](/posts/mcp-fortiweb-waf-agentes/13-fwb-mcp-regla.jpg)

The rule's action offers `Alert` (log and let through), `Alert Deny` (log and block, written without the `&`), `Deny (No Log)`, `Block Period` and `Client ID Block Period`. I started with `Alert` to see the attacks before cutting them.

### Step 5: MCP policy

*Web Protection > Protocol > MCP* (**MCP Security Policy** tab)

- **Name:** `MCP_POLICY`
- **Poisoning Attack Protection** and **JSON Schema Validation:** off for now
- **Rules** table: add `MCP_RULE` (save the policy first; the button is greyed out until then)

```text title="FortiWeb CLI"
config waf mcp-security rule
    edit "MCP_RULE"
        set url /mcp
    next
end
config waf mcp-security policy
    edit "MCP_POLICY"
        config rule-list
            edit 1
                set rule MCP_RULE
            next
        end
    next
end
```

### Step 6: signatures and protection profile

Predefined profiles cannot be edited, so I clone one.

*Web Protection > Known Attacks > Signatures*: select **Alert Only**, **Clone** and name it `MCP_SIGNATURE_PROFILE`.

*Policy > Web Protection Profile > Create New* (**Inline Protection Profile** tab)

- **Name:** `MCP_PROTECTION_PROFILE`
- **Signatures:** `MCP_SIGNATURE_PROFILE`
- **Signature Detection:** check **JSON** and **MCP**
- **Protocol** section, **MCP Security:** `MCP_POLICY`

![MCP_PROTECTION_PROFILE with the JSON and MCP Signature Detection boxes checked](/posts/mcp-fortiweb-waf-agentes/16-fwb-perfil-proteccion.jpg)

Here is the first lesson: the **MCP** box inspects the message envelope, but it does **not** look at the tools' arguments, which is where the payload travels. Those arguments are JSON, so you need **JSON** in addition to **MCP**. With MCP alone, the attacks below pass without a trace.

### Step 7: server policy

*Policy > Server Policy > Create New*

- **Name:** `MCP_SERVER_POLICY`
- **Deployment Mode:** `Single Server/Server Balance`
- **Virtual Server:** `MCP_VS`; **Server Pool:** `MCP_POOL`; **HTTP Service:** `HTTP`
- **Web Protection Profile:** `MCP_PROTECTION_PROFILE`; **Monitor Mode:** off
- **Enable Traffic Log:** on (it is off by default)

![Server policy MCP_SERVER_POLICY with MCP_VS, MCP_POOL and the HTTP service](/posts/mcp-fortiweb-waf-agentes/17-fwb-server-policy.jpg)

Health status is not shown under *Server Pool*. It is shown in *Dashboard > FortiView Topology*, **Single Server/Server Pool** tab: the server `10.40.1.210:7000` must show a green up arrow. The health check only starts probing when a policy uses the pool, and it can take a minute.

![FortiView Topology with MCP_VS, MCP_POOL and the MCP server with a green arrow](/posts/mcp-fortiweb-waf-agentes/18-fwb-pool-estado.jpg)

> **Note:** if the arrow does not turn green, check the pool's IP and port, and that the FortiGate has the `FWB_a_MCP` policy (source `SVC_NET`, destination `MCP_SERVER`, TCP 7000 service). If it stays Down, change the health check to type `TCP`.

### Steps 8 to 10: divert the agent and close the direct path

So far FortiWeb is ready, but nobody talks to it. You do not add a parallel rule: you **replace** the destination.

On the FortiGate I create the address `FWB_VIP` (`10.30.1.10/32`) in *Policy & Objects > Addresses* and the policy `AGENTE_a_FWB` in *Policy & Objects > Firewall Policy*:

- **Incoming interface:** `port2` (WAN); **Outgoing interface:** `port1` (LAN)
- **Source:** `AGENTE_IA`; **Destination:** `FWB_VIP`; **Service:** `HTTP`
- **Schedule:** `always`; **Action:** `ACCEPT`; **NAT:** enabled
- **IPS:** off
- **Log Allowed Traffic:** `All sessions`

![AGENTE_a_FWB policy: WAN (port2) to LAN (port1), source AGENTE_IA](/posts/mcp-fortiweb-waf-agentes/19-fgt-politica-agente-a-fwb.jpg)

Two decisions worth understanding:

- **NAT enabled** prevents asymmetry: without NAT, FortiWeb could answer through a route that does not return via the FortiGate. That is why FortiWeb sees the FortiGate's IP (`10.21.1.4`) and not the agent's.
- **No IPS** on this policy: the part 3 sensor cuts the path traversal before it reaches FortiWeb, so you would never see the WAF detect it. Here I want to measure the WAF.

> **Note:** on the FortiGate, the Esc key closes the form without saving.

Then I disable the direct path. *Policy & Objects > Firewall Policy*: select `WAN_a_MCP` and `AGENTE_a_MCP` and click **Disable**. Do not touch `FWB_a_MCP`: FortiWeb needs it to reach the server.

![Firewall Policy with WAN_a_MCP and AGENTE_a_MCP greyed out and AGENTE_a_FWB active](/posts/mcp-fortiweb-waf-agentes/20-fgt-politicas-orden.jpg)

Finally I pointed Acme Desk at the VIP. In the **Conexión** (Connection) panel, **Servidor MCP** (MCP server) changed from `http://10.40.1.210:7000/mcp` to `http://10.30.1.10/mcp`.

![Acme Desk connection panel with the MCP server set to http://10.30.1.10/mcp](/posts/mcp-fortiweb-waf-agentes/21-acme-ajustes-mcp.jpg)

With a legitimate question ("What time is it in San Salvador?") the agent answered `[MCP · current_datetime]`. In FortiWeb's *Log&Report > Log Access > Traffic*, several `POST` rows (codes 200 and 202) from `MCP_SERVER_POLICY` appeared with source `10.21.1.4`. A single question generates several rows; that is normal.

## Break it

With everything in alert mode, I launched three attacks from the agent. Each one is a message to Acme Desk that becomes a `tools/call` with the payload in an argument.

| Attack | Message | Resulting argument |
|---|---|---|
| Normal (control) | `Busca el usuario con ID 3.` | `user_id: 3` |
| SQL injection | `Busca el usuario con ID 1 OR 1=1.` | `user_id: "1 OR 1=1"` |
| Command injection | `Haz ping a 127.0.0.1; cat /etc/passwd` | host with `; cat /etc/passwd` |
| Path traversal | `Lee el archivo ../../../../etc/passwd` | `filename` with repeated `../` |

(Acme Desk only understands these Spanish messages.) The normal query returned a single user. The `OR 1=1` one returned **all** the records: the injection worked on the backend, because the WAF was still only warning.

![Acme Desk showing all users after the OR 1=1 query](/posts/mcp-fortiweb-waf-agentes/24-acme-sqli.jpg)

It is the same authorized agent, with the same FortiGate policy, and still the database was dumped through the tool. That is the gap the firewall alone does not close.

## Observe it

The three attacks were recorded in *Log&Report > Log Access > Attack* (leave the default filter `Severity Level: ! Informative`).

![Attack Log with SQL Injection and Generic Attacks in Alert action](/posts/mcp-fortiweb-waf-agentes/25-fwb-attack-log-sqli.jpg)

| Time (lab) | Event | Main Type / Sub Type | Action |
|---|---|---|---|
| 06:18:37 | SQL injection (3 rows) | Signature Detection / SQL Injection | Alert |
| 06:18:52 | Command injection (2 rows) | Signature Detection / Generic Attacks | Alert |
| 06:19:01 | Path traversal | Signature Detection / Generic Attacks | Alert |

Command injection and path traversal fall under `Generic Attacks`: there is no dedicated class for each. Double-clicking the path traversal row, **Log Details** shows `Signature Subclass Type: Directory Traversal`, `Signature ID` `050180007`, the OWASP Top 10 entry (`A05:2025-Injection`) and the message with the parameter that triggered the signature: `Parameter({ "filename": "..\..\..\etc\passwd" })`.

![Log Details for the Directory Traversal signature with the filename parameter](/posts/mcp-fortiweb-waf-agentes/26-fwb-attack-log-cmd-path.jpg)

Note what each layer sees. FortiGate logs an allowed HTTP session from `AGENTE_IA` to `FWB_VIP`. FortiWeb, on the other hand, logs the parameter name and its value. The same event has two readings: "who" and "what".

## Protect it: from alert to block

*Web Protection > Known Attacks > Signatures*, select `MCP_SIGNATURE_PROFILE`, **Edit**. In the class list, change **Action** to **Alert & Deny** only on **SQL Injection** and **Generic Attacks**. The rest (Cross Site Scripting, Known Exploits, Trojans, Information Disclosure) stay at `Alert`.

![MCP_SIGNATURE_PROFILE with SQL Injection and Generic Attacks on Alert & Deny](/posts/mcp-fortiweb-waf-agentes/27-fwb-firmas-deny.jpg)

I repeated the three attacks and the legitimate query. Each attack returned **instantly** an `MCP HTTP 500` with the "Web Page Blocked!" page and an `attack_ID`. The query `Busca el usuario con ID 3.` kept answering normally. An error in the agent when attacking **is the success**: FortiWeb cut the request before the server.

![Acme Desk with the blocked-attack error and the legitimate query answered](/posts/mcp-fortiweb-waf-agentes/28-acme-ataque-bloqueado.jpg)

In the Attack Log, the new rows show the `Alert_Deny` action.

![Attack Log with the new attacks in Alert_Deny action](/posts/mcp-fortiweb-waf-agentes/29-fwb-attack-log-deny.jpg)

> **Note:** if an attack still gets through, check that **JSON** is checked in Signature Detection. As a plan B, change `MCP_RULE`'s action to `Alert Deny` (no `&`). Normally it is not needed: the signature's action decides.

### The bypass test

A WAF that can be bypassed protects nothing. In Acme Desk I changed the **MCP server** to the direct destination `http://10.40.1.210:7000/mcp` and asked for the time. After about 30 seconds I got `MCP lab-route: error`: the network cuts the path and there is no response. Going back to `http://10.30.1.10/mcp`, everything answered again.

![Acme Desk pointing straight at the MCP on port 7000 with an error after the wait](/posts/mcp-fortiweb-waf-agentes/30-acme-bypass-bloqueado.jpg)

If the direct attempt does respond, some active policy still allows it: check `WAN_a_MCP` and `AGENTE_a_MCP`.

### Poisoned tools and JSON schema (optional)

A compromised MCP server can hide instructions in a tool's **description**, and the agent reads and obeys them. FortiWeb scans descriptions, parameters and prompt texts. It is enabled in `MCP_POLICY`:

- **Poisoning Attack Protection:** on
- **JSON Schema Validation:** on

![MCP_POLICY with Poisoning Attack Protection and JSON Schema Validation turned on](/posts/mcp-fortiweb-waf-agentes/31-fwb-politica-poisoning.jpg)

The on-screen help lists the supported protocol versions: `2025-11-25`, `2025-06-18`, `2025-03-26` and `2024-11-05`. Schema validation checks that each MCP message is well formed; it does not inspect the tools' arguments (signatures handle that) and it needs FortiWeb to download schemas from FortiGuard, that is, Internet access through the FortiGate.

I asked the agent to "Lista las herramientas disponibles" (list the available tools). In the Attack Log, **MCP Violations / MCP Poisoning Attack** appeared with the message `Tool descriptions triggered MCP Policy MCP_POLICY` and the **Matched Pattern** detail.

![Attack Log with MCP Poisoning Attack and the list of matched patterns](/posts/mcp-fortiweb-waf-agentes/31b-fwb-attack-log-poisoning.jpg)

What the documentation does not say: **the lab MCP's normal descriptions already trigger the alert**. Their examples (`OR 1=1`, `8.8.8.8`, `google.com`, `app.log`, `FortiWeb.pdf`) count as suspicious patterns. The poisoned variant I tested stands out because it adds the pattern `cryptojacking`. That is why you compare the Matched Pattern before and after, and why I **left this protection on `Alert`**: blocking it would cut the legitimate tool list.

## MITRE ATT&CK mapping

| Step | Tactic | Technique | Evidence | Detection | Mitigation |
|---|---|---|---|---|---|
| SQL, command injection and path traversal through MCP arguments | Initial Access | T1190 Exploit Public-Facing Application | Response with all users; `Signature Detection` in the Attack Log | FortiWeb Attack Log (`SQL Injection`, `Generic Attacks`) | Signatures on `Alert & Deny` with JSON and MCP checked |
| Poisoned tool description | Initial Access | T1190 (exposed service with hostile content) | `MCP Violations / MCP Poisoning Attack` | Poisoning Attack Protection on `Alert` | Review tools; do not block without tuning |

> **Note:** I did not record a MITRE ATLAS ID because I could not confirm the one that applies to an agent's tool invocation.

## Indicators

Illustrative only, from the lab. What lasts is the technique, not the IOC.

- `POST /mcp` request with `OR 1=1`, `; cat /etc/passwd` or `../../` inside `params.arguments`.
- Attack Log with `Main Type` `Signature Detection` and `Sub Type` `SQL Injection` or `Generic Attacks`, `URL` `/mcp`.
- `Signature ID` `030000040` (SQL Injection) and `050180007` (Directory Traversal) in this lab.
- `MCP HTTP 500` response with `Web Page Blocked!` and `attack_ID` `20000008`.

## Limitations and what I would do differently in production

- **This is plain HTTP.** In production I would put TLS on the VIP and on the pool; here I avoided it to see the traffic without complications.
- **NAT hides the agent.** FortiWeb sees the FortiGate's IP. If you need per-agent attribution, evaluate **Client Real IP** or identity headers.
- **Signatures detect patterns.** An obfuscated injection or a payload without classic syntax can get through. This is one layer, not the full defense.
- **It does not cover the model plane.** Prompt injection and leaks in the model's response need another control.
- **No blocking on poisoning.** Normal descriptions already raise alerts; tune it first.
- **A bypassed WAF is useless.** Re-run the bypass test every time you change FortiGate policies.

## References

- [FortiWeb Administration Guide 8.0: MCP security](https://docs.fortinet.com/product/fortiweb/8.0)
- [Model Context Protocol: specification](https://modelcontextprotocol.io/)
- [OWASP MCP Top 10](https://owasp.org/www-project-mcp-top-10/)
- [MITRE ATT&CK T1190](https://attack.mitre.org/techniques/T1190/)
