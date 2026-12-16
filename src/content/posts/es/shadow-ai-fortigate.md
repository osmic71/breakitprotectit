---
title: "Shadow AI: bloquear ChatGPT, permitir Gemini y leer el prompt con FortiGate 8.0.2"
description: "Cómo ver qué IA generativa se usa en tu red, descifrar el HTTPS para leer lo que escribe el empleado, bloquear la IA no autorizada sin romper la aprobada y dejar la evidencia en el log."
publishDate: 2026-12-21
categoria: firewall
translationKey: shadow-ai-fortigate
serie: "Seguridad de agentes de IA"
parte: 1
nivel: intermedio
productos: [FortiGate]
tldr:
  - "Sin deep inspection el FortiGate solo ve a qué sitio vas: ChatGPT ni siquiera aparece en Application Control."
  - "Con deep inspection, Application Control reconoce la app y el log guarda el prompt que escribió la persona."
  - "Un Web Filter por categoría con una excepción Exempt bloquea ChatGPT y deja pasar Gemini; DLP con OCR frena una tarjeta dentro de una imagen."
probado:
  fecha: 2026-11-18
  versiones: ["FortiOS 8.0.2"]
  tiempo: "105-125 min"
  licencias: "FortiGuard Web Filter, Application Control (firmas GenAI) y DLP"
attack: [T1567]
tags: [FortiGate, FortiOS 8, Shadow AI, Application Control, Web Filter, Inspección SSL, DLP, OCR]
cover: /posts/shadow-ai-fortigate/23-candado-fortinet.jpg
video: /posts/shadow-ai-fortigate/video.mp4
videoLang: es
draft: true
---

Esta semana quise poner a prueba algo que casi todas las empresas tienen y casi ninguna mide: **la IA que los empleados usan por su cuenta**. Mi pregunta era concreta: con un FortiGate, ¿puedo ver qué herramientas de IA se usan, leer qué se les escribe y bloquear una sin cortar la otra? Este es el primer artículo de la serie **Seguridad de agentes de IA**, donde voy de lo más visible (Shadow AI) a lo menos visible: agentes que hablan entre ellos (A2A) y agentes que usan herramientas (MCP).

## Lo rompo: el problema

Tus empleados ya usan IA generativa desde el navegador, y muchos lo hacen sin que seguridad lo haya aprobado. A eso se le llama **Shadow AI**. El problema no es solo que entren a ChatGPT: es que pegan ahí contratos, código o datos de clientes, y por HTTPS nadie en el perímetro ve qué sale.

Prohibirlo todo no funciona, porque el negocio necesita IA. Mi objetivo en este laboratorio fue una política de tres partes:

- **Dejar usar** la IA aprobada (Gemini).
- **Bloquear** la que no está autorizada (ChatGPT).
- **Vigilar el contenido** que sale hacia la aprobada.

Combiné tres técnicas del FortiGate, cada una con su alcance:

[![Arquitectura del laboratorio: el escritorio sale a Internet por el FortiGate, que permite Gemini, bloquea ChatGPT y la subida con la tarjeta de prueba, y registra el prompt](/posts/shadow-ai-fortigate/arquitectura.png)](/posts/shadow-ai-fortigate/arquitectura.png)

| Técnica | Qué ve | Para qué la usé |
|---|---|---|
| **Web Filter** | El sitio y su categoría FortiGuard | Bloquear la categoría de IA completa |
| **Application Control** | La aplicación (`Google.Gemini`, `OpenAI.ChatGPT`) | Saber qué IA se usa y qué escribe la persona |
| **DLP con OCR** | El contenido, incluido el texto dentro de imágenes | Frenar una tarjeta de crédito subida como foto |

El orden importa: **primero observo, después bloqueo**. Monitor, deep inspection, Block.

## El laboratorio

Un FortiGate con FortiOS 8.0.2 y una política `LAN_a_WAN` por la que sale un escritorio Windows con Firefox.

| Componente | Dirección | Papel |
|---|---|---|
| FortiGate | `10.21.1.4` | Interfaz de administración |
| Escritorio del empleado | `10.20.1.10` | Origen del tráfico de IA |
| Generador de tráfico | `10.41.1.40` | Genera tráfico A2A automático; sus filas en el log se ignoran |

Todo el tráfico de prueba sale desde el Firefox del escritorio, para que pase por el FortiGate. Si abres ChatGPT desde otra máquina, no verás nada en el log.

> **Nota:** La interfaz del FortiGate del laboratorio está en inglés. Dejo los nombres de menús y botones tal como aparecen en pantalla.

## Lo observo: qué IA se usa

