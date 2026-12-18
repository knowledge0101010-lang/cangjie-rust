'use strict';
/**
 * ① docs — Huawei developer knowledge search.
 * Primary source: the local cangjie-coding knowledge base, queried through
 * its official script interface (search_docs.py). Falls back to a hint when
 * the skill is missing.
 */
const { run, truncate, findCangjieSkill } = require('./util');

/**
 * @param {string} query free-text query (Cangjie API, language feature, tool)
 * @param {object} opts { maxResults, domain }
 *   domain: 'language' | 'std' | 'stdx' | 'tools' | 'examples' | null
 * @returns {Promise<{source:string, query:string, ok:boolean, output:string}>}
 */
async function searchDocs(query, opts = {}) {
  const skill = findCangjieSkill();
  if (!skill) {
    return {
      source: 'docs',
      query,
      ok: false,
      output: 'cangjie-coding 스킬(knowledge.sqlite3)을 찾을 수 없습니다. ~/.agents/skills/cangjie-coding 설치가 필요합니다.'
    };
  }

  const args = ['scripts/search_docs.py', '--query', query, '--max-results', String(opts.maxResults ?? 3)];
  if (opts.domain) args.push('--domain', opts.domain);

  const res = await run('python', args, { cwd: skill.root, timeout: 45000 });
  if (!res.ok && !res.stdout) {
    return {
      source: 'docs',
      query,
      ok: false,
      output: '지식베이스 조회 실패: ' + truncate(res.stderr || res.err, 300)
    };
  }
  return {
    source: 'docs',
    query,
    ok: true,
    output: res.stdout.trim()
  };
}

module.exports = { searchDocs };
