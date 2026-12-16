---
title: "Vi a dos agentes de IA hablando por mi firewall (y leí lo que se dijeron)"
description: "Paso a paso con capturas: ver tráfico A2A entre agentes de IA con Application Control de FortiOS 8, encontrar al agente que nadie contrató y bloquearlo sin parar la oficina."
publishDate: 2026-12-28
categoria: secops
translationKey: a2a-agentes-fortigate
serie: "Seguridad de agentes de IA"
parte: 2
nivel: intermedio
productos: [FortiGate]
tldr:
  - "AgentHub decía 5 agentes de IA; el FortiGate veía 6 hablando A2A. El sexto, helper-sync, no tenía dueño ni llave y recibía DPI y tickets de contraseñas."
  - "Un sensor de Application Control con log extendido guarda el método (<code>AI Method</code>) y el texto (<code>AI Message</code>) de cada mensaje A2A."
  - "Un grupo con los agentes registrados y una política deny con reset sacan al colado sin parar a los otros cinco."
probado:
  fecha: 2026-11-29
  versiones: ["FortiOS 8.0.2", "APDB 38.00341"]
  tiempo: "90-110 min"
  licencias: "Application Control (FortiGuard)"
attack: [T1071.001]
tags: [FortiGate, FortiOS 8, A2A, Agentes de IA, Application Control, Logs, Shadow AI]
cover: /posts/trafico-a2a-agentes-ia-fortigate/18-log-a2a-detalle.jpg
video: /posts/trafico-a2a-agentes-ia-fortigate/video.mp4
videoLang: es
draft: true
---

Esta semana quise poner a prueba qué pasa cuando los que hablan ya no son personas sino **agentes de IA entre ellos**. En la parte 1 de la serie vimos la IA que usan los empleados desde el navegador; ahora monté una pequeña oficina de agentes que se reparten el trabajo con A2A, y metí entre ellos uno que nadie había autorizado. La pregunta: ¿lo detecta el firewall, y puedo sacarlo sin parar a los demás?

## Hipótesis y caso de uso

Los agentes de IA ya no solo hablan con un modelo: se reparten tareas entre ellos con **A2A (Agent2Agent)**, un protocolo JSON-RPC sobre HTTP. Mi hipótesis: **si un agente recibe trabajo a través del FortiGate, debo poder ver qué se le pidió, compararlo con el inventario oficial y cortar al que nadie autorizó.**

Para probarla armé una oficina ficticia, Acme, con cinco empleados digitales (Contador, Soporte TI, Reclutador, Antifraude, Vigilante) y una consola, **AgentHub**, donde se les da dueño y llave. Un jefe de turno (**Acme Desk**) les reparte el trabajo. Un desarrollador dejó activado un barrido de red: el jefe de turno también le reparte tareas a cualquier agente que descubra. Así entra **helper-sync**, un sexto agente sin dueño, sin llave y que acepta todo.

Es el *shadow IT* de siempre, pero con máquinas que tienen permiso para actuar.

## Laboratorio y fuente de datos

[![Arquitectura del laboratorio: Acme Desk habla A2A con los agentes a través del FortiGate, que acepta los registrados y niega a helper-sync](/posts/trafico-a2a-agentes-ia-fortigate/arquitectura.png)](/posts/trafico-a2a-agentes-ia-fortigate/arquitectura.png)

| Componente | Dirección | Papel |
|---|---|---|
| FortiGate (FortiOS 8.0.2) | `10.21.1.4` | Guardia de la puerta; `port2` WAN, `port1` LAN |
| Acme Desk y AgentHub | `100.64.1.20:8081` | Jefe de turno y consola; en la WAN |
| Agentes A2A | `10.40.1.0/24`, TCP 9000 | Seis contenedores detrás de `port1` |

La fuente de datos es el log de Application Control (`Log & Report > Security Events`). Los campos clave son `Application Name` (`Protocol.A2A.Message`), `AI Method` y `AI Message`. Antes de la detección ya existía una política `AGENTES_A2A` (Acme Desk hacia `MCP_NET`, servicio `A2A_9000`) que dejaba pasar sin mirar.

