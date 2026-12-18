#!/usr/bin/env node
'use strict';
/**
 * hwsearch — Huawei ecosystem search CLI.
 * Sources:
 *   --docs   ① local Huawei/Cangjie developer knowledge (cangjie-coding KB)
 *   --code   ② own codebase search (cwd or --root)
 *   --web    ③ Huawei web content (DuckDuckGo, best effort)
 *   --local  ④ installed Huawei software / toolchain / env scan
 *
 * Usage:
 *   hwsearch "ArrayList 정렬"          (all sources)
 *   hwsearch "ArrayList" --docs
 *   hwsearch "login 로직" --code --root C:\proj
 *   hwsearch "CodeArts Snap" --web --site developer.huawei.com
 *   hwsearch --local                    (environment report)
 *   hwsearch --interactive              (REPL)
 *   hwsearch "..." --json               (machine-readable)
 */
const readline = require('node:readline');
const { color } = require('../lib/util');
const { searchDocs } = require('../lib/docs');
const codebase = require('../lib/codebase');
const { searchWeb } = require('../lib/web');
const { scanLocal } = require('../lib/local');
const cangjie = require('../lib/cangjie');

const VERSION = '0.1.0';

/* ---------------- arg parsing ---------------- */
function parseArgs(argv) {
  const opts = {
    positional: [],
    docs: false, code: false, web: false, local: false,
    cj: false, cjcheck: null,
    all: false, json: false, interactive: false, help: false, version: false,
    root: null, site: null, max: null, domain: null
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    switch (a) {
      case '--docs': case '-d': opts.docs = true; break;
      case '--code': case '-c': opts.code = true; break;
      case '--web': case '-w': opts.web = true; break;
      case '--local': case '-l': opts.local = true; break;
      case '--cj': opts.cj = true; break;
      case '--use-ext-globs': opts.useExtGlobs = true; break;
      case '--cjcheck': opts.cjcheck = argv[++i] || '.'; break;
      case '--all': case '-a': opts.all = true; break;
      case '--json': opts.json = true; break;
      case '-i': case '--interactive': opts.interactive = true; break;
      case '-h': case '--help': opts.help = true; break;
      case '-v': case '--version': opts.version = true; break;
      case '--root': opts.root = argv[++i]; break;
      case '--site': opts.site = argv[++i]; break;
      case '--max': opts.max = parseInt(argv[++i], 10) || null; break;
      case '--domain': opts.domain = argv[++i]; break;
      default:
        if (a.startsWith('--')) { console.error(`알 수 없는 옵션: ${a}`); process.exit(2); }
        opts.positional.push(a);
    }
  }
  if (!opts.docs && !opts.code && !opts.web && !opts.local) opts.all = true;
  return opts;
}

const HELP = `hwsearch ${VERSION} — 화웨이 생태계 검색 CLI

사용법:
  hwsearch <질의> [옵션]        기본: 모든 소스 검색
  hwsearch --local [필터]        로컬 화웨이 환경 스캔
  hwsearch -i                    대화형 모드

소스 선택:
  -d, --docs     ① 창제/화웨이 개발 지식 (cangjie-coding 지식베이스)
  -c, --code     ② 내 코드베이스 검색 (기본 루트: 현재 폴더)
  -w, --web      ③ 화웨이 웹 콘텐츠 (DuckDuckGo)
  -l, --local    ④ 로컬 설치 환경 스캔
      --cj       ⑤ 창제 네이티브 엔진(hwsearchcj 바이너리)으로 코드 검색
      --cjcheck <dir>  창제 프로젝트 게이트 (cj-harness BUILD+TEST)
  -a, --all      전부 (기본값)

옵션:
  --root <path>      코드 검색 루트 지정
  --site <domain>    웹 검색 도메인 제한 (예: developer.huawei.com)
  --max <n>          결과 수 최대치 (기본: docs 3, web 6, code 50)
  --domain <영역>    docs 제한: language|std|stdx|tools|examples
  --json             JSON 출력 (기계 판독용)
  -i                 대화형 REPL
  -h, -v             도움말 / 버전`;

/* ---------------- engine dispatch ---------------- */
async function runSources(query, opts) {
  const results = [];
  const parallel = [];

  if (opts.docs || opts.all) {
    parallel.push(searchDocs(query, { maxResults: opts.max ?? 3, domain: opts.domain })
      .then((r) => results.push(r)));
  }
  if (opts.code || opts.all) {
    parallel.push(Promise.resolve()
      .then(() => results.push(codebase.searchCode(query, { root: opts.root, maxHits: opts.max ?? 50, useExtGlobs: !!opts.useExtGlobs }))));
  }
  if (opts.web || opts.all) {
    parallel.push(searchWeb(query, { site: opts.site, max: opts.max ?? 6 })
      .then((r) => results.push(r)));
  }
  if (opts.local) {
    parallel.push(scanLocal(query).then((r) => results.push(r)));
  }
  if (opts.cj) {
    parallel.push(cangjie.cjSearch(query, { root: opts.root })
      .then((r) => results.push(r)));
  }
  await Promise.allSettled(parallel);
  return results;
}

/* ---------------- output ---------------- */
const SOURCE_HEADS = {
  docs: '① 화웨이 개발 지식 (cangjie-coding KB)',
  code: '② 내 코드베이스',
  web: '③ 웹 콘텐츠 (DuckDuckGo)',
  local: '④ 로컬 환경 스캔',
  cangjie: '⑤ 창제 네이티브 엔진 (hwsearchcj)'
};

