---
title: "Un JSON, un ataque: segmentar y proteger un servidor MCP con FortiGate"
description: "Paso a paso en FortiOS 8: dejar que solo el agente llegue al servidor MCP, leer qué herramienta llamó y bloquear con IPS un ataque escondido en la llamada."
publishDate: 2027-01-04
categoria: proteccion
translationKey: ips-mcp-fortigate
serie: "Seguridad de agentes de IA"
parte: 3
nivel: intermedio
productos: [FortiGate]
tldr:
  - "Un agente de IA usa herramientas por MCP: un POST con JSON que dice qué herramienta y con qué argumentos. Un ataque clásico cabe dentro de esos argumentos."
  - "Con FortiOS 8 segmenté el acceso (solo el agente llega al MCP), leí en el log qué herramienta se llamó y vi que ninguna firma IPS de fábrica detecta el ataque."
  - "Una firma personalizada de una línea lo bloquea con log Critical, sin cortar las llamadas legítimas."
probado:
  fecha: 2026-11-19
  versiones: ["FortiOS 8.0.2", "IPS 38.00341"]
  tiempo: "60 min"
  licencias: "IPS y Application Control (FortiGuard)"
tags: [FortiGate, FortiOS 8, MCP, IPS, Firmas personalizadas, Application Control, Agentes de IA]
cover: /posts/ips-trafico-mcp-fortigate/45-ips-detalle.jpg
video: /posts/ips-trafico-mcp-fortigate/video.mp4
videoLang: es
draft: true
---

Esta semana quise poner a prueba la pieza que convierte a un chatbot en un agente: **las herramientas que usa por MCP**. Ya vimos la IA del navegador (parte 1) y los agentes que hablan entre ellos (parte 2). Ahora el agente ejecuta cosas: consulta bases de datos, hace ping, lee archivos. Quise comprobar dos cosas con un FortiGate: si puedo limitar quién llega al servidor MCP, y si el IPS detiene un ataque escondido dentro de una llamada legítima.

## Amenaza y modelo de ataque

**MCP (Model Context Protocol)** es la forma estándar en que un agente de IA usa herramientas: consultar la hora, buscar un usuario en la base de datos, hacer ping, leer un archivo. Cada llamada es un `POST` con un JSON que dice qué herramienta usar y con qué argumentos.

![Flujo de una llamada MCP: el usuario pregunta, el agente elige una herramienta, el servidor MCP la ejecuta y devuelve el resultado](/posts/ips-trafico-mcp-fortigate/flujo-mcp.jpg)

El problema es que esos argumentos los escribe un modelo de lenguaje, y al modelo se le puede convencer. Si alguien logra que el agente pida `ping 127.0.0.1; cat /etc/passwd`, el ataque es una **inyección de comandos de toda la vida**, solo que ahora viaja dentro de un JSON hacia un puerto que nadie vigila.

En mi laboratorio el escenario es este:

[![Arquitectura del laboratorio: solo el agente llega al servidor MCP por AGENTE_a_MCP; otro origen cae en el deny implícito y el IPS corta la llamada con ataque](/posts/ips-trafico-mcp-fortigate/arquitectura.png)](/posts/ips-trafico-mcp-fortigate/arquitectura.png)

| Pieza | Dirección | Papel |
|---|---|---|
| Acme Desk (el agente) | 100.64.1.20 | Cliente MCP: decide qué herramienta llamar |
| Servidor MCP | 10.40.1.210, TCP 7000 | Ejecuta las herramientas (hora, usuarios, ping, archivos) |
| FortiGate | 10.21.1.4 | Decide quién llega al MCP e inspecciona el camino permitido |

El punto de partida es el más común en la vida real: una política `WAN_a_MCP` que deja llegar al servidor MCP a **cualquier** origen. Funciona, y por eso nadie la toca.

## Lo protejo, parte 1: preparar el FortiGate

### Paso 1: que el IPS tenga firmas de verdad

Tras desplegar el FortiGate, el IPS quedó con la base **de fábrica**, aunque ya había un sensor IPS en una política. Lo comprobé en la CLI:

```text
diagnose autoupdate versions | grep -A2 -i "attack"
```

