import rss from '@astrojs/rss';
import { publishedPosts, SITE } from '../lib';
export async function GET(context) {
  const posts = await publishedPosts();
  return rss({
    title: SITE.title, description: SITE.tagline, site: context.site,
    items: posts.map((p) => ({ title: p.data.title, description: p.data.description, pubDate: p.data.publishDate, link: `/posts/${p.id}/` })),
  });
}
