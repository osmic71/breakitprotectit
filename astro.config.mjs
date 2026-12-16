import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';

export default defineConfig({
  site: 'https://breakitprotectit.com',
  integrations: [sitemap()],
  redirects: { '/archivo': '/articulos/', '/en/archive': '/en/articles/' },
  markdown: { shikiConfig: { theme: 'github-light' } },
});