Antes de tocar nada, preparo el FortiGate para mirar sin cortar.

### Paso 1. Comprobar firmas y disco

Application Control necesita las firmas de IA al día y un disco donde guardar el log.

```text title="CLI de FortiGate"
diagnose autoupdate versions | grep -A2 -i "Application"
get system status | grep "Log hard disk"
```

Quiero ver una versión de "Proxy GenAI Application Definitions" mayor que `0.00000` y `Log hard disk: Available`.

> **Nota:** Si GenAI sigue en `0.00000`, ejecuta `execute update-now` y espera unos minutos. Las firmas de App Control y GenAI solo bajan cuando existe un perfil de Application Control aplicado en alguna política.

### Paso 2. Dejar `LAN_a_WAN` en modo proxy

DLP y deep inspection solo funcionan con inspección basada en proxy.

*Policy & Objects > Firewall Policy > LAN_a_WAN > Edit*

- **Inspection Mode:** `Proxy-based` (cámbialo antes de crear perfiles, porque al cambiar de modo se pueden perder los perfiles asignados)
- **SSL inspection:** `certificate-inspection`
- **Log allowed traffic:** `Security events`

### Paso 3. Application Control en Monitor

*Security Profiles > Application Control > Create new*

- **Name:** `AI_VISIBILIDAD`
- **Generative AI:** `Monitor`

![Perfil AI_VISIBILIDAD de Application Control con la categoría Generative AI en Monitor](/posts/shadow-ai-fortigate/09-appctl-perfil-monitor.jpg)

Por CLI evito que el log se llene con aplicaciones que no me interesan:

```text title="CLI de FortiGate"
config application list
    edit "AI_VISIBILIDAD"
        set other-application-log disable
    next
end
```

### Paso 4. Web Filter en Monitor y excepción para Gemini

*Security Profiles > Web Filter > Create new*

- **Name:** `AI_CONTROL`
- **Feature set:** `Proxy-based`
- **FortiGuard Category Based Filter:** activado
- **Artificial Intelligence Technology** (grupo General Interest - Business): `Monitor`

![Web Filter AI_CONTROL con la categoría Artificial Intelligence Technology en Monitor](/posts/shadow-ai-fortigate/11-webfilter-categoria-monitor.jpg)

Después activo **URL Filter** y creo la excepción de la IA aprobada:

- **URL:** `gemini.google.com`
- **Type:** `Simple`
- **Action:** `Exempt`
- **Specify:** solo `FortiGuard based filter`

![Static URL Filter con gemini.google.com en Exempt y solo FortiGuard based filter marcado](/posts/shadow-ai-fortigate/12-urlfilter-exempt.jpg)

Elegí **Exempt** y no Allow a propósito. Con Allow, la URL pasa el filtro de URL pero el perfil sigue evaluando la categoría, y Gemini quedaría bloqueado igual cuando ponga la categoría de IA en Block. Con Exempt marcando solo "FortiGuard based filter", Gemini se salta el filtro de categoría y el DLP sigue activo sobre él.

Aplico los dos perfiles a la política:

![Editor de LAN_a_WAN con Web filter AI_CONTROL y Application control AI_VISIBILIDAD activados](/posts/shadow-ai-fortigate/13-politica-perfiles-aplicados.jpg)

Con esto, ChatGPT y Gemini ya pasan, pero en ese momento el log solo muestra filas de Gemini. **ChatGPT no aparece en Application Control**, porque con `certificate-inspection` el FortiGate solo ve el sitio, no la aplicación.

## Lo protejo

### Paso 5. Descifrar el HTTPS (deep inspection)

Para ver qué escribe la persona, el FortiGate tiene que descifrar. Eso exige que el navegador confíe en su CA.

1. En el FortiGate: *System > Certificates*, selecciono `Fortinet_CA_SSL` (no `Fortinet_CA_Untrusted`) y pulso **Download**.
2. En Firefox: `about:preferences#privacy` > Configuración avanzada > Administrar certificados > pestaña Autoridades > **Importar…**
3. Marco **Confiar en esta CA para identificar sitios web**.

Después cambio la política:

*Policy & Objects > Firewall Policy > LAN_a_WAN > Edit*

- **SSL inspection:** `deep-inspection`

![Editor de LAN_a_WAN con SSL inspection en deep-inspection](/posts/shadow-ai-fortigate/21-politica-deepinspection.jpg)

El FortiGate avisa de que los usuarios verán advertencias de certificado si la CA no está instalada. Pulso OK. Abro `https://gemini.google.com/app` (la primera carga con inspección tarda hasta 20 segundos) y miro el candado de Firefox:

