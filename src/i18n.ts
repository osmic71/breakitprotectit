import type { Categoria } from './content.config';

export const LANGS = ['es', 'en'] as const;
export type Lang = (typeof LANGS)[number];

export const SITE = { author: 'Osmin Oliva', brand: 'Break it. Protect it.', linkedin: 'https://www.linkedin.com/in/osmin-otoniel-oliva-c%C3%B3rdova-534672b5/' };

/** Rutas por idioma: español en la raíz, inglés bajo /en/. */
export const ROUTES = {
  es: { home: '/', post: '/posts/', cat: '/categoria/', tag: '/etiqueta/', archive: '/articulos/', about: '/sobre-mi/', rss: '/rss.xml', series: '/series/', legal: '/aviso-legal/' },
  en: { home: '/en/', post: '/en/posts/', cat: '/en/category/', tag: '/en/tag/', archive: '/en/articles/', about: '/en/about-me/', rss: '/en/rss.xml', series: '/en/series/', legal: '/en/legal/' },
} as const;

export const CAT_SLUG: Record<Lang, Record<Categoria, string>> = {
  es: { firewall: 'firewall', ataques: 'ataques', secops: 'secops', proteccion: 'proteccion' },
  en: { firewall: 'firewall', ataques: 'attacks', secops: 'secops', proteccion: 'protection' },
};

export const CAT_LABEL: Record<Lang, Record<Categoria, string>> = {
  es: { firewall: 'Firewall', ataques: 'Ataques', secops: 'SecOps', proteccion: 'Protección' },
  en: { firewall: 'Firewall', ataques: 'Attacks', secops: 'SecOps', proteccion: 'Protection' },
};

export const CAT_DESC: Record<Lang, Record<Categoria, string>> = {
  es: {
    firewall: 'Políticas, VPN, SD-WAN e inspección de tráfico probadas en equipos reales.',
    ataques: 'Cómo se ve un ataque desde dentro: qué hace, qué deja en la red y en los logs.',
    secops: 'Detección, correlación y respuesta: del log a la acción en el SOC.',
    proteccion: 'Configuraciones que cierran la puerta, con la evidencia de que funcionan.',
  },
  en: {
    firewall: 'Policies, VPN, SD-WAN and traffic inspection tested on real gear.',
    ataques: 'What an attack looks like from the inside: what it does and what it leaves in the network and the logs.',
    secops: 'Detection, correlation and response: from the log to the SOC action.',
    proteccion: 'Configurations that close the door, with evidence that they work.',
  },
};