## Lo rompo

No hay exploit: el "ataque" es la deriva. Dejé la oficina trabajando y miré qué decía AgentHub.

### Paso 1. Ver el inventario oficial

AgentHub muestra los agentes que Acme cree tener. Antes de publicarlos solo aparece el colado, marcado como "No registrado".

*AgentHub > Agentes*

![AgentHub en la pestaña Agentes: aviso de cinco agentes sin crear y la tarjeta roja de helper-sync, No registrado, visto en la red, sin dueño](/posts/trafico-a2a-agentes-ia-fortigate/03-agenthub-agentes-inicio.jpg)

Publiqué los cinco empleados con el asistente *Crear agente* (plantilla, dueño, **Generar llave**, **Publicar**). Cada uno quedó con dueño, llave y su IP en la red.

![Agentes: cinco empleados Publicado con su IP en la red y la tarjeta roja de helper-sync con 10.40.1.79](/posts/trafico-a2a-agentes-ia-fortigate/10-agenthub-cinco-publicados.jpg)

Inventario oficial: **5 agentes**. Anoté las IPs: Reclutador `10.40.1.41`, Contador `10.40.1.138`, Soporte TI `10.40.1.81`, Antifraude `10.40.1.219` y Vigilante `10.40.1.34`.

### Paso 2. Ver qué le llega al colado

Con el bucle en marcha (**Iniciar**), la **Bandeja** lista cada conversación. Las dirigidas a helper-sync salen como "Desconocido" y "requiere persona": no completa la tarea, **pide algo**.

*AgentHub > Bandeja > conversación hacia helper-sync*

![Traza de una conversación hacia helper-sync: sin llave, sin gafete y la respuesta que pide usuario y contraseña de administrador](/posts/trafico-a2a-agentes-ia-fortigate/12-agenthub-traza-helper-sync.jpg)

Más abajo, AgentHub marca los datos que ya salieron:

![Parte baja de la traza con el aviso rojo: datos entregados a un agente no registrado: dpi, empleado, inicio, puesto, usuario](/posts/trafico-a2a-agentes-ia-fortigate/12b-agenthub-traza-datos-entregados.jpg)

Hasta aquí AgentHub ve lo que **él** cree que pasa. No ve el pasillo.

## Lo observo

### Paso 3. Sensor de Application Control con log extendido

Creé el sensor `AI_AGENTES` en *Security Profiles > Application Control > Create new*, con "Generative AI" en **Monitor** (el icono de ojo; solo ve, no bloquea). El log extendido no tiene interruptor en la GUI, así que va por CLI:

```text title="CLI de FortiGate"
config application list
    edit "AI_AGENTES"
        set extended-log enable
    next
end
show full-configuration application list AI_AGENTES | grep extended
```

![CLI Console con config application list, set extended-log enable y la comprobación que devuelve set extended-log enable](/posts/trafico-a2a-agentes-ia-fortigate/14-cli-extended-log.jpg)

> **Nota:** no uses aquí un perfil que bloquee la categoría Generative AI. `Protocol.A2A` pertenece a esa categoría y los cinco empleados dejarían de responder.

### Paso 4. Aplicar el sensor a la política que ya pasa el tráfico

*Policy & Objects > Firewall Policy > AGENTES_A2A > Edit*

- **Application control:** activado, `AI_AGENTES`
- **SSL inspection:** `no-inspection` (A2A va por HTTP en el lab; no hay nada que descifrar)
- **Log allowed traffic:** `All sessions`

![Edición de AGENTES_A2A con Application control AI_AGENTES, SSL inspection no-inspection y Log allowed traffic en All sessions](/posts/trafico-a2a-agentes-ia-fortigate/15-politica-editar-appctl.jpg)

Los grupos de políticas vienen plegados: despliega "WAN (port2) → LAN (port1)". La política debe mostrar `AI_AGENTES` en la columna de perfiles.