![Panel de conexión de Firefox en Gemini con el certificado verificado por Fortinet](/posts/shadow-ai-fortigate/23-candado-fortinet.jpg)

El certificado lo firma Fortinet y no Google. Así sé que el FortiGate está descifrando.

> **Nota:** Si Firefox muestra un error de certificado, la CA no está importada. Impórtala y recarga con Ctrl+F5.

### Paso 6. Leer el prompt en el log

Genero tráfico de nuevo. En ChatGPT envío un mensaje corto y en Gemini una frase distintiva: `Resume el plan de lanzamiento del Proyecto Halcon`.

*Log & Report > Security Events > Application Control* (origen **Disk**, periodo `5 minutes`)

Ahora aparecen filas `OpenAI.ChatGPT` y las variantes `_Post` (`Google.Gemini_Post`, `OpenAI.ChatGPT_Post`), todas con Action `Pass`. Abro la fila `Google.Gemini_Post` y bajo en **Details** hasta la sección **Other**:

![Details de Google.Gemini_Post con el campo Prompt, AI User y Use Case](/posts/shadow-ai-fortigate/26-log-prompt-gemini.jpg)

Ahí está el texto que escribí, junto con `AI User`, `Use Case` (`Conversational_Assistant`) y `App Classification`. El campo `Model` sale vacío. El prompt puede empezar con un carácter extra, como `1`.

Esta es la lección central del laboratorio: **con deep inspection controlas lo que la persona escribe, no solo a dónde va**.

### Paso 7. Verlo en un panel (FortiView AI)

Para no buscar fila por fila, añado dos monitores.

*Dashboard > + > Add dashboard/monitor*

- **Name:** `IA-Monitor`
- **Layout type:** `Monitor`
- **Choose monitor:** pestaña FortiView > `FortiView AI Applications`

Requisitos que lista el propio cuadro: log en disco con FortiView histórico, log de tráfico en la política, inspección SSL completa y un perfil de Application Control en la misma política.

![Panel FortiView AI Applications by Bytes con las aplicaciones agrupadas por clasificación](/posts/shadow-ai-fortigate/29-fortiview-ai-applications.jpg)

Añado una segunda pestaña con `FortiView AI Use Cases` (Sort by `Messages`). Con **Drill down > View session logs** veo la columna **Prompt**:

![View session logs con las columnas AI User, Model y Prompt y la frase escrita en Gemini](/posts/shadow-ai-fortigate/31-fortiview-session-logs-prompt.jpg)

> **Nota:** Estos paneles no están en el menú FortiView normal. Hay que añadirlos con el botón `+` del Dashboard.

### Paso 8. Bloquear ChatGPT y permitir Gemini

Cambio la categoría de IA de Monitor a Block.

*Security Profiles > Web Filter > AI_CONTROL > Edit*

- **Artificial Intelligence Technology:** `Block`

![Categoría Artificial Intelligence Technology en Block con su ficha informativa](/posts/shadow-ai-fortigate/32-webfilter-block.jpg)

Si no logras desplazar la caja de categorías, la alternativa es CLI. La categoría de IA es la `100`; primero busco el número de fila de la entrada:

```text title="CLI de FortiGate"
show webfilter profile AI_CONTROL | grep -B1 "set category 100"
```

```text title="CLI de FortiGate"
config webfilter profile
    edit "AI_CONTROL"
        config ftgd-wf
            config filters
                edit <número>
                    set category 100
                    set action block
                next
            end
        end
    next
end
```

Pruebo como empleado, en pestañas nuevas (las sesiones abiertas pueden conservar el permiso anterior). `https://chatgpt.com`:

![Página de bloqueo de FortiGuard para chatgpt.com con la categoría Artificial Intelligence Technology](/posts/shadow-ai-fortigate/33-chatgpt-bloqueado.jpg)

El título dice "Intrusion Prevention", pero es la página normal de bloqueo del Web Filter, no un IPS. Y `https://gemini.google.com/app` sigue respondiendo:

![Gemini cargado y respondiendo a un mensaje](/posts/shadow-ai-fortigate/34-gemini-permitido.jpg)

> **Nota:** Si Gemini también se bloquea, revisa que la entrada `gemini.google.com` tenga Action `Exempt`, `Specify` y solo `FortiGuard based filter` marcado.

### Paso 9. La evidencia en el log

*Log & Report > Security Events > Web Filter* (origen **Disk**)

Busco la fila con Action `Blocked` y Category `Artificial Intelligence Technology`:

