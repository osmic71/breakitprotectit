import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

export const CATEGORIAS = ['firewall', 'ataques', 'secops', 'proteccion'] as const;

const posts = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/posts' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    // El post solo aparece en el sitio a partir de esta fecha (publicación programada).
    publishDate: z.coerce.date(),
    categoria: z.enum(CATEGORIAS),
    tags: z.array(z.string()).default([]),
    video: z.string().optional(),
    cover: z.string().optional(),
    draft: z.boolean().default(false),
  }),
});

export const collections = { posts };