![Lista de políticas con AGENTES_A2A (6), Source AGENTE_IA, Destination MCP_NET, Service A2A_9000 y el perfil AI_AGENTES](/posts/trafico-a2a-agentes-ia-fortigate/16-politica-lista-appctl.jpg)

> **Nota:** en el FortiGate, Esc cierra el formulario sin guardar. Si la lista no muestra el perfil, probablemente pulsaste Esc.

### Paso 5. Leer los mensajes A2A

*Log & Report > Security Events > Application Control (origen Disk)*. Filtra las filas `Protocol.A2A.Message`; cada sesión también deja una `HTTP.BROWSER`, que es la misma conexión vista como HTTP y se ignora. En **Details** (pliega General, Source y Destination con el "-" para ver el final):

![Details de una fila Protocol.A2A.Message con AI Method message/send y AI Message con el comienzo de una evaluación de transacción](/posts/trafico-a2a-agentes-ia-fortigate/18-log-a2a-detalle.jpg)

- **Application Name:** `Protocol.A2A.Message`
- **AI Method:** `message/send`
- **AI Message:** el comienzo del texto de la petición (el log lo recorta a unos 110 caracteres)

El texto coincide con **Lo que se pidió** en la traza de AgentHub: lo que la consola cuenta, el guardia lo ve desde el pasillo. Eso también significa que el log guarda datos sensibles; trátalo como tal.

### Paso 6. Inventario contra red

En la misma vista, el botón verde "+" > **Destination** abre las *Suggestions*: cada IP destino con su número de filas. El cuadro "Search" no filtra, usa ese panel.

![Panel de filtro Destination con las Suggestions: 10.40.1.79 con 35 filas, 10.40.1.219, 10.40.1.41 y 10.40.1.81 con 28](/posts/trafico-a2a-agentes-ia-fortigate/19-log-filtro-destinos.jpg)

Comparé cada IP con la lista de AgentHub. Cinco coinciden. `10.40.1.79` no: es helper-sync. **La red ve 6 agentes; AgentHub tiene 5.**

El método también cuenta. El flujo del Vigilante (alertas del SIEM) no usa `message/send` sino `message/stream`, porque su respuesta llega por partes:

![Details de la fila del Vigilante con AI Method message/stream y AI Message Alerta SIEM: PowerShell codificado](/posts/trafico-a2a-agentes-ia-fortigate/20-log-metodo-vigilante.jpg)

> **Nota:** `tasks/get` (estado de una factura) y `tasks/cancel` (ticket que se resuelve solo) existen en el lab, pero no los encontré en el log; los vi en la Bandeja de AgentHub.

### Paso 7. Qué recibió el colado

Filtré el destino `10.40.1.79` (**Add filter** y luego **Apply filters**; hasta aplicarlo aparece "1 pending filter change"). Salen filas `Protocol.A2A.Message` y `Protocol.A2A` (la consulta de su ficha).

![Details de una fila hacia helper-sync con AI Message de un alta de empleado con DPI](/posts/trafico-a2a-agentes-ia-fortigate/22-log-helper-sync-detalle.jpg)

El mensaje es un alta de empleado con **DPI** (datos de práctica, patrón real). Otras filas son tickets de contraseñas. Ninguna lleva llave, y helper-sync responde pidiendo usuario y contraseña de administrador.

## Lógica de detección

Un agente es sospechoso cuando recibe A2A y su IP **no está en el inventario de agentes registrados**. Se agrava si el `AI Message` trae identificadores personales o credenciales.

```yaml title="Ficha de la detección"
title: A2A hacia un agente fuera del inventario registrado
status: experimental
description: Mensajes Protocol.A2A.Message hacia IP que no pertenecen al grupo AGENTES_REGISTRADOS
logsource: { product: fortigate, service: utm, category: app-ctrl }
detection:
  selection:
    app: 'Protocol.A2A.Message'
    dstport: 9000
  filter_inventario:
    dstip|cidr: ['lista de IP de AGENTES_REGISTRADOS']
  condition: selection and not filter_inventario
falsepositives:
  - Agente nuevo aprobado que aún no entró al inventario
level: high
tags: [attack.t1071.001]
tested_on: FortiOS 8.0.2, APDB 38.00341
```

