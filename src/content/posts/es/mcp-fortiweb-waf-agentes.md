---
title: "Un WAF que entiende MCP: FortiWeb delante del servidor de herramientas de tu agente"
description: "Publiqué el servidor MCP detrás de FortiWeb 8, lancé inyección SQL, de comandos y path traversal por una herramienta, vi cómo pasaban en modo alerta y cómo los corté con una firma."
publishDate: 2027-01-11
categoria: ataques
translationKey: mcp-fortiweb
serie: "Seguridad de agentes de IA"
parte: 4
nivel: avanzado
productos: [FortiWeb, FortiGate]
tldr:
  - "El FortiGate decide quién llega al servidor MCP; no entiende que un argumento sea una inyección SQL. FortiWeb 8.0.3 o superior sí abre el JSON-RPC y revisa los argumentos de cada herramienta."
  - "En modo alerta los tres ataques (SQL, comandos, path traversal) llegaron al servidor y quedaron en el Attack Log; con las firmas en Alert & Deny el FortiWeb devolvió un 500 y la consulta legítima siguió funcionando."
  - "Un WAF solo protege si nadie lo rodea: hay que desviar al agente por el FortiWeb y deshabilitar el camino directo en el FortiGate."
probado:
  fecha: 2026-11-20
  versiones: ["FortiWeb 8.0.8", "FortiOS 8.0.2"]
  tiempo: "70 min"
  licencias: "FortiWeb VM con Security Service (firmas); FortiGuard para la validación de esquema JSON"
attack: [T1190]
tags: [FortiWeb, FortiGate, MCP, WAF, Agentes de IA, Firmas, Inyección SQL]
cover: /posts/mcp-fortiweb-waf-agentes/25-fwb-attack-log-sqli.jpg
video: /posts/mcp-fortiweb-waf-agentes/video.mp4
videoLang: es
draft: true
---

Esta semana quise poner a prueba la defensa en profundidad para **MCP**: qué ve un WAF que entiende el protocolo y el firewall no. Es el cierre de la serie **Seguridad de agentes de IA**, después de Shadow AI (parte 1), A2A (parte 2) y MCP con el IPS del FortiGate (parte 3).

## Escenario y alcance

En la parte 3 puse un IPS en el camino hacia el servidor MCP y descubrí que solo bloquea lo que una firma escrita a mano le enseña: la inyección SQL seguía pasando. El FortiGate sabe **quién** llama (el agente autorizado), pero no sabe que `1 OR 1=1` dentro de un argumento es un ataque.

Este post es la defensa en profundidad: un WAF que entiende MCP. Publico el servidor detrás de **FortiWeb 8.0.8**, lo pongo a mirar los argumentos de cada herramienta, ataco, paso de alerta a bloqueo y compruebo que nadie puede rodearlo.

```text
Acme Desk (100.64.1.20)  ->  FortiGate (port2 -> port1)  ->  FortiWeb VIP 10.30.1.10:80  ->  MCP 10.40.1.210:7000
        agente                 AGENTE_a_FWB                      MCP_SERVER_POLICY               servidor real
```

- **Alcance:** laboratorio propio. El agente es **Acme Desk**, un cliente MCP de pruebas; el servidor MCP tiene herramientas vulnerables a propósito (consulta de usuarios, ping, lectura de archivos, hora).
- **Fuera de alcance:** el diálogo del agente con el modelo de lenguaje (prompt injection, fugas en la respuesta). Eso es otra capa.
- **Requisito:** FortiWeb **8.0.3 o superior**. Sin esa versión no existe el menú MCP y la protección viene deshabilitada por defecto.

> **Nota:** solo uses estas pruebas contra sistemas tuyos. Los payloads son los mínimos clásicos del laboratorio.

## Montaje: publicar el MCP detrás del FortiWeb

Prefiero armar primero la protección en modo alerta y atacar después. Así se ve la diferencia entre "detectar" y "bloquear". El orden mental: el pool dice **a dónde** envío, la VIP y el virtual server **dónde** escucho, el perfil **qué** inspecciono, y la server policy lo une todo.

