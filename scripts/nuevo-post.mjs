// Crea un borrador de post con la plantilla fija del blog.
// Uso: npm run nuevo -- "Título del post" categoria AAAA-MM-DD
// categoria: firewall | ataques | secops | proteccion
// Si no das fecha, toma el próximo lunes libre después del último post en cola.
import fs from 'node:fs';
import path from 'node:path';

const [title, categoria = 'firewall', fechaArg] = process.argv.slice(2);
if (!title) { console.error('Uso: npm run nuevo -- "Título" categoria [AAAA-MM-DD]'); process.exit(1); }
const dir = 'src/content/posts';
const slug = title.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')
  .replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '');

function proximoLunesLibre() {
  const fechas = fs.readdirSync(dir).filter((f) => f.endsWith('.md'))
    .map((f) => fs.readFileSync(path.join(dir, f), 'utf8').match(/publishDate:\s*(\S+)/)?.[1])
    .filter(Boolean).map((s) => new Date(s));
  const base = new Date(Math.max(Date.now(), ...fechas.map((d) => d.getTime())));
  const d = new Date(Date.UTC(base.getUTCFullYear(), base.getUTCMonth(), base.getUTCDate() + 1));
  while (d.getUTCDay() !== 1) d.setUTCDate(d.getUTCDate() + 1);
  return d.toISOString().slice(0, 10);
}
const fecha = fechaArg ?? proximoLunesLibre();
const file = path.join(dir, `${slug}.md`);
if (fs.existsSync(file)) { console.error(`Ya existe ${file}`); process.exit(1); }

fs.writeFileSync(file, `---
title: "${title}"
description: "Una frase: qué problema resuelve este laboratorio."
publishDate: ${fecha}
categoria: ${categoria}
tags: []
draft: true
---

## Lo rompo: el problema

Qué quería lograr o qué ataque probé, y por qué importa.

## El laboratorio

Diagrama y equipos (sin IPs públicas, seriales ni nombres de clientes).

## Lo protejo: la configuración

### Por la GUI

### Por la CLI

\`\`\`text
config ...
end
\`\`\`

## Lo observo: la evidencia

Logs, comandos de verificación y capturas que prueban que funciona.

## Lo que no dice la documentación

Los detalles que encontré probando.

## Resumen
`);
console.log(`Creado ${file} (publica el ${fecha}; quita draft: true cuando esté listo)`);