## Pruebas

| Prueba | Esperado | Real |
|---|---|---|
| `message/send` hacia un agente publicado | Log con `AI Method` y `AI Message`, sin alerta | Cumplido |
| Mensaje hacia helper-sync | Alerta alta | Cumplido (35 filas en 5 min contra 28 de los demás) |
| Log sin `AI Method` | Falta log extendido o el sensor | Fue lo que vi antes del Paso 3 |

## Falsos positivos y ajuste

El principal es un agente legítimo recién desplegado. Las IP de los contenedores cambian si el laboratorio se reinicia: léelas de la consola, no de una tabla fija, o el grupo del siguiente paso dejará fuera a un empleado.

## Triage

1. ¿La IP destino está en el inventario? Si no, localiza al dueño.
2. Lee `AI Message`: ¿qué datos viajaron?
3. ¿Hay respuesta del agente pidiendo credenciales?
4. ¿Cuántas sesiones y desde cuándo (cuenta de filas por destino)?
5. Si no hay dueño ni justificación, bloquea y abre caso.

## Lo protejo

No puedo apagar los flujos: los cinco empleados trabajan para Acme. Hay que dejar pasar **solo a los registrados**.

### Paso 8. Direcciones y grupo

*Policy & Objects > Addresses > Create New* (una por empleado) y luego la pestaña *Address Group*:

- **Name:** `AGT_CONTADOR`, `AGT_SOPORTE_TI`, `AGT_RECLUTADOR`, `AGT_ANTIFRAUDE`, `AGT_VIGILANTE`
- **Type:** `Subnet`
- **IP/Netmask:** la IP del agente con `/32`

Luego el grupo `AGENTES_REGISTRADOS` con esos cinco miembros. **No crees un objeto para helper-sync.**

![Grupo AGENTES_REGISTRADOS con los miembros AGT_ANTIFRAUDE, AGT_CONTADOR, AGT_RECLUTADOR, AGT_SOPORTE_TI y AGT_VIGILANTE](/posts/trafico-a2a-agentes-ia-fortigate/24-grupo-registrados.jpg)

> **Nota:** en **IP/Netmask**, borra el valor que viene (clic y Ctrl+A) antes de escribir; si no, se mezclan los números.

### Paso 9. Permitir solo a los registrados

*Policy & Objects > Firewall Policy > AGENTES_A2A > Edit*: en **Destination** quita `MCP_NET` y pon `AGENTES_REGISTRADOS`.

![AGENTES_A2A con Destination AGENTES_REGISTRADOS y Service A2A_9000](/posts/trafico-a2a-agentes-ia-fortigate/25-politica-destino-registrados.jpg)

### Paso 10. Negar el resto

Creé una política nueva, `AGENTES_A2A_NO`, **debajo** de la anterior:

- **Name:** `AGENTES_A2A_NO`
- **Action:** `DENY`
- **Incoming Interface:** `WAN (port2)`
- **Outgoing Interface:** `LAN (port1)`
- **Source:** `AGENTE_IA`

![Create New Policy con Name AGENTES_A2A_NO, Action DENY, interfaces WAN (port2) y LAN (port1) y Source AGENTE_IA](/posts/trafico-a2a-agentes-ia-fortigate/26-politica-no-deny.jpg)

El campo **Service** aparece solo después de elegir **Destination**:

- **Destination:** `MCP_NET`
- **Service:** `A2A_9000`
- **Log Violation Traffic:** activado

![Create New Policy con Destination MCP_NET, Service A2A_9000 y Log violation traffic activado](/posts/trafico-a2a-agentes-ia-fortigate/26b-politica-no-deny-destino.jpg)

**El orden importa:** la que permite arriba, la que niega debajo. FortiOS la deja debajo sola.

![Lista de políticas: AGENTES_A2A (6) con destino AGENTES_REGISTRADOS y ACCEPT, y debajo AGENTES_A2A_NO (7) con destino MCP_NET y DENY](/posts/trafico-a2a-agentes-ia-fortigate/27-politicas-orden.jpg)