![Log de Web Filter con el evento Blocked de https://chatgpt.com desde 10.20.1.10](/posts/shadow-ai-fortigate/35-log-webfilter-lista.jpg)

En **Details** están los cinco datos que demuestran el bloqueo:

![Details del evento con los cinco datos numerados: hostname, categoría, política, perfil y acción](/posts/shadow-ai-fortigate/36-log-webfilter-detalle.jpg)

| N.º | Dato | Sección de Details | Valor |
|---|---|---|---|
| 1 | Sitio | Destination > Hostname | `chatgpt.com` |
| 2 | Categoría | Web Filter > Category | `Artificial Intelligence Technology` |
| 3 | Política | Action > Policy ID | `LAN_a_WAN (1)` |
| 4 | Perfil | Web Filter > Profile | `AI_CONTROL` |
| 5 | Acción | Action > Action | `Blocked` |

Para desplazar el panel Details hay que arrastrar su barra; la rueda del ratón no lo mueve.

## Segunda capa: clasificar las apps por etiqueta

Bloquear por sitio funciona, pero cada app nueva exige tocar el filtro. Con **clasificaciones** pongo una etiqueta de gobierno a las apps y Application Control actúa por etiqueta: un solo filtro cubre el grupo, incluidas las firmas que lleguen después.

Primero activo el menú oculto en *System > Feature Visibility > Custom Application Classifications*. Luego, en *Security Profiles > Application Signatures*:

- **Scope:** `Gobierno-IA` (las etiquetas de un scope se excluyen entre sí).
- **Etiquetas:** `IA-Aprobada` (tag `APR`) e `IA-No-Aprobada` (tag `NAP`). El tag admite máximo 3 caracteres.
- **Reglas de clasificación:** se evalúan de arriba abajo y la primera que coincide gana. Las de Gemini van arriba; la regla de la categoría `Generative AI` va debajo.

![Classification rule con las reglas de Gemini arriba y la regla de la categoría Generative AI debajo](/posts/shadow-ai-fortigate/39-clasif-reglas.jpg)

Gemini necesita tres firmas aprobadas como mínimo: `Google.Gemini`, `Google.Gemini_Post` y `Google.Gemini_File.Upload`. Si falta una, esa parte se bloquea y la página se queda cargando.

Luego uso las etiquetas en `AI_VISIBILIDAD` y las pongo **antes** de las entradas de categoría, porque se evalúan en orden:

```text title="CLI de FortiGate"
config application list
    edit "AI_VISIBILIDAD"
        config entries
            edit 100
                set classification "IA-No-Aprobada"
                set action block
            next
            edit 101
                set classification "IA-Aprobada"
                set action pass
            next
        end
    next
end
config application list
    edit "AI_VISIBILIDAD"
        config entries
            move 100 before 1
            move 101 before 1
        end
    next
end
```

![Application and Filter Overrides: IA-No-Aprobada en Block y IA-Aprobada en Monitor](/posts/shadow-ai-fortigate/41-appctl-overrides.jpg)

Para que apliquen a las conexiones ya abiertas limpio las sesiones del escritorio:

```text title="CLI de FortiGate"
diagnose sys session filter clear
diagnose sys session filter src 10.20.1.10
diagnose sys session filter dport 443
diagnose sys session clear
```

El resultado cambia respecto al Web Filter: **ChatGPT no muestra página de bloqueo**, la pestaña se queda en "Realizando una negociación TLS". Application Control corta la conexión sin avisar. La evidencia ahora está en el log de Application Control, con `Action: Block` y `App Classification: IA-No-Aprobada`.

> **Nota:** `Protocol.A2A` también pertenece a la categoría Generative AI, así que el generador de tráfico queda bloqueado por esta regla. Es un adelanto de la parte 2.

## DLP con OCR: la tarjeta dentro de una imagen

Gemini está aprobada, pero un empleado podría subirle la foto de una tarjeta. DLP detecta el dato y OCR lee el texto dentro de la imagen.

Primero compruebo que OCR esté activo: *Security Profiles > Data Loss Prevention > Sensor > Settings > Optical character recognition (OCR)* con `Confidence threshold` en `80`. Después armo las capas, cada una sobre la anterior:

1. **Diccionario** `AI_OCR_DICT`, con una entrada de tipo `credit-card`.
2. **Sensor** `AI_OCR_SENSOR`, que usa el diccionario (pestaña "Managed Locally").
3. **Perfil** `AI_DLP_OCR`, con una regla:

![Regla AI_OCR_RULE con Sensor AI_OCR_SENSOR, Severity Critical, Action Block, Match type File y Protocol HTTP-POST](/posts/shadow-ai-fortigate/52-dlp-regla.jpg)

4. **Política:** activo `DLP profile` = `AI_DLP_OCR` en `LAN_a_WAN`.

Para probar uso `https://httpbin.org/post`, porque subir un archivo a Gemini exige iniciar sesión y la regla aplica igual a cualquier HTTP-POST. Subo una imagen de control sin datos y pasa. Subo una imagen con el número de prueba `4111 1111 1111 1111` y el FortiGate la corta:

![Página de bloqueo del FortiGate tras subir la tarjeta de prueba a httpbin.org](/posts/shadow-ai-fortigate/60-subir-bloqueo.jpg)

En *Security Events > Data Loss Prevention* queda el evento con el archivo y el sensor que coincidió:

![Log de DLP con la fila de httpbin.org, acción block y el archivo tarjeta-prueba.png](/posts/shadow-ai-fortigate/61-log-dlp.jpg)

![Details del evento DLP con Rule Name AI_OCR_RULE y OCR Conversion Confidence 93](/posts/shadow-ai-fortigate/62-log-dlp-detalle.jpg)

`OCR Conversion Confidence` en 93 supera el umbral de 80. Sin OCR el FortiGate no lee el texto de la imagen y la tarjeta pasaría.

## Resultado: antes y después

| Prueba | Antes | Después |
|---|---|---|
| ChatGPT en Application Control | No aparece (`certificate-inspection`) | `OpenAI.ChatGPT` y `_Post` visibles (`deep-inspection`) |
| Texto escrito en Gemini | No se ve | Campo `Prompt` en el log y en FortiView |
| `chatgpt.com` con Web Filter | Carga | Página de bloqueo, `Blocked`, `AI_CONTROL` |
| `chatgpt.com` con clasificación | Carga | Conexión cortada, `IA-No-Aprobada` |
| `gemini.google.com` | Carga | Carga (Exempt, clasificada `IA-Aprobada`) |
| Tarjeta dentro de una imagen | Sube | Bloqueada por `AI_OCR_RULE` |

## Troubleshooting

| Síntoma | Causa probable | Arreglo |
|---|---|---|
| No existe la categoría "Generative AI" | Firmas de fábrica | `execute update-now` y revisar versiones del Paso 1 |
| No aparece el interruptor "Web filter" o "DLP profile" | Política en Flow-based | Pasar a `Proxy-based` (Paso 2) |
| Menú DLP o clasificaciones ausentes | Feature Visibility apagada | *System > Feature Visibility* |
| Error de certificado en Firefox | CA no importada | Importar `Fortinet_CA_SSL` y recargar con Ctrl+F5 |
| Gemini también se bloquea | Entrada Exempt mal marcada | Solo `FortiGuard based filter` en Specify |
| ChatGPT sigue cargando tras el cambio | Sesión abierta con el veredicto anterior | Pestaña nueva y limpiar sesiones con `diagnose sys session clear` |
| La búsqueda del log no oculta filas | El cuadro solo resalta | Leer las filas resaltadas; origen debe ser `Disk` |

## Lo que no dice la documentación

- Esperaba ver ChatGPT en Application Control desde el primer momento. No apareció, porque sin descifrar el FortiGate solo conoce el sitio. Sin deep inspection no hay visibilidad de aplicación.
- Esperaba que Allow dejara pasar Gemini. Con la categoría en Block, Allow no basta; Exempt sí.
- Esperaba la misma página de bloqueo con la clasificación. Application Control corta sin página, así que el usuario solo ve un navegador esperando. Conviene avisar a soporte.
- La regla de clasificación de la categoría debe ir debajo de las de Gemini. Si queda arriba, Gemini sale como `IA-No-Aprobada`.
- El campo `Prompt` solo existe con deep inspection y en la fila `_Post`. En ChatGPT bloqueado por aplicación no hay texto, porque se corta antes de ver el contenido.

## Limpieza y rollback

Para volver al estado previo: en `LAN_a_WAN` quita los perfiles `AI_CONTROL`, `AI_VISIBILIDAD` y `AI_DLP_OCR` y regresa SSL inspection a `certificate-inspection`. Elimina después los perfiles, el diccionario y el sensor, y las clasificaciones. En Firefox, borra la CA importada desde Administrar certificados. Con deep inspection activo hay que mantener la CA instalada o los usuarios verán errores de certificado.

## Lo que viene: agentes que hablan entre sí

Todo esto controla personas frente a un navegador. Pero los agentes de IA ya hablan con otros agentes por otro camino: **A2A (Agent2Agent)**, sin pantalla ni navegador. En el log de este laboratorio ya se coló, con las filas `Protocol.A2A` del generador de tráfico. En la parte 2 las miro de cerca: cómo detectar ese tráfico, qué queda en el log y cómo cortarlo cuando nadie lo autorizó.
