---
title: "Cuando se cae la fibra: respaldo LTE que sí conmuta"
description: "Un FortiExtender con WAN y LTE en activo/pasivo que nunca conmutaba. La culpa era una sola ruta estática, y así se arma bien."
publishDate: 2027-01-11
categoria: firewall
translationKey: respaldo-lte-fortiextender
nivel: intermedio
productos: [FortiExtender]
tldr:
  - "Configuré WAN y LTE en activo/pasivo y, al desconectar la WAN, el equipo se quedó sin salida en vez de pasarse al LTE."
  - "Una ruta estática por defecto hacia el VIRTUAL-WAN dejaba al enlace en espera sin ruta: su health check marcaba 100 % de pérdida para siempre."
  - "El diseño correcto lleva el tráfico al VIRTUAL-WAN con una política de ruteo, no con una ruta estática."
probado:
  fecha: 2026-09-22
  versiones: ["FortiExtender 7.6.6"]
  tiempo: "90 min"
  licencias: "Ninguna adicional (SIM de datos)"
tags: [FortiExtender, LTE, SD-WAN, Alta disponibilidad, Health check]
draft: true
---

## Escenario y topología

Una sucursal pequeña con fibra como enlace principal y un FortiExtender 101F con SIM LTE como respaldo. El requisito es el de siempre: **si se cae la fibra, el negocio sigue funcionando por LTE sin que nadie toque nada.**

| Elemento | Detalle |
|---|---|
| Equipo | FortiExtender 101F con firmware 7.6.6 |
| Enlace principal | `wan` por DHCP, prioridad 1 |
| Respaldo | `lte1`, SIM de datos, prioridad 2 |
| Modo | VIRTUAL-WAN en activo/pasivo |
| LAN | 192.168.10.0/24 |

En este modo, **prioridad más baja significa preferido**: la WAN (1) lleva el tráfico y el LTE (2) espera.

<!-- CAPTURA: diagrama de la sucursal (LAN → FortiExtender → fibra / LTE) -->

## Lo rompo

Desconecté el cable de la WAN. Lo esperado: en segundos, el tráfico sale por LTE.

Lo que pasó: **nada salió por ningún lado.** Desde el propio equipo, un ping devolvía:

```text title="CLI de FortiExtender"
ping: sendto: Operation not permitted
```

El equipo había perdido toda salida, incluidos NTP y sus propios sondeos. El LTE estaba registrado en la red celular y con señal, pero no tomaba el tráfico.

## Lo observo

El primer indicio estaba en los health checks: el del LTE marcaba **100 % de pérdida**, y no solo durante la falla, sino **desde antes**, con la WAN funcionando.

Un miembro en espera con su health check siempre caído nunca va a ser promovido, porque el equipo lo considera muerto. La pregunta era por qué el LTE no podía sondear si tenía señal.

La respuesta estaba en la tabla de rutas:

| Ruta | Dispositivo | Distancia |
|---|---|---|
| Por defecto | **VIRTUAL-WAN** | **1** |
| Por defecto | wan | 5 |
| Por defecto | lte1 | 15 |

La ruta estática hacia el VIRTUAL-WAN, con distancia 1, **gana la tabla de reenvío**. Las rutas de los miembros quedan debajo, sin usarse. El LTE en espera no tiene una ruta propia por la que mandar su sondeo, así que el sondeo nunca vuelve y el health check se queda en 100 % de pérdida para siempre.

Cuando además cae la WAN, el VIRTUAL-WAN se queda sin miembros sanos, la ruta de distancia 1 apunta a la nada y el equipo se bloquea solo.

## Lo protejo

El diseño correcto, el que describe la documentación, **no lleva ruta estática al VIRTUAL-WAN**. El tráfico de los clientes entra al VIRTUAL-WAN por una **política de ruteo**, y las rutas de cada miembro se quedan en la tabla para que los health checks funcionen.

### Paso 1: quitar la ruta estática al VIRTUAL-WAN

Borra la ruta por defecto cuyo dispositivo es `VIRTUAL-WAN`. Las rutas por defecto de `wan` y `lte1` se quedan como están.

```text title="CLI de FortiExtender"
show router static
```

Qué debes ver: ninguna ruta con `device VIRTUAL-WAN`.

### Paso 2: dirigir el tráfico de la LAN con una política de ruteo

```text title="CLI de FortiExtender"
config router policy
    edit 1
        set input-device lan
        set target target.VIRTUAL-WAN
    next
end
```

<!-- VERIFICAR: nombres exactos de campos de router policy en FortiExtender 7.6.6 -->

### Paso 3: un health check por miembro, cada uno por su interfaz

Cada health check debe salir por su propia interfaz y apuntar a un destino distinto:

- `src-type interface` y `src-iface` en cada uno, para que el sondeo del LTE salga por el LTE.
- Destinos de sondeo diferentes por miembro, para que una falla de un destino no tumbe los dos.

<!-- VERIFICAR: bloque de config del health check (nombres de campos) en 7.6.6 -->

### Paso 4: recargar el monitor

El monitor de salud no siempre toma los cambios de un health check al instante. Para forzarlo:

```text title="CLI de FortiExtender"
execute restartapp hmon
```

## Resultado: antes y después

| Prueba | Antes | Después |
|---|---|---|
| Health check del LTE con la WAN arriba | 100 % de pérdida | Sano |
| Desconectar la WAN | El equipo pierde toda salida | El tráfico pasa al LTE |
| Reconectar la WAN | — | El tráfico vuelve a la WAN (prioridad 1) |

<!-- CAPTURA: estado del VIRTUAL-WAN con ambos miembros sanos y luego con la WAN caída -->

## Troubleshooting

- **El health check del miembro en espera nunca sube:** busca una ruta estática que apunte al VIRTUAL-WAN o cualquier ruta que le gane a la del miembro.
- **`ping: sendto: Operation not permitted` desde el propio equipo:** el equipo no tiene ninguna ruta utilizable. Revisa la tabla de reenvío, no el enlace.
- **Cambiaste el health check y nada cambia:** `execute restartapp hmon`.
- **El CLI no es FortiOS:** usa `get`, `show`, `config` y `execute`, y se sale con `execute quit`. Si automatizas por SSH, limpia el paginador `--More--`.

## Lo que no dice la documentación

- La documentación muestra el diseño correcto, pero no advierte que una ruta estática al VIRTUAL-WAN **rompe en silencio** al miembro en espera. Todo se ve bien hasta el día en que se cae la fibra.
- Un respaldo que nunca se prueba no es un respaldo. Desconecta la WAN en una ventana de mantenimiento al menos una vez por trimestre.
- Sin un FortiGate controlador, el FortiExtender pasa solo de modo CAPWAP a modo local en cuanto recupera Internet.

## Limpieza y rollback

Antes de borrar la ruta estática, guarda la configuración actual. Si algo falla, restaurar la ruta devuelve el equipo a como estaba, con el mismo problema de fondo.

## Referencias

- [FortiExtender 7.6 Administration Guide](https://docs.fortinet.com/product/fortiextender/7.6)
