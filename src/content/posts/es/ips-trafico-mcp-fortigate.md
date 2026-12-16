---
title: "Un JSON, un ataque: IPS para tráfico MCP en FortiOS 8"
description: "Las firmas IPS de fábrica no ven un path traversal escondido en una llamada MCP. Así lo comprobé y así lo bloqueé con una firma personalizada."
publishDate: 2026-12-28
categoria: proteccion
translationKey: ips-mcp-fortigate
serie: "Seguridad de agentes de IA"
parte: 2
nivel: intermedio
productos: [FortiGate]
tldr:
  - "Un agente de IA puede llevar un ataque clásico (path traversal, inyección de comandos) dentro del JSON de una llamada MCP."
  - "Con la base IPS actualizada, ninguna firma de fábrica lo detectó en FortiOS 8.0.2."
  - "Una firma personalizada de una línea lo bloquea, con log Critical, sin romper las llamadas legítimas."
probado:
  fecha: 2026-11-19
  versiones: ["FortiOS 8.0.2"]
  tiempo: "45 min"
  licencias: "IPS (FortiGuard)"
tags: [FortiGate, FortiOS 8, MCP, IPS, Firmas personalizadas, Agentes de IA]
draft: true
---

## Amenaza y modelo de ataque

**MCP (Model Context Protocol)** es la forma estándar en que un agente de IA usa herramientas: leer archivos, consultar una base de datos, abrir un ticket. Cada llamada es un `POST` con un JSON que dice qué herramienta usar y con qué argumentos.

El problema es que los argumentos los escribe un modelo de lenguaje, y al modelo se le puede convencer. Si un atacante logra que el agente pida el archivo `../../../../etc/passwd`, el ataque es un **path traversal de toda la vida**, solo que ahora viaja dentro de un JSON hacia un puerto que nadie vigila.

- **Qué se protege:** el servidor MCP y lo que hay detrás (archivos, sistemas, credenciales).
- **De quién:** cualquiera que pueda influir en lo que el agente lee: un correo, un ticket o una página web.
- **Qué necesita el atacante:** que el agente tenga una herramienta con acceso a archivos o comandos.

## Lo rompo

El servidor MCP del laboratorio escucha en **TCP 7000**. Desde el agente envié cuatro llamadas con ataques clásicos metidos en los argumentos, todas inofensivas para el laboratorio:

| Ataque | Argumento enviado (resumido) |
|---|---|
| Path traversal | `"path": "../../../../etc/passwd"` |
| Inyección de comandos | `"host": "8.8.8.8; cat /etc/passwd"` |
| Inyección SQL | `"cliente": "' OR '1'='1"` |
| Log4Shell | `"nombre": "${jndi:ldap://...}"` |

```json title="Llamada MCP con path traversal (recortada)"
{
  "jsonrpc": "2.0",
  "method": "tools/call",
  "params": { "name": "leer_archivo", "arguments": { "path": "../../../../etc/passwd" } }
}
```

## Lo observo

### Primero: que la base IPS esté al día

Tras desplegar el FortiGate, el IPS quedó con las firmas **de fábrica**, aunque ya había un sensor IPS en la política. Hay que forzar la actualización:

```text title="CLI de FortiGate"
execute update-now
diagnose autoupdate versions
```

Ojo con qué línea mirar. La que cambia es **"Attack Extended Definitions"** (en mi caso pasó de 6.741 a 38.341). "Attack Definitions" se quedó en 6.741, así que no sirve para saber si actualizó.

### Lo que ve la configuración por defecto

Con la base actualizada y el sensor IPS aplicado a la política, repetí las cuatro llamadas. **Ninguna disparó una firma.** Las cuatro llegaron al servidor MCP.

No es un fallo del IPS. Las firmas de fábrica buscan esos ataques donde suelen estar (una URL, una cabecera, un parámetro de formulario) y no dentro del cuerpo JSON de un protocolo nuevo hacia un puerto no estándar.

Lo que sí ve el FortiGate: en el log crudo por CLI aparecen los campos MCP `aimethod`, `aifunc` y `aiargs`, incluso sin inspección profunda. Es decir, **el firewall sabe qué herramienta se llamó y con qué argumentos**, pero ninguna firma lo convierte en un bloqueo.

<!-- CAPTURA: log crudo con aimethod/aifunc/aiargs de la llamada con path traversal -->

