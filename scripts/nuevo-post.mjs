// Crea un borrador con la plantilla de su categoría.
// Uso: npm run nuevo -- "Título" categoria [es|en] [AAAA-MM-DD]
//   categoria: firewall | ataques | secops | proteccion
//   Sin fecha toma el próximo lunes libre. El post queda en draft: true.
// Para traducir: npm run nuevo -- "Title" categoria en  y copia translationKey del original.
import fs from 'node:fs';
import path from 'node:path';

const [title, categoria = 'firewall', lang = 'es', fechaArg] = process.argv.slice(2);
const CATS = ['firewall', 'ataques', 'secops', 'proteccion'];
if (!title || !CATS.includes(categoria) || !['es', 'en'].includes(lang)) {
  console.error('Uso: npm run nuevo -- "Título" firewall|ataques|secops|proteccion [es|en] [AAAA-MM-DD]');
  process.exit(1);
}
const root = 'src/content/posts';
const dir = path.join(root, lang);
const slug = title.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '');

function fechasEnCola() {
  return fs.readdirSync(dir).filter((f) => f.endsWith('.md'))
    .map((f) => fs.readFileSync(path.join(dir, f), 'utf8').match(/publishDate:\s*(\S+)/)?.[1])
    .filter(Boolean).map((s) => new Date(s));
}
function proximoLunesLibre() {
  const base = new Date(Math.max(Date.now(), ...fechasEnCola().map((d) => d.getTime())));
  const d = new Date(Date.UTC(base.getUTCFullYear(), base.getUTCMonth(), base.getUTCDate() + 1));
  while (d.getUTCDay() !== 1) d.setUTCDate(d.getUTCDate() + 1);
  return d.toISOString().slice(0, 10);
}
const fecha = fechaArg ?? proximoLunesLibre();
const file = path.join(dir, `${slug}.md`);
if (fs.existsSync(file)) { console.error(`Ya existe ${file}`); process.exit(1); }
const cuerpo = fs.readFileSync(`plantillas/${categoria}.md`, 'utf8');
const conAttack = categoria === 'ataques' || categoria === 'secops';

fs.writeFileSync(file, `---
title: "${title}"
description: "Una frase: qué problema resuelve este laboratorio."
publishDate: ${fecha}
categoria: ${categoria}
translationKey: ${slug}
nivel: intermedio
tldr:
  - "El problema, en una línea."
  - "La solución, en una línea."
  - "El resultado medido."
productos: [FortiGate]
probado:
  fecha: ${new Date().toISOString().slice(0, 10)}
  versiones: ["FortiOS 8.0.x"]
  tiempo: "45 min"
${conAttack ? 'attack: []\n' : ''}tags: []
# serie: "Nombre de la serie"
# parte: 1
# video: /posts/${slug}/video.mp4
# videoLang: es
# cover: /posts/${slug}/portada.jpg
draft: true
---

${cuerpo}`);
fs.mkdirSync(`public/posts/${slug}`, { recursive: true });
console.log(`Creado ${file} (publica el ${fecha}). Imágenes en public/posts/${slug}/`);
