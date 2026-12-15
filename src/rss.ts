import rss from '@astrojs/rss';
import { SITE, UI, type Lang } from './i18n';
import { published, urlOf } from './posts';
export async function feed(lang: Lang, site: URL) {
  const posts = await published(lang);
  return rss({
    title: `${SITE.brand} (${UI[lang].langShort})`, description: UI[lang].tagline, site,
    customData: `<language>${lang === 'es' ? 'es' : 'en'}</language>`,
    items: posts.map((p) => ({ title: p.data.title, description: p.data.description, pubDate: p.data.publishDate, link: urlOf(p), categories: [p.data.categoria, ...p.data.tags] })),
  });
}