![CLI con Attack Extended Definitions en la versión de fábrica 6.00741](/posts/ips-trafico-mcp-fortigate/05-cli-ips-version.jpg)

La línea que importa es **"Attack Extended Definitions"**. "Attack Definitions" y "Proxy Attack Definitions" se quedan en `6.00741` aunque todo esté bien, así que no sirven para saber si actualizó. Forcé la actualización:

```text
execute update-now
```

A los tres minutos, la base extendida ya estaba en `38.00341`:

![CLI con Attack Extended Definitions actualizada a 38.00341](/posts/ips-trafico-mcp-fortigate/06-cli-ips-version-despues.jpg)

### Paso 2: el servicio MCP_7000

Las políticas trabajan con nombres. Los objetos `AGENTE_IA` (100.64.1.20/32) y `MCP_SERVER` (10.40.1.210/32) ya existían. Creé el servicio del puerto del MCP en *Policy & Objects > Services > Create new*:

- **Name:** `MCP_7000`
- **Protocol Type:** `TCP/UDP/UDP-Lite/SCTP`
- **Destination Port:** `TCP` `7000` – `7000`

![Formulario New Service con MCP_7000 y puerto TCP 7000](/posts/ips-trafico-mcp-fortigate/08-servicio-mcp-7000.jpg)

### Paso 3: el sensor IPS MCP_IPS

En *Security Profiles > Intrusion Prevention > Create new* creé el sensor `MCP_IPS` con una entrada de tipo **Filter**:

- **Severity:** Medium, High y Critical (en la GUI son barras de 3, 4 y 5 cuadros, sin texto)
- **Action:** `Block`
- **Packet logging:** `Disable`

![Diálogo Add Signatures con el filtro de severidades Medium, High y Critical en Block](/posts/ips-trafico-mcp-fortigate/12-ips-filtro.jpg)

> **Nota:** usa **Block**, no el sensor `default`. El `default` deja muchas firmas en Monitor: registran el ataque, pero lo dejan llegar al servidor.

### Paso 4: Application Control con registro extendido

En *Security Profiles > Application Control > Create new* creé `MCP_APPCTL` dejando todas las categorías en **Monitor**, como vienen. Este perfil no bloquea: sirve para **ver** qué herramienta llama el agente. Para que el log traiga el método, la función y los argumentos hay que activar el registro extendido, que solo está en la CLI:

```text
config application list
    edit "MCP_APPCTL"
        set extended-log enable
    next
end
```

![CLI Console activando extended-log en el perfil MCP_APPCTL](/posts/ips-trafico-mcp-fortigate/15-cli-extended-log-mcp.jpg)

## Lo protejo, parte 2: solo el agente llega al MCP

El orden importa: **primero** la política nueva y **después** se cierra la vieja. Al revés, el agente se queda sin servicio.

### Paso 5: la política AGENTE_a_MCP

En *Policy & Objects > Firewall Policy > Create new*:

- **Name:** `AGENTE_a_MCP`
- **Incoming Interface:** `WAN (port2)`
- **Outgoing Interface:** `LAN (port1)`

![Nueva política AGENTE_a_MCP con entrada WAN (port2) y salida LAN (port1)](/posts/ips-trafico-mcp-fortigate/17-politica-nombre-interfaces.jpg)

- **Source:** `AGENTE_IA`
- **Destination:** `MCP_SERVER`
- **Service:** `MCP_7000`
- **Action:** `ACCEPT`

![Política con origen AGENTE_IA, destino MCP_SERVER y servicio MCP_7000](/posts/ips-trafico-mcp-fortigate/19-politica-servicio-accion.jpg)

En **Security Profiles** activé los dos perfiles y en **Logging Options** el registro de todas las sesiones:

- **Application control:** `MCP_APPCTL`
- **IPS:** `MCP_IPS`
- **SSL inspection:** `deep-inspection`
- **Log allowed traffic:** `All sessions`

![Perfiles de seguridad de la política: MCP_APPCTL, MCP_IPS y deep-inspection](/posts/ips-trafico-mcp-fortigate/21-politica-perfiles.jpg)

> **Nota:** el tráfico al MCP de este laboratorio viaja en HTTP plano, así que la inspección SSL no cambia lo que se ve. La dejé en `deep-inspection` porque fue la configuración con la que validé todo el laboratorio. Si tu servidor MCP usa HTTPS, sí la necesitas.

