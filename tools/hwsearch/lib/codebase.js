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

/**
 * @param {string} query text or /regex/
 * @param {object} opts { root, maxHits, listMode }
 */
function searchCode(query, opts = {}) {
  const root = opts.root ? path.resolve(opts.root) : process.cwd();
  const hits = searchCodebase(root, query, { maxHits: opts.maxHits ?? 50 });

  const lines = [];
  const detected = detectProject(root, loadExtensions());
  if (detected) {
    lines.push(`[ext:${detected.extension}] ${detected.marker} 프로젝트 감지됨`);
  }

  if (hits.length > 0) {
    lines.push(...hits.map((h) => `${h.path}:${h.line}: ${h.text}`));
  } else {
    lines.push(`"${truncate(query, 60)}"에 대한 코드 검색 결과가 없습니다. (root: ${root})`);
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
