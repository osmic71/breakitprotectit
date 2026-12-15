import { feed } from '../../rss';
export const GET = (ctx) => feed('en', ctx.site);
