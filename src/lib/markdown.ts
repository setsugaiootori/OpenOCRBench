/**
 * Safe, zero-dependency Markdown + sanitized HTML-table renderer
 * for displaying real OCR engine outputs cleanly in the browser and SSR.
 */

export function escapeHtml(input: string): string {
  return input
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function sanitizeInlineHtmlTable(html: string): string {
  // Allow only basic safe table tags emitted by OCR engines like MinerU / DeepSeek-OCR
  const placeholders: string[] = [];
  const allowedTagRe = /<(\/?)(table|thead|tbody|tr|th|td|sup|sub|br)(\s+(?:colspan|rowspan)="\d+")?\s*\/?>/gi;
  const tokenized = html.replace(allowedTagRe, (_match, slash, tag, attr) => {
    const clean = `<${slash}${tag.toLowerCase()}${attr || ''}>`;
    const idx = placeholders.push(clean) - 1;
    return `@@SAFE_TAG_${idx}@@`;
  });
  let escaped = escapeHtml(tokenized);
  escaped = escaped.replace(/@@SAFE_TAG_(\d+)@@/g, (_, idx) => placeholders[Number(idx)] || '');
  return escaped;
}

function renderInline(line: string): string {
  let out = escapeHtml(line);
  // Highlight PII redaction tokens if present
  out = out.replace(
    /(\[REDACTED_[A-Z_]+\]|█{4,})/g,
    '<span class="pii-badge">$1</span>',
  );
  // Inline code
  out = out.replace(/`([^`]+)`/g, '<code>$1</code>');
  // Bold
  out = out.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  // Italic
  out = out.replace(/(^|[^*])\*([^*]+)\*(?!\*)/g, '$1<em>$2</em>');
  return out;
}

export function renderMarkdownSafe(md: string): string {
  if (!md || !md.trim()) {
    return '<p class="text-slate-400 italic">(Empty output — engine extracted 0 characters from this document.)</p>';
  }

  const lines = md.replace(/\r\n/g, '\n').split('\n');
  const html: string[] = [];
  let inCode = false;
  let inUl = false;
  let i = 0;

  const closeUl = () => {
    if (inUl) {
      html.push('</ul>');
      inUl = false;
    }
  };

  while (i < lines.length) {
    const raw = lines[i];
    const trimmed = raw.trim();

    // Fenced code blocks
    if (trimmed.startsWith('```')) {
      closeUl();
      if (!inCode) {
        inCode = true;
        html.push('<pre><code>');
      } else {
        inCode = false;
        html.push('</code></pre>');
      }
      i++;
      continue;
    }
    if (inCode) {
      html.push(escapeHtml(raw) + '\n');
      i++;
      continue;
    }

    // Embedded raw HTML tables (common from MinerU / DeepSeek-OCR)
    if (trimmed.toLowerCase().startsWith('<table')) {
      closeUl();
      const tblLines = [raw];
      while (i + 1 < lines.length && !lines[i].toLowerCase().includes('</table>')) {
        i++;
        tblLines.push(lines[i]);
      }
      html.push(`<div class="overflow-x-auto">${sanitizeInlineHtmlTable(tblLines.join('\n'))}</div>`);
      i++;
      continue;
    }

    // Markdown pipe tables
    if (trimmed.includes('|') && i + 1 < lines.length && /^\s*\|?[\s:\-|]+\|?\s*$/.test(lines[i + 1]) && lines[i + 1].includes('-')) {
      closeUl();
      const splitRow = (r: string) =>
        r
          .trim()
          .replace(/^\|/, '')
          .replace(/\|$/, '')
          .split('|')
          .map((c) => c.trim());
      const headers = splitRow(raw);
      html.push('<div class="overflow-x-auto"><table><thead><tr>');
      for (const h of headers) {
        html.push(`<th>${renderInline(h)}</th>`);
      }
      html.push('</tr></thead><tbody>');
      i += 2;
      while (i < lines.length && lines[i].trim().includes('|')) {
        const cols = splitRow(lines[i]);
        html.push('<tr>');
        for (const c of cols) {
          html.push(`<td>${renderInline(c)}</td>`);
        }
        html.push('</tr>');
        i++;
      }
      html.push('</tbody></table></div>');
      continue;
    }

    if (!trimmed) {
      closeUl();
      i++;
      continue;
    }

    // Display equations $$...$$
    if (trimmed.startsWith('$$') && trimmed.endsWith('$$') && trimmed.length > 4) {
      closeUl();
      html.push(`<pre><code>${escapeHtml(trimmed.slice(2, -2).trim())}</code></pre>`);
      i++;
      continue;
    }

    // Headings
    const hMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (hMatch) {
      closeUl();
      const level = Math.min(3, hMatch[1].length);
      html.push(`<h${level}>${renderInline(hMatch[2])}</h${level}>`);
      i++;
      continue;
    }

    // Bullet lists
    const ulMatch = trimmed.match(/^[-*•]\s+(.+)$/);
    if (ulMatch) {
      if (!inUl) {
        html.push('<ul>');
        inUl = true;
      }
      html.push(`<li>${renderInline(ulMatch[1])}</li>`);
      i++;
      continue;
    }

    closeUl();
    html.push(`<p>${renderInline(trimmed)}</p>`);
    i++;
  }

  closeUl();
  if (inCode) html.push('</code></pre>');
  return html.join('\n');
}
