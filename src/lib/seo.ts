import type { Locale } from '../i18n/translations';
import { switchLocalePath } from '../i18n/translations';

export const DEFAULT_SITE_URL = 'https://ocr.openbench.cv';
export const SITE_URL = (import.meta.env.SITE || DEFAULT_SITE_URL).replace(/\/$/, '');

export interface SeoMeta {
  title: string;
  description: string;
  pathname: string;
  locale: Locale;
  jsonLd?: Record<string, unknown> | Record<string, unknown>[];
}

export function getSiteBase(site?: URL | string): string {
  if (!site) return SITE_URL;
  return site.toString().replace(/\/$/, '');
}

export function getCanonicalUrl(pathname: string, site?: URL | string): string {
  const clean = pathname.startsWith('/') ? pathname : `/${pathname}`;
  return `${getSiteBase(site)}${clean}`;
}

export function getAlternateUrls(pathname: string, site?: URL | string) {
  const enPath = switchLocalePath(pathname, 'en');
  const zhPath = switchLocalePath(pathname, 'zh');
  return {
    en: getCanonicalUrl(enPath, site),
    zh: getCanonicalUrl(zhPath, site),
    xDefault: getCanonicalUrl(enPath, site),
  };
}

export function getOgImageUrl(site?: URL | string): string {
  const base = site ? new URL(site.toString()) : new URL(`${SITE_URL}/`);
  return new URL('/og-card.png', base).toString();
}
