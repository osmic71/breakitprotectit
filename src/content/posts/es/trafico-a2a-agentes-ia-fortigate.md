---
title: "Vi a dos agentes de IA hablando por mi firewall (y leí lo que se dijeron)"
description: "Cómo detectar tráfico A2A entre agentes de IA con Application Control de FortiOS 8, qué queda en el log y cómo cortarlo cuando no está autorizado."
publishDate: 2026-12-21
categoria: secops
translationKey: a2a-agentes-fortigate
serie: "Seguridad de agentes de IA"
parte: 1
nivel: intermedio
productos: [FortiGate]
tldr:
  - "Los agentes de IA ya se hablan entre ellos con A2A, un protocolo JSON-RPC que viaja por HTTP y casi nunca por un puerto estándar."
  - "FortiOS 8 lo reconoce como <code>Protocol.A2A.Message</code> y, con registro extendido, guarda el método y el texto completo del mensaje."
  - "Con eso tienes visibilidad para el SOC y una política para cortar a los agentes que nadie autorizó."
probado:
  fecha: 2026-11-21
  versiones: ["FortiOS 8.0.2", "APDB 38.00341"]
  tiempo: "40 min"
  licencias: "Application Control (FortiGuard)"
attack: [T1071.001]
tags: [FortiGate, FortiOS 8, A2A, Agentes de IA, Application Control, Logs]
draft: true
---

## Hipótesis y caso de uso

Hace un año la pregunta era qué empleados usan ChatGPT. Hoy la pregunta incómoda es otra: **qué agentes de IA corren dentro de la red y con quién conversan**.

Los agentes ya no solo hablan con un modelo. También se delegan tareas entre ellos con **A2A (Agent2Agent)**, un protocolo abierto basado en JSON-RPC sobre HTTP. Un agente de compras le pide algo a un agente de inventario, que a su vez consulta a otro. Si uno de esos agentes es de un tercero, o alguien lo montó sin pasar por seguridad, por ese canal puede salir información sin que nadie lo vea.

La hipótesis del laboratorio es simple: **si un agente envía un mensaje A2A a través del FortiGate, debo poder verlo en el log, saber qué pidió y cortarlo si no está autorizado.**

## Laboratorio y fuente de datos

| Elemento | Detalle |
|---|---|
| Firewall | FortiGate-VM con FortiOS 8.0.2 |
| Firmas | Application Control (APDB 38.00341, firmas GenAI 38.00340) |
| Cliente | Agente que envía `message/send` por HTTP |
| Servidor | Agente A2A escuchando en **TCP 9000**, un puerto no estándar |
| Fuente de datos | Log de Application Control (`app-ctrl`) del FortiGate |

Usé el puerto 9000 a propósito. Ningún agente real se va a molestar en usar el 443 si nadie se lo exige, y una regla basada en puertos no lo vería.

<!-- CAPTURA: diagrama del lab (cliente → FortiGate → agente A2A en 9000) -->

## Lo rompo

El "ataque" aquí no es un exploit: es un agente que hace su trabajo sin que nadie lo haya autorizado. Le envié al agente servidor un mensaje A2A normal, del tipo que mandaría cualquier orquestador:

```json title="Mensaje A2A (message/send)"
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "message/send",
  "params": {
    "message": {
      "role": "user",
      "parts": [{ "kind": "text", "text": "Resume el reporte de ventas del trimestre" }]
    }
  }
}
```

Con la política que venía de fábrica, que solo permite y registra la sesión, el FortiGate dejó pasar el tráfico y en el log apareció solo una conexión TCP hacia el puerto 9000. Para el analista del SOC era tráfico web más, sin nada que lo distinguiera.

## Lo observo

### Antes de empezar: que las firmas existan

Me costó una tarde descubrirlo. En FortiOS 8 las firmas de Application Control, incluidas las de IA generativa, **solo se descargan si hay un perfil de Application Control aplicado a alguna política**. Sin eso, `execute update-now` responde "UPDATE successful" y las firmas siguen de fábrica.

```text title="CLI de FortiGate"
diagnose autoupdate versions | grep -A2 "Application Definitions"
```

Qué debes ver: una versión de la familia 38.x, no 6.x. Si ves la de fábrica, aplica primero el perfil a una política y vuelve a correr `execute update-now`.

### El perfil de Application Control

En la GUI: *Security Profiles > Application Control > Create New*. Lo importante:

- Agrega una entrada para la categoría **GenAI** con acción **Monitor** (en CLI, `pass` con `log enable`).
- Activa **registro extendido**. Sin él no aparecen los campos del mensaje.

```text title="CLI de FortiGate"
config application list
    edit "agentes-ia"
        set extended-log enable
        config entries
            edit 1
                set category <ID_GENAI>
                set action pass
                set log enable
            next
        end
    next
end
```

El ID de la categoría GenAI lo ves con `set category ?` dentro de la entrada. <!-- VERIFICAR: ID de la categoría GenAI en 8.0.2 -->

