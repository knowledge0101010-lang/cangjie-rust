'use strict';
/**
 * ③ web — Huawei-related web search (best effort, no API key).
 * Uses DuckDuckGo's HTML endpoint; parses titles/urls/snippets with regex.
 * Results are short attributed snippets + links (like any search engine).
 * Optional site: filters let callers target developer.huawei.com etc.
 */

const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) hwsearch/0.1';

async function fetchWithTimeout(url, ms = 15000) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), ms);
  try {
    const res = await fetch(url, {
      signal: ctrl.signal,
      headers: { 'User-Agent': UA, 'Accept-Language': 'ko,en;q=0.8,zh-CN;q=0.6' }
    });
    return res;
  } finally {
    clearTimeout(timer);
  }
}

function decodeEntities(s) {
  return String(s || '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#x27;|&#39;/g, "'")
    .replace(/&nbsp;/g, ' ');
}

/** DDG result links are redirect-wrapped: extract the real target. */
function unwrapDdgUrl(href) {
  let url = decodeEntities(href);
  const m = /[?&]uddg=([^&]+)/.exec(url);
  if (m) url = decodeURIComponent(m[1]);
  if (url.startsWith('//')) url = 'https:' + url;
  return url;
}

/**
 * @param {string} query
 * @param {object} opts { site, max }
 *   site: restrict to a domain, e.g. 'developer.huawei.com'
 */
async function searchWeb(query, opts = {}) {
  const max = opts.max ?? 6;
  let q = query;
  if (opts.site) q += ` site:${opts.site}`;

  const url = 'https://html.duckduckgo.com/html/?q=' + encodeURIComponent(q);
  let res;
  try {
    res = await fetchWithTimeout(url);
  } catch (e) {
    return {
      source: 'web', query: q, ok: false,
      output: `웹 검색 실패 (${e.name === 'AbortError' ? '시간 초과' : '네트워크 오류'}): ${e.message}`
    };
  }
  if (!res.ok) {
    return {
      source: 'web', query: q, ok: false,
      output: `웹 검색 실패: HTTP ${res.status} — 네트워크 정책이나 일시적 오류일 수 있습니다.`
    };
  }

  const html = await res.text();

  // result blocks
  const items = [];
  const blockRe = /<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/g;
  let m;
  while ((m = blockRe.exec(html)) && items.length < max) {
    const url2 = unwrapDdgUrl(m[1]);
    const title = decodeEntities(m[2].replace(/<[^>]+>/g, '')).trim();
    items.push({ title, url: url2, snippet: '' });
  }

  // snippets
  const snipRe = /class="[^"]*result__snippet[^"]*"[^>]*>([\s\S]*?)<\/(?:a|td|div)>/g;
  let s;
  let i = 0;
  while ((s = snipRe.exec(html)) && i < items.length) {
    items[i].snippet = decodeEntities(s[1].replace(/<[^>]+>/g, '')).trim();
    i++;
  }

  return {
    source: 'web',
    query: q,
    ok: items.length > 0,
    output: items.length === 0
      ? '웹 검색 결과가 없거나 HTML 구조가 바뀌었습니다.'
      : items.map((it, idx) =>
          `[${idx + 1}] ${it.title}\n    ${it.url}${it.snippet ? '\n    ' + it.snippet.slice(0, 300) : ''}`
        ).join('\n')
  };
}

module.exports = { searchWeb };
