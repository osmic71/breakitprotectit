#!/usr/bin/env node
// Lista la cola de publicación: qué post sale cada lunes y en qué estado está.
// Uso: npm run calendario
import { readdirSync, readFileSync } from 'node:fs';

const hoy = new Date();
const filas = [];
for (const lang of ['es', 'en']) {
  for (const f of readdirSync(`src/content/posts/${lang}`).filter((x) => x.endsWith('.md'))) {
    const fm = readFileSync(`src/content/posts/${lang}/${f}`, 'utf8').split('\n---\n')[0];
    const get = (k) => (fm.match(new RegExp(`^${k}:\\s*(.+)$`, 'm')) || [])[1]?.replace(/^["']|["']$/g, '');
    const fecha = new Date(get('publishDate'));
    const estado = get('draft') === 'true' ? 'borrador (no sale)' : fecha <= hoy ? 'publicado' : 'programado';
    filas.push({ fecha, lang, estado, titulo: get('title') });
  }
}
filas.sort((a, b) => a.fecha - b.fecha || a.lang.localeCompare(b.lang));
for (const r of filas) {
  const d = r.fecha.toISOString().slice(0, 10);
  console.log(`${d}  ${r.lang}  ${r.estado.padEnd(18)}  ${r.titulo}`);
}
console.log('\nLos programados salen solos el lunes de su fecha (build de las 08:00 de Guatemala).');