Aplica el perfil a la política que cruza el tráfico. No hizo falta inspección SSL profunda porque el agente hablaba HTTP en claro. Si tus agentes usan HTTPS, sí la necesitas para ver el contenido.

### Qué queda en el log

Repetí el mismo mensaje. Esta vez el log de Application Control mostró esto (recortado):

```text title="Log app-ctrl (recortado)"
app="Protocol.A2A.Message" appcat="GenAI" usecase="Utility_Tools"
aimethod="message/send"
aimessage="Resume el reporte de ventas del trimestre"
agent="<User-Agent del cliente>" hostname="10.10.20.50" dstport=9000
```

Tres datos cambian el trabajo del SOC:

- **`app="Protocol.A2A.Message"`**: el FortiGate reconoce el protocolo aunque vaya por un puerto que no es el suyo.
- **`aimethod`**: qué operación pidió el agente.
- **`aimessage`**: **el texto completo del mensaje**. Es justo lo que necesita una investigación, y por eso también es un dato sensible que conviene proteger.

Cada sesión deja además una fila `HTTP.BROWSER`. Es normal y no indica un segundo agente.

<!-- CAPTURA: Log & Report > Security Events > Application Control con la fila Protocol.A2A.Message -->

Para filtrar desde la CLI:

```text title="CLI de FortiGate"
execute log filter category 10
execute log filter field dstport 9000
execute log display
```

## Lógica de detección

La regla del SOC sale de esos campos:

| Condición | Severidad | Por qué |
|---|---|---|
| `app = Protocol.A2A.Message` hacia un destino fuera del inventario de agentes aprobados | Alta | Agente no autorizado o de un tercero |
| `aimessage` contiene términos de datos sensibles (clientes, salarios, credenciales) | Alta | Posible salida de información por un agente |
| A2A desde un equipo de usuario, no desde un servidor | Media | Agente instalado fuera del proceso de TI |
| A2A en un puerto distinto de los publicados por el equipo dueño | Media | Servicio montado sin registro |

## Pruebas

| Prueba | Esperado | Resultado |
|---|---|---|
| `message/send` legítimo hacia el agente aprobado | Log con `aimethod` y `aimessage`, sin alerta | Se cumple |
| Mismo mensaje hacia un agente no registrado | Alerta de severidad alta | Se cumple |
| Tráfico HTTP normal hacia el puerto 9000 | Solo `HTTP.BROWSER`, sin `Protocol.A2A.Message` | Se cumple |

## Falsos positivos y ajuste

El falso positivo más común es tu propio orquestador. Antes de alertar, arma un **inventario de agentes aprobados** (origen, destino, puerto y dueño) y exclúyelos de la regla de "agente desconocido". No los excluyas de la de datos sensibles: un agente aprobado también puede filtrar información.

## Triage

1. ¿El destino está en el inventario de agentes aprobados? Si no, identifica al dueño del equipo de origen.
2. Lee `aimessage`: ¿qué le pidió un agente al otro? ¿Mueve datos de clientes o credenciales?
3. Revisa el `agent` (User-Agent) para saber qué marco o librería lo envió.
4. Si no hay dueño ni justificación, aplica la política de bloqueo y abre un caso.

## Lo protejo

Visibilidad sin control solo sirve para documentar el incidente. Para los agentes no autorizados creé una política de **deny** con *Send ICMP/TCP reset* activado (`send-deny-packet enable`):

```text title="CLI de FortiGate"
config firewall policy
    edit 0
        set name "Bloqueo A2A no autorizado"
        set srcintf "port1"
        set dstintf "port2"
        set srcaddr "all"
        set dstaddr "Agentes-no-aprobados"
        set action deny
        set schedule "always"
        set service "A2A-9000"
        set send-deny-packet enable
        set logtraffic all
    next
end
```

Ojo con cómo se ve desde el lado del agente: el cliente recibe **"connection refused"** porque el reset llega al primer SYN, no a mitad de la conversación. Quien depure el agente pensará que el servicio está caído. Avisa al equipo de desarrollo para que no pierda horas buscando la falla en su código.

## Métricas y puntos ciegos

- **Métricas útiles:** agentes distintos vistos por semana, porcentaje de ellos en el inventario aprobado y mensajes con datos sensibles.
- **Puntos ciegos:** A2A sobre HTTPS sin inspección SSL (ves la sesión, no el mensaje) y agentes que hablan entre sí dentro del mismo servidor sin cruzar el firewall.
- **Privacidad:** `aimessage` guarda texto que puede contener datos personales. Define quién puede leer esos logs y cuánto tiempo se conservan.

En el próximo post de la serie paso de mirar a bloquear: qué pasa cuando el ataque viaja **dentro** del JSON de MCP y por qué las firmas IPS de fábrica no lo ven.

## Referencias

- [FortiOS 8.0 Administration Guide: Application Control](https://docs.fortinet.com/product/fortigate/8.0)
- [Protocolo A2A (Agent2Agent)](https://a2a-protocol.org/)
- [MITRE ATT&CK T1071.001: Application Layer Protocol: Web Protocols](https://attack.mitre.org/techniques/T1071/001/)