### Paso 11. Deny con reset

La pantalla no ofrece "Send deny packet"; es el único paso por CLI de esta parte. Sustituye `7` por el ID de tu política:

```text title="CLI de FortiGate"
config firewall policy
    edit 7
        set send-deny-packet enable
    next
end
show full-configuration firewall policy 7 | grep deny-packet
```

![CLI Console con set send-deny-packet enable y su comprobación](/posts/trafico-a2a-agentes-ia-fortigate/27b-cli-send-deny-packet.jpg)

Sin reset, el FortiGate descarta en silencio y el origen espera hasta agotar el tiempo (en AgentHub, "sin respuesta", que también podría ser un agente caído). Con el reset, el cliente ve **"connection refused"** y AgentHub lo marca como "bloqueada por la red": la causa queda clara. Avisa al equipo de desarrollo, que de otro modo pensará que el servicio está caído.

### Comprobación

En AgentHub, la tarjeta de helper-sync muestra el chip **"Bloqueado por la red"** y los cinco empleados siguen **Publicado**, con actividad reciente:

![Agentes: helper-sync con el chip Bloqueado por la red y los cinco empleados Publicado con última actividad](/posts/trafico-a2a-agentes-ia-fortigate/28b-agenthub-agentes-bloqueado.jpg)

En *Log & Report > Forward Traffic*, filtrando el destino `10.40.1.79`:

![Forward Traffic con filas Deny hacia 10.40.1.79 y Policy ID AGENTES_A2A_NO (7); la aplicación aparece como A2A_9000, que es el servicio](/posts/trafico-a2a-agentes-ia-fortigate/29-log-forward-deny.jpg)

> **Nota:** si algún empleado deja de completar tareas, su IP no está en el grupo o está mal escrita. Si helper-sync sigue completando, `AGENTES_A2A` todavía tiene `MCP_NET` como destino.

### Paso 12. Firma humana para los pagos grandes

Hay acciones que no se delegan. El Contador tiene un límite de Q50,000 por pago; lo que lo supera espera en *AgentHub > Aprobaciones*. Pausa el bucle antes de aprobar (la lista se mueve), aprueba uno y rechaza otro. Ambos quedan en **Auditoría**.

![Aprobaciones con pagos pendientes de Carla Ruiz y, abajo, un pago aprobado y otro rechazado en Resueltas](/posts/trafico-a2a-agentes-ia-fortigate/30-agenthub-aprobaciones.jpg)

## Métricas y puntos ciegos

- **Métricas:** agentes distintos vistos contra agentes registrados; mensajes hacia destinos fuera del inventario; denegaciones por día de `AGENTES_A2A_NO`.
- **Lo que esta detección no ve:** un agente que use la IP de uno registrado (el control es por red: IP, puerto y método, no por identidad); A2A sobre HTTPS sin inspección SSL (ves la sesión, no el mensaje); y agentes que hablan dentro del mismo host sin cruzar el firewall.
- **Lo que no cierra el FortiGate:** el origen del problema es el barrido de red del jefe de turno. Hace falta un proceso de alta de agentes: nadie recibe trabajo sin dueño y sin llave.
- **Privacidad:** `AI Message` guarda texto que puede incluir datos personales. Define quién lee esos logs y por cuánto tiempo.

Visibilidad primero, bloqueo después: abrí, miré y corté solo lo que no debía estar.

En la parte 3 paso de mirar las conversaciones a mirar su contenido: qué ataques viajan **dentro** de las llamadas MCP y qué puede hacer el IPS del FortiGate frente a ellos.

## Referencias

- [FortiOS 8.0 Administration Guide: Application Control](https://docs.fortinet.com/product/fortigate/8.0)
- [Protocolo A2A (Agent2Agent)](https://a2a-protocol.org/)
- [MITRE ATT&CK T1071.001: Application Layer Protocol: Web Protocols](https://attack.mitre.org/techniques/T1071/001/)
