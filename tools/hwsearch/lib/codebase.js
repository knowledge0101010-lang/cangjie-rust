'use strict';
/**
 * ② codebase — search the user's own code (current folder or --root).
 * Original implementation: bounded recursive scan with regex/text matching.
 * When an extension recognizes the root as its project type (e.g. a
 * Cangjie cjpm project), the result is annotated with that fact.
 */
const path = require('node:path');
const fs = require('node:fs');
const { searchCodebase, listFiles, truncate } = require('./util');
const { loadExtensions, detectProject } = require('./extensions');

/** Convert an extension's codeGlobs (["*.cj"]) into an ext list ["cj"]. */
function globsToExts(globs) {
  const out = [];
  for (const g of globs || []) {
    const m = /^\*\.([A-Za-z0-9]+)$/.exec(String(g || '').trim());
    if (m) out.push(m[1]);
  }
  return out;
}

/**
 * @param {string} query text or /regex/
 * @param {object} opts { root, maxHits, listMode, useExtGlobs }
 *   useExtGlobs: when the detected extension declares codeGlobs, restrict
 *   the search to those file types.
 */
function searchCode(query, opts = {}) {
  const root = opts.root ? path.resolve(opts.root) : process.cwd();

  const lines = [];
  const detected = detectProject(root, loadExtensions());

  let exts = null;
  if (detected && opts.useExtGlobs) {
    const ext = loadExtensions().find((x) => x.name === detected.extension);
    exts = globsToExts(ext && ext.capabilities && ext.capabilities.codeGlobs);
  }

  if (detected) {
    if (exts && exts.length > 0) {
      lines.push(`[ext:${detected.extension}] ${detected.marker} 프로젝트 감지됨 · 글로브 필터 적용: *.${exts.join(', *.')}`);
    } else {
      lines.push(`[ext:${detected.extension}] ${detected.marker} 프로젝트 감지됨`);
    }
    if (detected.gateCommand) {
      lines.push(`  게이트: hwsearch ${detected.gateCommand.replace('<dir>', root)}`);
    }
  }

  const hits = searchCodebase(root, query, { maxHits: opts.maxHits ?? 50, exts });
  if (hits.length > 0) {
    lines.push(...hits.map((h) => `${h.path}:${h.line}: ${h.text}`));
  } else {
    lines.push(`"${truncate(query, 60)}"에 대한 코드 검색 결과가 없습니다. (root: ${root}${exts ? ', 필터: ' + exts.map((e) => '*.' + e).join(' ') : ''})`);
  }

  return {
    source: 'code',
    root,
    query,
    ok: hits.length > 0,
    output: lines.join('\n')
  };
}

/** Structured hits for JSON mode. */
function searchCodeJson(query, opts = {}) {
  const root = opts.root ? path.resolve(opts.root) : process.cwd();
  return { source: 'code', root, query, hits: searchCodebase(root, query, { maxHits: opts.maxHits ?? 50 }) };
}

function overview(opts = {}) {
  const root = opts.root ? path.resolve(opts.root) : process.cwd();
  const entries = listFiles(root, { maxEntries: opts.maxEntries ?? 300 });
  const lines = entries.map((e) =>
    '  '.repeat(e.depth) + (e.type === 'dir' ? '📁 ' + e.name + '/' : '📄 ' + e.name)
  );
  return {
    source: 'code',
    root,
    query: '(tree)',
    ok: entries.length > 0,
    output: lines.join('\n') || '(빈 폴더)'
  };
}

module.exports = { searchCode, searchCodeJson, overview };