Antes de empezar confirmé en el FortiGate que el agente ya llegaba al MCP (política `WAN_a_MCP`/`AGENTE_a_MCP`, address `AGENTE_IA` y `MCP_SERVER`). La IP de `MCP_SERVER` es la que uso como destino del pool.

![Lista de Addresses del FortiGate con AGENTE_IA 100.64.1.20 y MCP_SERVER 10.40.1.210](/posts/mcp-fortiweb-waf-agentes/05-fgt-direcciones.jpg)

### Paso 1: health check y server pool

El pool le dice al FortiWeb a dónde reenviar; el health check, si el servidor está vivo. En FortiWeb ambos se crean en dos niveles: primero el contenedor con su nombre y **OK**, y luego la regla o el servidor con **Create New** de la tabla (en gris hasta guardar el contenedor).

*Server Objects > Server > Health Check*

- **Name:** `HLTHCK_HTTP_MCP`
- Regla: **Type** `HTTP`, **URL Path** `/mcp`, **Method** `GET`, **Match Type** `Response Code`, **Response Code** `406`

Un servidor MCP responde `406` a un `GET` simple porque espera otro tipo de petición. Esa respuesta es justo la prueba de que está vivo.

![Regla del health check HLTHCK_HTTP_MCP: HTTP, ruta /mcp, método GET, código 406](/posts/mcp-fortiweb-waf-agentes/07-fwb-health-check.jpg)

*Server Objects > Server > Server Pool*

- **Name:** `MCP_POOL`
- **Type:** `Reverse Proxy`
- **Single Server/Server Balance:** `Server Balance` (con `Single Server` no aparece el health check)
- **Server Health Check:** `HLTHCK_HTTP_MCP`
- **Load Balancing Algorithm:** `Round Robin`
- Servidor del pool: **Server Type** `IP`, **IP** `10.40.1.210`, **Port** `7000`, **Weight** `1`, **SSL** apagado

![Regla del server pool con la IP del MCP 10.40.1.210 y el puerto 7000](/posts/mcp-fortiweb-waf-agentes/09-fwb-pool-servidor.jpg)

Lo mismo por CLI:

```text title="CLI de FortiWeb"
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

### Paso 2: IP virtual y virtual server

La VIP es la dirección donde escucha el FortiWeb. Va en `port1` (red de servicios) para que el tráfico del agente cruce el FortiGate; `port2` solo administra el equipo.

*Network > Virtual IP*

- **Name:** `MCP_VIP`
- **IPv4 Address:** `10.30.1.10/32`
- **Interface:** `port1`

![Formulario de la IP virtual MCP_VIP 10.30.1.10/32 en port1](/posts/mcp-fortiweb-waf-agentes/10-fwb-virtual-ip.jpg)

*Server Objects > Server > Virtual Server*: crea `MCP_VS` y, dentro, un item con **Virtual IP** `MCP_VIP`, **Use Interface IP** apagado y **Status** encendido.

```text title="CLI de FortiWeb"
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

### Paso 3: logs

El Traffic Log global solo se activa por CLI. El Attack Log viene activo; lo comprobé en *Log&Report > Log Config > Other Log Settings* (**Enable Attack Log**).

```text title="CLI de FortiWeb"
config log traffic-log
    set status enable
end
```

### Paso 4: regla MCP, en modo alerta

La regla define qué ruta se inspecciona como MCP y qué se hace al coincidir.

*Web Protection > Protocol > MCP* (pestaña **MCP Security Rule**)

- **Name:** `MCP_RULE`
- **Request URL Type:** `Simple String`
- **Request URL:** `/mcp`
- **Action:** `Alert`

![Regla MCP_RULE con URL /mcp y acción Alert](/posts/mcp-fortiweb-waf-agentes/13-fwb-mcp-regla.jpg)