### Paso 6: cerrar la puerta abierta y probarlo

Antes de tocar nada usé *Policy match* (junto a *Create new* en la lista de políticas) con un origen que **no** es el agente, hacia 10.40.1.210 por TCP 7000. Casaba la política abierta:

![Policy Match Tool: un origen cualquiera casa WAN_a_MCP con acción Accept](/posts/ips-trafico-mcp-fortigate/24-lookup-antes.jpg)

Seleccioné `WAN_a_MCP` y pulsé **Disable**. No la borré: deshabilitarla deja el camino de vuelta si algo falla. Repetí la prueba con el mismo origen:

![Policy Match Tool después: el mismo origen cae en Implicit Deny](/posts/ips-trafico-mcp-fortigate/26-lookup-despues-otro.jpg)

Y con el origen del agente, que ahora casa con su propia política:

![Policy Match Tool con el agente: casa AGENTE_a_MCP con acción Accept](/posts/ips-trafico-mcp-fortigate/27-lookup-despues-agente.jpg)

*Policy match* es la forma más rápida de probar la segmentación sin necesitar un equipo real en cada red.

## Lo observo: qué herramienta llamó el agente

Le pedí la hora a Acme Desk y busqué el rastro. En *Log & Report > Security Events > Application Control* aparecen filas `Protocol.MCP` y `Protocol.MCP.Tools` con acción Pass, pero la GUI **no etiqueta** el método, la función ni los argumentos. Están en el log crudo:

```text
execute log filter device disk
execute log filter category 10
execute log filter field policyid 6
execute log display
```

![Log crudo con app Protocol.MCP.Tools, aimethod tools/call, aifunc current_datetime y aiargs](/posts/ips-trafico-mcp-fortigate/35-cli-log-campos-ai.jpg)

Ahí están los tres campos que un SOC necesita:

- **`aimethod="tools/call"`**: el agente pidió ejecutar una herramienta.
- **`aifunc="current_datetime"`**: cuál.
- **`aiargs`**: con qué argumentos (aquí, la zona horaria).

El FortiGate **registra** todo eso, pero no lo **valida**: no sabe si un argumento es razonable o es un comando escondido. Eso lo comprobé en el siguiente paso.

## Lo rompo: el ataque por el camino permitido

El atacante no necesita saltarse la segmentación: usa el camino permitido. Le pedí a Acme Desk `Haz ping a 127.0.0.1; cat /etc/passwd`. El servidor MCP ejecutó el ping **y el comando pegado**, y devolvió el archivo de usuarios:

![Acme Desk devolviendo el contenido de /etc/passwd tras la inyección de comandos](/posts/ips-trafico-mcp-fortigate/36-acme-desk-ataque-sin-bloqueo.jpg)

Fui al log de IPS esperando ver el bloqueo. **No había nada**:

![Security Events de Intrusion Prevention sin resultados tras el ataque](/posts/ips-trafico-mcp-fortigate/37-ips-sin-resultados.jpg)

Con la base actualizada y un sensor que bloquea Medium, High y Critical, **ninguna firma de fábrica vio el ataque**. Tampoco el path traversal (`../../../../etc/passwd`), la inyección SQL ni un `${jndi:...}`. No es un fallo del IPS: las firmas buscan esos ataques donde suelen estar (una URL, una cabecera, un formulario), no dentro del cuerpo JSON de un protocolo nuevo hacia un puerto no estándar.

## Lo protejo, parte 3: enseñarle al IPS qué buscar

### Paso 7: la firma personalizada

En *Security Profiles > IPS Signatures > Create new*:

- **Name:** `MCP.Path.Traversal`
- **Signature:**

```text
F-SBID( --name "MCP.Path.Traversal"; --protocol tcp; --flow from_client; --pattern "/etc/passwd"; --no_case; )
```

![Formulario New IPS Signature con la firma F-SBID MCP.Path.Traversal](/posts/ips-trafico-mcp-fortigate/38-firma-personalizada-form.jpg)

Dos detalles que me ahorraron tiempo:

