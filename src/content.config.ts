import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

export const CATEGORIAS = ['firewall', 'ataques', 'secops', 'proteccion'] as const;
export type Categoria = (typeof CATEGORIAS)[number];

// Los posts viven en src/content/posts/es/ y src/content/posts/en/.
// El idioma sale de la carpeta; translationKey enlaza un post con su traducción.
const posts = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/posts' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    publishDate: z.coerce.date(),
    updatedDate: z.coerce.date().optional(),
    categoria: z.enum(CATEGORIAS),
    tags: z.array(z.string()).default([]),
    translationKey: z.string().optional(),
    tldr: z.array(z.string()).default([]),
    serie: z.string().optional(),
    parte: z.number().optional(),
    probado: z.object({
      fecha: z.coerce.date().optional(),
      versiones: z.array(z.string()).default([]),
      tiempo: z.string().optional(),
      licencias: z.string().optional(),
    }).optional(),
    attack: z.array(z.string()).default([]),
    atlas: z.array(z.string()).default([]),
    nivel: z.enum(['basico', 'intermedio', 'avanzado']).default('intermedio'),
    productos: z.array(z.string()).default([]),
    video: z.string().optional(),
    videoLang: z.enum(['es', 'en']).optional(),
    cover: z.string().optional(),
    draft: z.boolean().default(false),
  }),
});

export const collections = { posts };