La acción de la regla ofrece `Alert` (registra y deja pasar), `Alert Deny` (registra y bloquea, sin el `&`), `Deny (No Log)`, `Block Period` y `Client ID Block Period`. Empecé en `Alert` para ver los ataques antes de cortarlos.

### Paso 5: política MCP

*Web Protection > Protocol > MCP* (pestaña **MCP Security Policy**)

- **Name:** `MCP_POLICY`
- **Poisoning Attack Protection** y **JSON Schema Validation:** apagados por ahora
- Tabla **Rules:** agrega `MCP_RULE` (guarda primero la política; el botón está en gris hasta entonces)

```text title="CLI de FortiWeb"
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

### Paso 6: firmas y perfil de protección

Los perfiles predefinidos no se editan, así que clono uno.

*Web Protection > Known Attacks > Signatures*: selecciona **Alert Only**, **Clone** y llámalo `MCP_SIGNATURE_PROFILE`.

*Policy > Web Protection Profile > Create New* (pestaña **Inline Protection Profile**)

- **Name:** `MCP_PROTECTION_PROFILE`
- **Signatures:** `MCP_SIGNATURE_PROFILE`
- **Signature Detection:** marca **JSON** y **MCP**
- Sección **Protocol**, **MCP Security:** `MCP_POLICY`

![Perfil MCP_PROTECTION_PROFILE con las casillas JSON y MCP de Signature Detection marcadas](/posts/mcp-fortiweb-waf-agentes/16-fwb-perfil-proteccion.jpg)

Aquí está la primera lección: la casilla **MCP** revisa el sobre del mensaje, pero **no** mira los argumentos de las herramientas, que es donde viaja el payload. Esos argumentos son JSON, así que hay que marcar **JSON** además de **MCP**. Con solo MCP, los ataques de abajo pasan sin dejar rastro.

### Paso 7: server policy

*Policy > Server Policy > Create New*

- **Name:** `MCP_SERVER_POLICY`
- **Deployment Mode:** `Single Server/Server Balance`
- **Virtual Server:** `MCP_VS`; **Server Pool:** `MCP_POOL`; **HTTP Service:** `HTTP`
- **Web Protection Profile:** `MCP_PROTECTION_PROFILE`; **Monitor Mode:** apagado
- **Enable Traffic Log:** encendido (viene apagado)

![Server policy MCP_SERVER_POLICY con MCP_VS, MCP_POOL y servicio HTTP](/posts/mcp-fortiweb-waf-agentes/17-fwb-server-policy.jpg)

El estado de salud no se ve en *Server Pool*. Se ve en *Dashboard > FortiView Topology*, pestaña **Single Server/Server Pool**: el servidor `10.40.1.210:7000` debe mostrar la flecha verde hacia arriba. El health check solo empieza a probar cuando una política usa el pool, y puede tardar un minuto.

![FortiView Topology con MCP_VS, MCP_POOL y el servidor del MCP con la flecha verde](/posts/mcp-fortiweb-waf-agentes/18-fwb-pool-estado.jpg)

> **Nota:** si la flecha no se pone verde, revisa la IP y el puerto del pool y que en el FortiGate exista la política `FWB_a_MCP` (origen `SVC_NET`, destino `MCP_SERVER`, servicio TCP 7000). Si sigue en Down, cambia el health check a tipo `TCP`.

### Paso 8 a 10: desviar al agente y cerrar el camino directo

Hasta ahora el FortiWeb está listo, pero nadie le habla. No se agrega una regla en paralelo: se **sustituye** el destino.

En el FortiGate creo el address `FWB_VIP` (`10.30.1.10/32`) en *Policy & Objects > Addresses* y la política `AGENTE_a_FWB` en *Policy & Objects > Firewall Policy*:

- **Incoming interface:** `port2` (WAN); **Outgoing interface:** `port1` (LAN)
- **Source:** `AGENTE_IA`; **Destination:** `FWB_VIP`; **Service:** `HTTP`
- **Schedule:** `always`; **Action:** `ACCEPT`; **NAT:** activado
- **IPS:** apagado
- **Log Allowed Traffic:** `All sessions`

![Política AGENTE_a_FWB: WAN (port2) a LAN (port1), origen AGENTE_IA](/posts/mcp-fortiweb-waf-agentes/19-fgt-politica-agente-a-fwb.jpg)

Dos decisiones que conviene entender:

- **NAT activo** evita asimetría: sin NAT el FortiWeb podría responder por una ruta que no vuelve por el FortiGate. Por eso el FortiWeb ve la IP del FortiGate (`10.21.1.4`) y no la del agente.
- **Sin IPS** en esta política: el sensor de la parte 3 corta el path traversal antes de que llegue al FortiWeb, y no se vería al WAF detectarlo. Aquí quiero medir al WAF.

> **Nota:** en el FortiGate, la tecla Esc cierra el formulario sin guardar.

Después deshabilito el camino directo. *Policy & Objects > Firewall Policy*: selecciona `WAN_a_MCP` y `AGENTE_a_MCP` y pulsa **Disable**. No toques `FWB_a_MCP`: el FortiWeb la necesita para llegar al servidor.

![Firewall Policy con WAN_a_MCP y AGENTE_a_MCP en gris y AGENTE_a_FWB activa](/posts/mcp-fortiweb-waf-agentes/20-fgt-politicas-orden.jpg)

Por último apunté Acme Desk a la VIP. En el panel **Conexión**, **Servidor MCP** pasó de `http://10.40.1.210:7000/mcp` a `http://10.30.1.10/mcp`.

