# Break it. Protect it.

Blog semanal de laboratorios de firewall, ataques y SecOps. Sitio estático con Astro, publicado en GitHub Pages.

## Escribir un post

```bash
npm run nuevo -- "Título del post" firewall
```

Crea `src/content/posts/{es,en}/<slug>.md` con la plantilla (Lo rompo / El laboratorio / Lo protejo / Lo observo / Lo que no dice la documentación / Resumen), con `draft: true` y la fecha del próximo lunes libre. Categorías: `firewall`, `ataques`, `secops`, `proteccion`.

Imágenes y video del post: en `public/posts/<slug>/`, y se enlazan como `/posts/<slug>/archivo.jpg`.

Cuando el post esté listo, quita `draft: true` y haz commit. `npm run calendario` muestra la cola: qué sale cada lunes y qué sigue en borrador. **Sale solo el lunes de su `publishDate`** (el workflow corre cada lunes a las 08:00 de Guatemala). Puedes dejar varios posts en cola con fechas futuras.

## Ver el sitio en local

```bash
npm install
npm run dev
```

## Antes de publicar (limpieza)

- Sin seriales, IPs públicas propias, llaves, PSK/PPK reales ni salidas de `debug` con secretos (`| grep -v SK_`).
- Sin nombres de clientes ni capturas de portales de licencias.
- Solo marcas de los productos que se prueban; sitios de prueba comunitarios en lugar de otros fabricantes.

## Puesta en marcha (una sola vez)

1. **Dominio:** compra `breakitprotectit.com` (recomendado: Cloudflare Registrar, a precio de costo).
2. **Repositorio:** crea el repo público `breakitprotectit` en GitHub y sube este proyecto. GitHub Pages gratis requiere repo público.
   - El token de `gh` necesita el permiso `workflow` para subir `.github/workflows/`: `gh auth refresh -s workflow`.
3. **GitHub Pages:** en el repo, Settings › Pages › Source: **GitHub Actions**.
4. **DNS en Cloudflare** (con la nube en gris, «DNS only»):
   - 4 registros `A` para `@`: `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`
   - `CNAME` `www` → `osmic71.github.io`
5. En Settings › Pages pon `breakitprotectit.com` como dominio personalizado y activa **Enforce HTTPS** cuando aparezca el certificado.

GitHub desactiva los workflows programados de un repo público tras 60 días sin actividad; publicando cada semana no pasa, pero si lo dejas en pausa, reactívalo en la pestaña Actions.


## Bilingüe y estructura

Los posts en español van en `src/content/posts/es/` y los de inglés en `src/content/posts/en/`; una traducción comparte el mismo `translationKey`. Plantillas por tema en `plantillas/` y criterios en [docs/guia-editorial.md](docs/guia-editorial.md).

## Menú y foto

- **Menú principal:** se define en `nav()` dentro de `src/i18n.ts`. Para agregar una sección, crea la página en `src/pages/` (y su versión en `src/pages/en/`) y añade una entrada `{ label, href }`. Una entrada con `children` se muestra como menú desplegable.
- **Foto de «Sobre mí»:** guarda la imagen cuadrada en `public/images/osmin.jpg`; si no existe, se muestran las iniciales.
