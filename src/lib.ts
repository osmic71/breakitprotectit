import { getCollection } from 'astro:content';

export const SITE = {
  title: 'Break it. Protect it.',
  tagline: 'Laboratorios reales de firewall, ataques y SecOps: lo rompo, lo observo y lo protejo.',
  author: 'Osmin Oliva',
};

export const CAT_LABEL: Record<string, string> = {
  firewall: 'Firewall',
  ataques: 'Ataques',
  secops: 'SecOps',
  proteccion: 'Protección',
};

/** Posts visibles: no borradores y con fecha de publicación ya alcanzada. */
export async function publishedPosts() {
  const now = new Date();
  const all = await getCollection('posts', ({ data }) => !data.draft && data.publishDate <= now);
  return all.sort((a, b) => b.data.publishDate.valueOf() - a.data.publishDate.valueOf());
}

export function fecha(d: Date) {
  return d.toLocaleDateString('es-GT', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' });
}