function printResults(results, query, opts) {
  const order = ['docs', 'code', 'web', 'local', 'cangjie'];
  const sorted = results
    .filter((r) => r.source !== 'code' || opts.code || opts.all)
    .sort((a, b) => order.indexOf(a.source) - order.indexOf(b.source));

  console.log(color.title(`\n◆ hwsearch — "${query}"\n`));
  for (const r of sorted) {
    const head = SOURCE_HEADS[r.source] || r.source;
    const status = r.ok ? color.ok('✓') : color.warn('△');
    console.log(color.head(`${status} ${head}`));
    console.log(r.output.split('\n').map((l) => '  ' + l).join('\n'));
    console.log('');
  }
}

/* ---------------- interactive REPL ---------------- */
const REPL_HELP = `명령:
  <질의>            모든 소스에서 검색
  :docs <질의>      지식베이스만
  :code <질의>      코드베이스만
  :web <질의>       웹만
  :local [필터]     로컬 환경 스캔
  :cj <질의>        창제 네이티브 엔진(hwsearchcj)으로 검색
  :cjcheck <dir>    창제 프로젝트 게이트 (cjfmt + BUILD + TEST)
  :root <path>      코드 검색 루트 변경
  :site <domain>    웹 검색 도메인 제한
  :quit             종료 (Ctrl+C/D도 가능)`;

async function repl(initialOpts) {
  const opts = { ...initialOpts, all: true };
  console.log(color.title(`hwsearch ${VERSION} — 대화형 모드`));
  console.log(color.dim('도움말: :help\n'));
  const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout,
    prompt: color.accent('hwsearch> ')
  });
  let busy = false;
  let closing = false;
  const queue = [];
  const exitNow = () => { console.log('\n종료.'); process.exit(0); };
  /* Prompt only while the interface is open; after EOF just drain quietly. */
  const safePrompt = () => { if (!closing) { try { safePrompt(); } catch { /* closed */ } } };
  safePrompt();
  rl.on('line', (line) => {
    queue.push(line);
    if (!busy) processQueue();
  }).on('close', () => {
    closing = true;
    if (!busy) exitNow();
  });

  async function processQueue() {
    busy = true;
    while (queue.length > 0) {
      const line = queue.shift().trim();
      if (!line) { safePrompt(); continue; }
      if (line === ':quit' || line === ':q') { exitNow(); return; }
      if (line === ':help' || line === ':h') { console.log(REPL_HELP); safePrompt(); continue; }

      let local = { ...opts, docs: false, code: false, web: false, local: false, all: false };
      let query = line;
      const m = /^:(docs|code|web|local|cjcheck|cj|root|site)\s*(.*)$/.exec(line);
      if (m) {
        const [, cmd, rest] = m;
        if (cmd === 'root') { opts.root = rest || null; console.log('root = ' + (opts.root || '(현재 폴더)')); safePrompt(); continue; }
        if (cmd === 'site') { opts.site = rest || null; console.log('site = ' + (opts.site || '(제한 없음)')); safePrompt(); continue; }
        if (cmd === 'cjcheck') {
          const dir = rest || opts.root || '.';
          try {
            const r = await cangjie.cjCheck(dir);
            printResults([r], `(cjcheck: ${dir})`, local);
          } catch (e) {
            console.log(color.err('오류: ' + e.message));
          }
          safePrompt();
          continue;
        }
        query = rest;
        local[cmd] = true;
        if (cmd === 'local' && !rest) query = '';
      } else {
        local.all = true;
      }
      if (!query && !local.local) { console.log('질의를 입력하세요.'); safePrompt(); continue; }
      try {
        const results = await runSources(query, local);
        printResults(results, query || '(환경 스캔)', local);
      } catch (e) {
        console.log(color.err('오류: ' + e.message));
      }
      safePrompt();
    }
    busy = false;
    if (closing) exitNow();
  }
}

/* ---------------- main ---------------- */
async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.version) { console.log('hwsearch ' + VERSION); return; }
  if (opts.help) { console.log(HELP); return; }

  /* Cangjie project gate check: BUILD + TEST via cj-harness. */
  if (opts.cjcheck) {
    const r = await cangjie.cjCheck(opts.cjcheck);
    if (opts.json) {
      console.log(JSON.stringify({ query: '(cjcheck)', sources: [r] }, null, 2));
    } else {
      printResults([r], `(cjcheck: ${opts.cjcheck})`, opts);
    }
    process.exit(r.ok ? 0 : 1);
  }

  if (opts.interactive) return repl(opts);

  const query = opts.positional.join(' ').trim();

  if (opts.local && !query) {
    const r = await scanLocal('');
    if (opts.json) {
      console.log(JSON.stringify({ query: '', sources: [r] }, null, 2));
    } else {
      printResults([r], '(환경 스캔)', opts);
    }
    return;
  }

  if (!query) {
    console.error('질의가 비어 있습니다. hwsearch --help 참고.');
    process.exit(2);
  }

  const results = await runSources(query, opts);

  if (opts.json) {
    const payload = {
      query,
      sources: results.map((r) => ({
        source: r.source,
        ok: r.ok,
        query: r.query,
        output: r.output
      }))
    };
    console.log(JSON.stringify(payload, null, 2));
    return;
  }
  printResults(results, query, opts);
}

main().catch((e) => {
  console.error(color.err('hwsearch 오류: ' + (e.stack || e.message)));
  process.exit(1);
});
