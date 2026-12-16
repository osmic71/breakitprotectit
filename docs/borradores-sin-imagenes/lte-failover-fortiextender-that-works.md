---
title: "When the Fiber Dies: LTE Failover That Actually Switches"
description: "A FortiExtender with WAN and LTE in active/passive that never failed over. The culprit was a single static route, and here's how to build it right."
publishDate: 2027-01-11
categoria: firewall
translationKey: respaldo-lte-fortiextender
nivel: intermedio
productos: [FortiExtender]
tldr:
  - "I set up WAN and LTE in active/passive and, when I unplugged the WAN, the device lost all connectivity instead of moving to LTE."
  - "A default static route to the VIRTUAL-WAN left the standby link with no route: its health check reported 100% loss forever."
  - "The correct design steers traffic into the VIRTUAL-WAN with a routing policy, not a static route."
probado:
  fecha: 2026-09-22
  versiones: ["FortiExtender 7.6.6"]
  tiempo: "90 min"
  licencias: "None extra (data SIM)"
tags: [FortiExtender, LTE, SD-WAN, High availability, Health check]
draft: true
---

## Scenario and topology

A small branch with fiber as the main link and a FortiExtender 101F with an LTE SIM as backup. The requirement is the usual one: **if the fiber goes down, the business keeps running over LTE without anyone touching anything.**

| Element | Detail |
|---|---|
| Device | FortiExtender 101F, firmware 7.6.6 |
| Main link | `wan` via DHCP, priority 1 |
| Backup | `lte1`, data SIM, priority 2 |
| Mode | VIRTUAL-WAN in active/passive |
| LAN | 192.168.10.0/24 |

In this mode, **a lower priority means preferred**: the WAN (1) carries the traffic and the LTE (2) waits.

<!-- CAPTURA: diagrama de la sucursal (LAN → FortiExtender → fibra / LTE) -->

## Break it

I unplugged the WAN cable. Expected: within seconds, traffic goes out over LTE.

What happened: **nothing went out anywhere.** From the device itself, a ping returned:

```text title="FortiExtender CLI"
ping: sendto: Operation not permitted
```

The device had lost all connectivity, including NTP and its own probes. The LTE was registered on the cellular network with good signal, but it wasn't taking the traffic.

## Watch it

The first clue was in the health checks: the LTE one reported **100% loss**, and not just during the outage but **from before**, while the WAN was working.

A standby member whose health check is always down will never be promoted, because the device considers it dead. The question was why the LTE couldn't probe if it had signal.

The answer was in the routing table:

| Route | Device | Distance |
|---|---|---|
| Default | **VIRTUAL-WAN** | **1** |
| Default | wan | 5 |
| Default | lte1 | 15 |

The static route to the VIRTUAL-WAN, with distance 1, **wins the forwarding table**. The members' routes sit below it, unused. The standby LTE has no route of its own to send its probe, so the probe never comes back and the health check stays at 100% loss forever.

When the WAN also goes down, the VIRTUAL-WAN is left with no healthy members, the distance-1 route points to nothing, and the device locks itself out.

## Protect it

The correct design, the one the documentation describes, **has no static route to the VIRTUAL-WAN**. Client traffic enters the VIRTUAL-WAN through a **routing policy**, and each member's routes stay in the table so the health checks work.

### Step 1: remove the static route to the VIRTUAL-WAN

Delete the default route whose device is `VIRTUAL-WAN`. The `wan` and `lte1` default routes stay as they are.

```text title="FortiExtender CLI"
show router static
```

What you should see: no route with `device VIRTUAL-WAN`.

### Step 2: steer LAN traffic with a routing policy

```text title="FortiExtender CLI"
config router policy
    edit 1
        set input-device lan
        set target target.VIRTUAL-WAN
    next
end
```

<!-- VERIFICAR: nombres exactos de campos de router policy en FortiExtender 7.6.6 -->

### Step 3: one health check per member, each through its own interface

Each health check must leave through its own interface and target a different destination:

- `src-type interface` and `src-iface` on each one, so the LTE probe goes out over LTE.
- Different probe destinations per member, so one failing target doesn't take both down.

<!-- VERIFICAR: bloque de config del health check (nombres de campos) en 7.6.6 -->

### Step 4: reload the monitor

The health monitor doesn't always pick up health-check changes right away. To force it:

```text title="FortiExtender CLI"
execute restartapp hmon
```

## Result: before and after

| Test | Before | After |
|---|---|---|
| LTE health check with the WAN up | 100% loss | Healthy |
| Unplug the WAN | The device loses all connectivity | Traffic moves to LTE |
| Plug the WAN back in | — | Traffic returns to the WAN (priority 1) |

<!-- CAPTURA: estado del VIRTUAL-WAN con ambos miembros sanos y luego con la WAN caída -->

## Troubleshooting

- **The standby member's health check never comes up:** look for a static route pointing to the VIRTUAL-WAN, or any route that beats the member's own.
- **`ping: sendto: Operation not permitted` from the device itself:** the device has no usable route. Check the forwarding table, not the link.
- **You changed the health check and nothing happened:** `execute restartapp hmon`.
- **The CLI isn't FortiOS:** it uses `get`, `show`, `config` and `execute`, and you exit with `execute quit`. If you automate over SSH, clear the `--More--` pager.

## What the documentation doesn't tell you

- The documentation shows the correct design, but it doesn't warn you that a static route to the VIRTUAL-WAN **silently breaks** the standby member. Everything looks fine until the day the fiber goes down.
- A backup that's never tested isn't a backup. Unplug the WAN during a maintenance window at least once a quarter.
- Without a controlling FortiGate, the FortiExtender switches from CAPWAP mode to local mode on its own as soon as it gets Internet back.

## Cleanup and rollback

Back up the current configuration before deleting the static route. If something fails, restoring the route puts the device back the way it was, with the same underlying problem.

## References

- [FortiExtender 7.6 Administration Guide](https://docs.fortinet.com/product/fortiextender/7.6)
