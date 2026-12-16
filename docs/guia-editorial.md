# Guía editorial de Break it. Protect it.

Resumen de la investigación de diciembre de 2026 sobre cómo estructurar el blog y cada tema.

## Estructura del sitio

| Sección | Español | Inglés |
|---|---|---|
| Portada | `/` | `/en/` |
| Categorías | `/categoria/{firewall,ataques,secops,proteccion}/` | `/en/category/{firewall,attacks,secops,protection}/` |
| Series | `/series/` | `/en/series/` |
| Artículos | `/articulos/` | `/en/articles/` |
| Sobre mí | `/sobre-mi/` | `/en/about-me/` |
| Aviso legal | `/aviso-legal/` | `/en/legal/` |
| RSS | `/rss.xml` | `/en/rss.xml` |

- **Categoría** = uno de los 4 pilares, exactamente uno por post.
- **Serie** = laboratorios que se leen en orden (`serie` + `parte`).
- **Etiquetas** = tecnología o técnica (FortiGate, IPsec, ML-KEM…).

## Idioma

- El idioma lo da la carpeta: `src/content/posts/es/` o `src/content/posts/en/`.
- La traducción comparte el mismo `translationKey`. Con eso aparecen el botón «Read in English / Leer en español», el selector de idioma apunta al post traducido y se generan `hreflang` y `x-default` (español).
- Sin traducción no se crea página vacía: el selector lleva a la portada del otro idioma.
- Si el video está en otro idioma, pon `videoLang` y el post lo avisa.

## Cabecera de cada post

`tldr` (3 líneas), `nivel`, `productos`, `probado` (fecha de prueba, versiones, tiempo, licencias) y, en ataques y SecOps, `attack` (IDs de MITRE ATT&CK) y `atlas` (si es IA). El aviso de uso ético aparece solo en ataques y SecOps.

## Plantilla por tema (`plantillas/`)

| Tema | Enfoque | Largo |
|---|---|---|
| Firewall | Construir y operar: pasos en orden, cada uno con su verificación | 1.200–1.800 palabras |
| Protección | Control auditable: valor por defecto → recomendado → prueba de que bloquea | 1.000–1.500 |
| Ataques | Cadena de ataque, qué deja en red y logs, mapeo ATT&CK, mitigación | 1.200–1.800 |
| SecOps | Hipótesis, fuente de datos, regla, pruebas, falsos positivos, playbook, métricas | 1.200–2.000 |

Siempre: **Lo rompo / Lo observo / Lo protejo**, y al final la misma prueba del principio mostrando el resultado contrario.

## Configuración

- GUI primero para orientar (ruta en cursiva, captura recortada), CLI después como fuente de verdad copiable.
- Un bloque por objeto, `config … end` completo.
- Placeholders fijos: `<PSK_AQUI>`, `<IP_PEER>`, `<API_TOKEN>`; IPs de documentación; dominio `example.com`.
- Evidencia: comando → salida recortada → «qué debes ver».

## Qué no se publica

Payloads listos para usar, exploits contra terceros, fallas sin parche (primero se reportan al fabricante o al CERT), datos de clientes, IPs públicas reales, seriales, tokens o contraseñas.

## Checklist antes de publicar

- [ ] Capturas recortadas; sin IPs públicas, hostnames, seriales, correos ni nombres de clientes.
- [ ] Buscar en las salidas de CLI: `ENC`, `psksecret`, `password`, `token`, `api-key`, `private-key`.
- [ ] Tapar con recuadro opaco o recrear con datos de ejemplo (nunca desenfoque).
- [ ] Quitar metadatos EXIF de las imágenes.
- [ ] Reabrir la imagen final ampliada.
- [ ] Rotar cualquier credencial que haya aparecido.
- [ ] Revisar con `npm run borradores` (muestra borradores y programados en local) y quitar `draft: true`.

## Ideas de títulos

| Tema | Español | English |
|---|---|---|
| Firewall | Cuando se cae la fibra: SD-WAN con respaldo LTE que sí conmuta | When the Fiber Dies: SD-WAN Failover to LTE, Tested |
| Firewall | Tu inspección SSL está ciega (y cómo lo comprobé) | Your SSL Inspection Is Blind (And How I Proved It) |
| Protección | Un JSON, un ataque: IPS para tráfico MCP | One JSON, One Exploit: IPS Signatures for MCP Traffic |
| Protección | 7 valores por defecto de FortiOS que debes cambiar hoy | 7 FortiOS Defaults You Should Change Today |
| Ataques | Herramienta envenenada: cuando el servidor MCP te miente | Poisoned Tool: When Your MCP Server Lies to You |
| Ataques | DNS: el canal que nadie vigila | DNS: The Channel Nobody Watches |
| SecOps | Detecté tráfico A2A de agentes de IA en FortiAnalyzer | I Caught AI Agent A2A Traffic in FortiAnalyzer |
| SecOps | Mi regla dio 200 falsos positivos; así los bajé a 3 | My Rule Fired 200 False Positives; Here's How I Cut It to 3 |