## Lo protejo

| Control | Valor por defecto | Valor recomendado | Impacto |
|---|---|---|---|
| Base IPS | De fábrica tras el despliegue | Actualizada (`execute update-now`) | Ninguno |
| Firma para MCP | No existe | Firma personalizada por patrón | Bloquea solo la llamada maliciosa |
| Acción | Monitor | Block | ⚠ Corta la sesión del agente |

### Aplicar

La firma personalizada que funcionó, aceptada tal cual por FortiOS 8.0.2:

```text title="Firma IPS personalizada"
F-SBID( --name "MCP.Path.Traversal"; --protocol tcp; --flow from_client; --pattern "/etc/passwd"; --no_case; )
```

Dos detalles que me ahorraron tiempo:

- **No pongas `--service` ni `--dst_port`.** El servidor está en el 7000 y el IPS no asocia ese puerto a HTTP. Sin esas opciones, la firma revisa el flujo TCP del cliente y encuentra el patrón.
- **`--no_case`** cubre variantes en mayúsculas.

En la GUI: *Security Profiles > IPS Signatures > Create New*, pega la firma y luego agrégala al sensor en *Security Profiles > Intrusion Prevention > IPS Signatures and Filters > Add Signatures* con acción **Block**.

```text title="CLI de FortiGate"
config ips custom
    edit "MCP.Path.Traversal"
        set signature "F-SBID( --name \"MCP.Path.Traversal\"; --protocol tcp; --flow from_client; --pattern \"/etc/passwd\"; --no_case; )"
        set action block
        set status enable
        set log enable
    next
end
```

<!-- VERIFICAR: sintaxis de config ips custom y cómo se agrega al sensor por CLI en 8.0.2 -->

### Auditar

```text title="CLI de FortiGate"
execute log filter category 4
execute log display
```

Qué debes ver: la firma `MCP.Path.Traversal` con severidad **Critical** y acción **dropped**.

## Re-ataque

Repetí la llamada con `../../../../etc/passwd`:

- El log mostró `MCP.Path.Traversal`, severidad Critical, acción **dropped**.
- El agente recibió un error a los **20 a 30 segundos** (la sesión se corta y el cliente espera hasta agotar el tiempo).
- Las llamadas legítimas a la misma herramienta **siguieron funcionando**.

<!-- CAPTURA: Log & Report > Security Events > Intrusion Prevention con la fila MCP.Path.Traversal -->

## Falsos positivos y ajuste

Una firma por patrón es tan buena como el patrón. `/etc/passwd` casi no tiene usos legítimos en una llamada MCP, pero un patrón como `..` sí, así que no lo uses solo. Mi recomendación:

1. Arranca la firma en **Monitor** una semana y revisa qué dispara.
2. Crea una firma por familia de ataque (traversal, comandos, SQL) en lugar de una regla gigante.
3. Pasa a **Block** solo las que no dieron falsos positivos.

## Lo que no dice la documentación

- La base IPS no se actualiza sola tras el despliegue, aunque haya sensor en la política.
- La línea que confirma la actualización es "Attack Extended Definitions", no "Attack Definitions".
- Para este caso no hizo falta inspección profunda. Los campos MCP ya aparecen en el log crudo con inspección de certificado o sin inspección. Lo que no hace la GUI es etiquetarlos como "AI Method/Function/Arguments".
- Una firma resuelve un patrón, no la clase de ataque. Para tráfico MCP expuesto, la defensa en profundidad pasa por un WAF que entienda la API, como FortiWeb, delante del servidor.

## Checklist final

- [ ] `diagnose autoupdate versions` muestra "Attack Extended Definitions" actualizada.
- [ ] Firma personalizada creada y en el sensor.
- [ ] Sensor aplicado a la política hacia el servidor MCP.
- [ ] Llamada maliciosa bloqueada con log Critical.
- [ ] Llamadas legítimas siguen funcionando.

En la parte 3 de la serie el ataque deja de ser técnico: un ticket bien redactado que convence a un agente de abrir el firewall.

## Referencias

- [FortiOS 8.0 Administration Guide: IPS custom signatures](https://docs.fortinet.com/product/fortigate/8.0)
- [Model Context Protocol: especificación](https://modelcontextprotocol.io/)
- [OWASP: Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal)
