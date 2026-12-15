import { feed } from '../rss';
export const GET = (ctx) => feed('es', ctx.site);