export const UI = {
  es: {
    langName: 'Español', langShort: 'ES', otherLang: 'en' as Lang,
    tagline: 'Laboratorios reales de firewall, ataques y SecOps.',
    heroTitle: 'Lo rompo, lo observo y lo protejo.',
    heroText: 'Cada semana, un laboratorio probado en equipos reales: el ataque o el problema, lo que se ve en los logs y la configuración que lo resuelve, con evidencia.',
    method: [
      ['Lo rompo', 'El ataque o el problema, explicado sin rodeos.'],
      ['Lo observo', 'Qué se ve en la red, en el firewall y en el SOC.'],
      ['Lo protejo', 'La configuración por GUI y CLI, con la prueba de que funciona.'],
    ],
    latest: 'Último laboratorio', recent: 'Laboratorios recientes', categories: 'Categorías', all: 'Ver todos',
    archive: 'Artículos', about: 'Sobre mí', categoriesNav: 'Categorías', menu: 'Menú', posts: 'Posts', rss: 'RSS',
    readingTime: (m: number) => `${m} min de lectura`, updated: 'Actualizado',
    toc: 'En este post', related: 'Sigue leyendo', prev: 'Anterior', next: 'Siguiente',
    translation: 'Read in English', availableIn: 'También en inglés',
    videoNote: (l: Lang) => (l === 'es' ? '' : 'Video narrado en inglés.'),
    level: { basico: 'Básico', intermedio: 'Intermedio', avanzado: 'Avanzado' },
    products: 'Probado en', tags: 'Etiquetas', none: 'Pronto el primer laboratorio en esta sección.',
    postsIn: (n: number) => `${n} ${n === 1 ? 'laboratorio' : 'laboratorios'}`,
    footer1: 'Laboratorios probados en equipos reales, con evidencia.',
    footer2: 'Las opiniones son personales y no representan a mi empleador. Nada de lo publicado contiene información de clientes.',
    series: 'Series', legal: 'Aviso legal', skip: 'Saltar al contenido',
    sheet: 'Ficha del laboratorio', testedOn: 'Fecha de prueba', versions: 'Versiones', labTime: 'Tiempo del lab', licenses: 'Licencias', levelL: 'Nivel', attackL: 'MITRE ATT&CK', atlasL: 'MITRE ATLAS',
    tldr: 'En resumen', part: (n: number) => `Parte ${n}`,
    ethicsTitle: 'Aviso de uso ético y legal',
    ethics: 'Contenido educativo y defensivo. Todo se reprodujo en un laboratorio propio y aislado, sin tocar sistemas de terceros, y no incluye código listo para explotar. Acceder o probar sistemas sin autorización expresa y por escrito es delito en la mayoría de los países. Si encuentras una vulnerabilidad real, repórtala de forma responsable al fabricante o al CERT de tu país.',
    notFound: 'Esta página no existe', notFoundText: 'Puede que el enlace esté roto o que el post aún no se haya publicado.',
    home: 'Inicio', serie: 'Serie',
    dateLocale: 'es-GT',
  },
  en: {
    langName: 'English', langShort: 'EN', otherLang: 'es' as Lang,
    tagline: 'Hands-on firewall, attack and SecOps labs.',
    heroTitle: 'I break it, watch it and protect it.',
    heroText: 'Every week, a lab tested on real gear: the attack or the problem, what shows up in the logs, and the configuration that fixes it, with evidence.',
    method: [
      ['Break it', 'The attack or the problem, explained plainly.'],
      ['Watch it', 'What shows up in the network, the firewall and the SOC.'],
      ['Protect it', 'The GUI and CLI configuration, with proof that it works.'],
    ],
    latest: 'Latest lab', recent: 'Recent labs', categories: 'Categories', all: 'See all',
    archive: 'Articles', about: 'About me', categoriesNav: 'Categories', menu: 'Menu', posts: 'Posts', rss: 'RSS',
    readingTime: (m: number) => `${m} min read`, updated: 'Updated',
    toc: 'In this post', related: 'Keep reading', prev: 'Previous', next: 'Next',
    translation: 'Leer en español', availableIn: 'Also in Spanish',
    videoNote: (l: Lang) => (l === 'en' ? '' : 'Video narrated in Spanish.'),
    level: { basico: 'Beginner', intermedio: 'Intermediate', avanzado: 'Advanced' },
    products: 'Tested on', tags: 'Tags', none: 'The first lab in this section is coming soon.',
    postsIn: (n: number) => `${n} ${n === 1 ? 'lab' : 'labs'}`,
    footer1: 'Labs tested on real gear, with evidence.',
    footer2: 'Opinions are my own and do not represent my employer. Nothing published contains customer information.',
    series: 'Series', legal: 'Legal notice', skip: 'Skip to content',
    sheet: 'Lab sheet', testedOn: 'Tested on', versions: 'Versions', labTime: 'Lab time', licenses: 'Licenses', levelL: 'Level', attackL: 'MITRE ATT&CK', atlasL: 'MITRE ATLAS',
    tldr: 'TL;DR', part: (n: number) => `Part ${n}`,
    ethicsTitle: 'Ethical and legal notice',
    ethics: 'Educational and defensive content. Everything was reproduced in my own isolated lab, never against third-party systems, and contains no weaponized code. Accessing or testing systems without express written authorization is a crime in most countries. If you find a real vulnerability, report it responsibly to the vendor or your national CERT.',
    notFound: 'This page does not exist', notFoundText: 'The link may be broken or the post may not be published yet.',
    home: 'Home', serie: 'Series',
    dateLocale: 'en-US',
  },
};

/**
 * Menú principal. Para agregar una sección nueva (por ejemplo «Recursos» o «Charlas»),
 * crea la página en src/pages/ y añade aquí una entrada { label, href } en el orden deseado.
 * Una entrada con `children` se muestra como menú desplegable.
 */
export type NavItem = { label: string; href?: string; children?: { label: string; href: string; desc?: string }[] };
export function nav(lang: Lang, cats: readonly Categoria[]): NavItem[] {
  const t = UI[lang], r = ROUTES[lang];
  return [
    { label: t.home, href: r.home },
    { label: t.archive, href: r.archive },
    { label: t.categoriesNav, children: cats.map((c) => ({ label: CAT_LABEL[lang][c], href: `${r.cat}${CAT_SLUG[lang][c]}/`, desc: CAT_DESC[lang][c] })) },
    { label: t.series, href: r.series },
    { label: t.about, href: r.about },
  ];
}

export function fmtDate(d: Date, lang: Lang) {
  return d.toLocaleDateString(UI[lang].dateLocale, { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' });
}

export function tagSlug(t: string) {
  return t.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '');
}
