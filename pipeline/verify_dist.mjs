#!/usr/bin/env node
/**
 * Static build integrity checker for OpenOCRBench dist/.
 * Verifies:
 *  1. Every internal href and src across all generated HTML files resolves in dist/
 *  2. All 4 benchmark PDFs, 4 WebP previews, and 1200x630 og-card.png exist in dist/
 *  3. Local pdfjs-dist worker exists in dist/vendor/pdf.worker.min.mjs
 *  4. Sitemap, robots.txt, and bilingual compliance pages (/about, /privacy) exist in dist/
 *  5. OG image meta tags and Cloudflare Analytics slot behave as expected
 */

import fs from 'node:fs';
import path from 'node:path';

const distDir = path.resolve(process.cwd(), 'dist');
if (!fs.existsSync(distDir)) {
  console.error('ERROR: dist/ does not exist. Run npm run build first.');
  process.exit(1);
}

function walkHtml(dir, out = []) {
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, ent.name);
    if (ent.isDirectory()) walkHtml(full, out);
    else if (ent.name.endsWith('.html')) out.push(full);
  }
  return out;
}

const htmlFiles = walkHtml(distDir);
const broken = [];

function resolvesInDist(urlPath) {
  const clean = urlPath.split('#')[0].split('?')[0];
  if (!clean || clean === '/') return fs.existsSync(path.join(distDir, 'index.html'));
  const rel = clean.replace(/^\/+/, '');
  const candidates = [
    path.join(distDir, rel),
    path.join(distDir, rel, 'index.html'),
    path.join(distDir, `${rel}.html`),
  ];
  return candidates.some((c) => fs.existsSync(c));
}

const attrRe = /(?:href|src)="(\/[^"]*)"/g;
for (const file of htmlFiles) {
  const html = fs.readFileSync(file, 'utf-8');
  let m;
  while ((m = attrRe.exec(html)) !== null) {
    const target = m[1];
    if (target.startsWith('//')) continue;
    if (!resolvesInDist(target)) {
      broken.push({ from: path.relative(distDir, file), target });
    }
  }
}

const requiredAssets = [
  'samples/invoice-en.pdf',
  'samples/financial-table-zh.pdf',
  'samples/arxiv-math-2col.pdf',
  'samples/scanned-contract.pdf',
  'samples/previews/invoice-en.webp',
  'samples/previews/financial-table-zh.webp',
  'samples/previews/arxiv-math-2col.webp',
  'samples/previews/scanned-contract.webp',
  'vendor/pdf.worker.min.mjs',
  'og-card.png',
  'about/index.html',
  'zh/about/index.html',
  'privacy/index.html',
  'zh/privacy/index.html',
  'robots.txt',
  'sitemap-index.xml',
  '_headers',
  'favicon.svg',
];

const missingAssets = requiredAssets.filter((a) => !fs.existsSync(path.join(distDir, a)));

const metaErrors = [];
for (const relHtml of ['index.html', 'zh/index.html', 'about/index.html', 'privacy/index.html']) {
  const full = path.join(distDir, relHtml);
  if (!fs.existsSync(full)) continue;
  const html = fs.readFileSync(full, 'utf-8');
  if (!html.includes('property="og:image"') || !html.includes('/og-card.png')) {
    metaErrors.push(`${relHtml}: missing og:image pointing to /og-card.png`);
  }
  if (!html.includes('name="twitter:image"') || !html.includes('name="twitter:card" content="summary_large_image"')) {
    metaErrors.push(`${relHtml}: missing twitter:card / twitter:image meta tags`);
  }
  const expectCf = Boolean((process.env.PUBLIC_CF_ANALYTICS_TOKEN || '').trim());
  const hasCf = html.includes('static.cloudflareinsights.com/beacon.min.js');
  if (expectCf !== hasCf) {
    metaErrors.push(`${relHtml}: Cloudflare Analytics beacon mismatch (expected=${expectCf}, found=${hasCf})`);
  }
}

console.log(`Checked ${htmlFiles.length} HTML routes in dist/`);
console.log(`Required assets present: ${requiredAssets.length - missingAssets.length}/${requiredAssets.length}`);

if (missingAssets.length > 0) {
  console.error('MISSING ASSETS:', missingAssets);
}
if (broken.length > 0) {
  console.error(`BROKEN INTERNAL LINKS (${broken.length}):`);
  for (const b of broken.slice(0, 30)) {
    console.error(`  ${b.from} -> ${b.target}`);
  }
}
if (metaErrors.length > 0) {
  console.error('META / ANALYTICS CHECK FAILURES:', metaErrors);
}

if (missingAssets.length > 0 || broken.length > 0 || metaErrors.length > 0) {
  process.exit(1);
}
console.log('ALL INTERNAL LINKS, COMPLIANCE ROUTES, OG TAGS & REQUIRED ASSETS VERIFIED OK (0 broken).');
