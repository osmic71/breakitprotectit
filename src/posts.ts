import { getCollection, type CollectionEntry } from 'astro:content';
import { ROUTES, type Lang } from './i18n';

export type Post = CollectionEntry<'posts'>;

export const langOf = (p: Post): Lang => (p.id.startsWith('en/') ? 'en' : 'es');
export const slugOf = (p: Post) => p.id.replace(/^(es|en)\//, '');
export const urlOf = (p: Post) => `${ROUTES[langOf(p)].post}${slugOf(p)}/`;

/** Con `npm run borradores` se ven también los borradores y los programados (solo en local). */
const PREVIEW = import.meta.env.DEV && process.env.BORRADORES === '1';

/** Visibles: sin borrador y con fecha de publicación alcanzada (publicación programada). */
export async function published(lang?: Lang) {
  const now = new Date();
  const all = await getCollection('posts', (p) => (PREVIEW || (!p.data.draft && p.data.publishDate <= now)) && (!lang || langOf(p) === lang));
  return all.sort((a, b) => b.data.publishDate.valueOf() - a.data.publishDate.valueOf());
}

export async function translationOf(p: Post) {
  if (!p.data.translationKey) return undefined;
  return (await published()).find((o) => o.data.translationKey === p.data.translationKey && langOf(o) !== langOf(p));
}

export function readingMinutes(p: Post) {
  const words = (p.body ?? '').replace(/```[\s\S]*?```/g, ' ').split(/\s+/).filter(Boolean).length;
  return Math.max(1, Math.round(words / 220));
}