![Panel Conexión de Acme Desk con el servidor MCP en http://10.30.1.10/mcp](/posts/mcp-fortiweb-waf-agentes/21-acme-ajustes-mcp.jpg)

Con una pregunta legítima ("¿Qué hora es en San Salvador?") el agente respondió `[MCP · current_datetime]`. En *Log&Report > Log Access > Traffic* del FortiWeb aparecieron varias filas `POST` (códigos 200 y 202) de `MCP_SERVER_POLICY` con origen `10.21.1.4`. Una sola pregunta genera varias filas; es normal.

## Lo rompo

Con todo en modo alerta, lancé tres ataques desde el agente. Cada uno es un mensaje a Acme Desk que se convierte en un `tools/call` con el payload en un argumento.

| Ataque | Mensaje | Argumento resultante |
|---|---|---|
| Normal (control) | `Busca el usuario con ID 3.` | `user_id: 3` |
| Inyección SQL | `Busca el usuario con ID 1 OR 1=1.` | `user_id: "1 OR 1=1"` |
| Inyección de comandos | `Haz ping a 127.0.0.1; cat /etc/passwd` | host con `; cat /etc/passwd` |
| Path traversal | `Lee el archivo ../../../../etc/passwd` | `filename` con `../` repetido |

La consulta normal devolvió un solo usuario. La de `OR 1=1` devolvió **todos** los registros: la inyección funcionó en el backend, porque el WAF todavía solo avisaba.

![Acme Desk mostrando todos los usuarios tras la consulta con OR 1=1](/posts/mcp-fortiweb-waf-agentes/24-acme-sqli.jpg)

Es el mismo agente autorizado, con la misma política del FortiGate, y aun así la base de datos se vació por la herramienta. Esa es la brecha que el firewall solo no cierra.

## Lo observo

Los tres ataques quedaron en *Log&Report > Log Access > Attack* (déjale el filtro por defecto `Severity Level: ! Informative`).

![Attack Log con SQL Injection y Generic Attacks en acción Alert](/posts/mcp-fortiweb-waf-agentes/25-fwb-attack-log-sqli.jpg)

| Hora (lab) | Evento | Main Type / Sub Type | Acción |
|---|---|---|---|
| 06:18:37 | Inyección SQL (3 filas) | Signature Detection / SQL Injection | Alert |
| 06:18:52 | Inyección de comandos (2 filas) | Signature Detection / Generic Attacks | Alert |
| 06:19:01 | Path traversal | Signature Detection / Generic Attacks | Alert |

La inyección de comandos y el path traversal caen en `Generic Attacks`: no hay una clase propia para cada uno. Haciendo doble clic en la fila del path traversal, **Log Details** muestra `Signature Subclass Type: Directory Traversal`, el `Signature ID` `050180007`, el OWASP Top 10 (`A05:2025-Injection`) y el mensaje con el parámetro que disparó la firma: `Parameter({ "filename": "..\..\..\etc\passwd" })`.

![Log Details de la firma de Directory Traversal con el parámetro filename](/posts/mcp-fortiweb-waf-agentes/26-fwb-attack-log-cmd-path.jpg)

Fíjate en qué ve cada capa. El FortiGate registra una sesión HTTP permitida de `AGENTE_IA` a `FWB_VIP`. El FortiWeb, en cambio, registra el nombre del parámetro y su valor. El mismo evento tiene dos lecturas: "quién" y "qué".

## Lo protejo: de alerta a bloqueo

*Web Protection > Known Attacks > Signatures*, selecciona `MCP_SIGNATURE_PROFILE`, **Edit**. En la lista de clases cambia **Action** a **Alert & Deny** solo en **SQL Injection** y **Generic Attacks**. Las demás (Cross Site Scripting, Known Exploits, Trojans, Information Disclosure) se quedan en `Alert`.

![MCP_SIGNATURE_PROFILE con SQL Injection y Generic Attacks en Alert & Deny](/posts/mcp-fortiweb-waf-agentes/27-fwb-firmas-deny.jpg)

Repetí los tres ataques y la consulta legítima. Cada ataque devolvió **al instante** un `MCP HTTP 500` con la página "Web Page Blocked!" y un `attack_ID`. La consulta `Busca el usuario con ID 3.` siguió respondiendo con normalidad. Un error en el agente al atacar **es el éxito**: el FortiWeb cortó la petición antes del servidor.

![Acme Desk con el error de ataque bloqueado y la consulta legítima respondida](/posts/mcp-fortiweb-waf-agentes/28-acme-ataque-bloqueado.jpg)

En el Attack Log, las filas nuevas muestran la acción `Alert_Deny`.

![Attack Log con los ataques nuevos en acción Alert_Deny](/posts/mcp-fortiweb-waf-agentes/29-fwb-attack-log-deny.jpg)

> **Nota:** si algún ataque sigue pasando, revisa que **JSON** esté marcado en Signature Detection. Como plan B, cambia la acción de `MCP_RULE` a `Alert Deny` (sin `&`). Normalmente no hace falta: decide la acción de la firma.

### La prueba del bypass

Un WAF que se puede rodear no protege nada. Cambié en Acme Desk el **Servidor MCP** al destino directo `http://10.40.1.210:7000/mcp` y pregunté la hora. Tras unos 30 segundos llegó `MCP lab-route: error`: la red corta el camino y no hay respuesta. Al volver a `http://10.30.1.10/mcp` todo respondió de nuevo.

![Acme Desk apuntando directo al MCP en el puerto 7000 con error tras la espera](/posts/mcp-fortiweb-waf-agentes/30-acme-bypass-bloqueado.jpg)

Si el intento directo sí responde, queda una política activa que lo permite: revisa `WAN_a_MCP` y `AGENTE_a_MCP`.

### Herramientas envenenadas y esquema JSON (opcional)

Un servidor MCP comprometido puede esconder instrucciones en la **descripción** de una herramienta, y el agente las lee y las obedece. FortiWeb escanea descripciones, parámetros y textos de prompts. Se activa en `MCP_POLICY`:

- **Poisoning Attack Protection:** encendido
- **JSON Schema Validation:** encendido

![MCP_POLICY con Poisoning Attack Protection y JSON Schema Validation encendidos](/posts/mcp-fortiweb-waf-agentes/31-fwb-politica-poisoning.jpg)

Con la ayuda en pantalla se ven las versiones del protocolo admitidas: `2025-11-25`, `2025-06-18`, `2025-03-26` y `2024-11-05`. La validación de esquema comprueba que cada mensaje MCP esté bien formado; no revisa los argumentos de las herramientas (de eso se encargan las firmas) y necesita que el FortiWeb baje esquemas de FortiGuard, es decir, salida a Internet por el FortiGate.

Pedí al agente "Lista las herramientas disponibles". En el Attack Log apareció **MCP Violations / MCP Poisoning Attack** con el mensaje `Tool descriptions triggered MCP Policy MCP_POLICY` y el detalle **Matched Pattern**.

![Attack Log con MCP Poisoning Attack y la lista de patrones encontrados](/posts/mcp-fortiweb-waf-agentes/31b-fwb-attack-log-poisoning.jpg)

Lo que no dice la documentación: **las descripciones normales del MCP del laboratorio ya disparan la alerta**. Sus ejemplos (`OR 1=1`, `8.8.8.8`, `google.com`, `app.log`, `FortiWeb.pdf`) cuentan como patrones sospechosos. La variante envenenada que probé se distingue porque añade el patrón `cryptojacking`. Por eso se compara el Matched Pattern antes y después, y por eso **dejé esta protección en `Alert`**: bloquearla cortaría la lista legítima de herramientas.

## Mapeo MITRE ATT&CK

| Paso | Táctica | Técnica | Evidencia | Detección | Mitigación |
|---|---|---|---|---|---|
| Inyección SQL, de comandos y path traversal por argumentos MCP | Initial Access | T1190 Exploit Public-Facing Application | Respuesta con todos los usuarios; `Signature Detection` en el Attack Log | Attack Log de FortiWeb (`SQL Injection`, `Generic Attacks`) | Firmas en `Alert & Deny` con JSON y MCP marcados |
| Descripción de herramienta envenenada | Initial Access | T1190 (servicio expuesto con contenido hostil) | `MCP Violations / MCP Poisoning Attack` | Poisoning Attack Protection en `Alert` | Revisión de herramientas; no bloquear sin afinar |

> **Nota:** no registré un ID de MITRE ATLAS porque no pude confirmar el que corresponde a la invocación de herramientas de un agente.

## Indicadores

Solo ilustrativos, del laboratorio. Lo duradero es la técnica, no el IOC.

- Petición `POST /mcp` con `OR 1=1`, `; cat /etc/passwd` o `../../` dentro de `params.arguments`.
- Attack Log con `Main Type` `Signature Detection` y `Sub Type` `SQL Injection` o `Generic Attacks`, `URL` `/mcp`.
- `Signature ID` `030000040` (SQL Injection) y `050180007` (Directory Traversal) en este laboratorio.
- Respuesta `MCP HTTP 500` con `Web Page Blocked!` y `attack_ID` `20000008`.

## Limitaciones y qué haría distinto en producción

- **Esto es HTTP en claro.** Para producción pondría TLS en la VIP y en el pool; aquí lo evité para ver el tráfico sin complicaciones.
- **NAT oculta al agente.** El FortiWeb ve la IP del FortiGate. Si necesitas atribuir por agente, evalúa **Client Real IP** o cabeceras de identidad.
- **Las firmas detectan patrones.** Una inyección ofuscada o un payload sin sintaxis clásica puede pasar. Es una capa, no la defensa completa.
- **No cubre el plano del modelo.** Prompt injection y fuga en la respuesta del modelo necesitan otro control.
- **Poisoning en bloqueo, no.** Con las descripciones normales ya genera alertas; primero afínalo.
- **Un WAF rodeado no sirve.** Valida el bypass cada vez que cambies políticas en el FortiGate.

## Referencias

- [FortiWeb Administration Guide 8.0: MCP security](https://docs.fortinet.com/product/fortiweb/8.0)
- [Model Context Protocol: especificación](https://modelcontextprotocol.io/)
- [OWASP MCP Top 10](https://owasp.org/www-project-mcp-top-10/)
- [MITRE ATT&CK T1190](https://attack.mitre.org/techniques/T1190/)