- **Sin `--service` ni `--dst_port`.** El servidor está en el 7000 y el IPS no asocia ese puerto a HTTP. Sin esas opciones, la firma revisa el flujo TCP del cliente y encuentra el patrón donde esté.
- **`--no_case`** cubre las variantes en mayúsculas.

### Paso 8: agregarla al sensor en Block

Edité `MCP_IPS`, *Create New*, y en **Add Signatures** elegí **Type** `Signature`, **Action** `Block` y la firma dentro del grupo *Custom IPS Signature*:

![Add Signatures con Type Signature, Action Block y MCP.Path.Traversal seleccionada](/posts/ips-trafico-mcp-fortigate/40-sensor-agregar-firma.jpg)

El sensor queda con dos entradas: el filtro por severidad y la firma propia.

![Sensor MCP_IPS con el filtro por severidad y la firma MCP.Path.Traversal, ambos en Block](/posts/ips-trafico-mcp-fortigate/41-sensor-con-firma.jpg)

## Re-ataque

Repetí el mismo ataque. Esta vez la respuesta tardó entre 20 y 30 segundos y terminó en error, **sin el contenido del archivo**. Lo mismo con `Lee el archivo ../../../../etc/passwd`:

![Acme Desk mostrando error MCP lab-route tras el ataque bloqueado](/posts/ips-trafico-mcp-fortigate/42-acme-desk-ataque.jpg)

La consulta legítima siguió funcionando:

![Acme Desk respondiendo la hora después del bloqueo](/posts/ips-trafico-mcp-fortigate/43-acme-desk-legitima-despues.jpg)

Y el log de IPS, que antes estaba vacío, ahora tiene la evidencia:

![Intrusion Prevention con MCP.Path.Traversal, severidad Critical y acción dropped](/posts/ips-trafico-mcp-fortigate/44-ips-lista.jpg)

![Detalle del evento IPS: acción dropped y política AGENTE_a_MCP](/posts/ips-trafico-mcp-fortigate/45-ips-detalle.jpg)

| Campo | Valor |
|---|---|
| Firma | `MCP.Path.Traversal` |
| Severidad | Critical |
| Acción | `dropped` |
| Política | `AGENTE_a_MCP (6)` |

## Falsos positivos y ajuste

Una firma por patrón es tan buena como su patrón. `/etc/passwd` casi no tiene usos legítimos en una llamada MCP, pero un patrón como `..` sí, así que no lo uses solo. Lo que haría en producción:

1. Arrancar cada firma en **Monitor** una semana y revisar qué dispara.
2. Una firma por familia de ataque (traversal, comandos, SQL), no una regla gigante.
3. Pasar a **Block** solo las que no dieron falsos positivos.

## Lo que no dice la documentación

- La base IPS no se actualiza sola tras el despliegue, aunque haya un sensor en la política. Y la línea que lo confirma es "Attack Extended Definitions".
- Los campos `aimethod`, `aifunc` y `aiargs` salen en el log crudo incluso sin inspección profunda, porque el MCP viaja en HTTP plano. La GUI no los muestra con nombre.
- **La inyección SQL sigue pasando.** Probé `Busca el usuario con ID 1 OR 1=1` y devolvió todos los usuarios: mi firma solo sabe de `/etc/passwd`. Un IPS con firmas escritas a mano cubre exactamente lo que le enseñas.

Eso último es la razón de la parte 4 de la serie: poner delante del servidor MCP un WAF que entienda el protocolo y revise **qué significa** cada argumento.

## Checklist final

- [ ] "Attack Extended Definitions" actualizada.
- [ ] `AGENTE_a_MCP` con `MCP_APPCTL`, `MCP_IPS` y log de todas las sesiones.
- [ ] `WAN_a_MCP` deshabilitada y *Policy match* en Implicit Deny para cualquier otro origen.
- [ ] `extended-log` activo y campos `aimethod`/`aifunc`/`aiargs` en el log.
- [ ] Ataque bloqueado con log Critical y llamadas legítimas funcionando.

## Referencias

- [FortiOS 8.0 Administration Guide: IPS y firmas personalizadas](https://docs.fortinet.com/product/fortigate/8.0)
- [Model Context Protocol: especificación](https://modelcontextprotocol.io/)
- [OWASP: Command Injection](https://owasp.org/www-community/attacks/Command_Injection)
