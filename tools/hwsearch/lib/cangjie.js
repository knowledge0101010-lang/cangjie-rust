'use strict';
/**
 * Cangjie extension for hwsearch (original implementation).
 *
 * - cjCheck: runs the cj-harness BUILD and TEST gates for a Cangjie project
 *   (the mandated gate interface — never raw cjpm calls).
 * - cjSearch: delegates codebase search to the hwsearchcj native binary
 *   (Cangjie core) when it is built; reports availability otherwise.
 */
const fs = require('node:fs');
const path = require('node:path');
const { run, color } = require('./util');

const HARNESS = 'C:\\Users\\knowl\\projects\\cj-harness\\target\\release\\bin\\main.exe';

/** Resolve the hwsearchcj binary: unified tree, then PATH install. */
function findCjBinary() {
  const here = path.resolve(__dirname, '..');
  const os = require('node:os');
  const candidates = [
    path.join(here, '..', '..', 'cangjie', 'target', 'release', 'bin', 'main.exe'),
    path.join(here, '..', 'cangjie', 'target', 'release', 'bin', 'main.exe'),
    path.join(os.homedir(), 'bin', 'hwsearchcj.exe')
  ];
  for (const p of candidates) {
    if (fs.existsSync(p)) return p;
  }
  return null;
}

/** Run a harness gate command; returns { ok, output }. */
async function gate(command, projectDir) {
  const dir = projectDir.replace(/\//g, '/');
  const res = await run(HARNESS, ['agent', `${command} ${dir}`], { timeout: 300000 });
  const text = (res.stdout || res.stderr || '').trim();
  return { ok: /^OK/.test(text), output: text || '(no output)' };
}

/* List a project's src/*.cj files (bounded). */
function cjSourceFiles(projectDir) {
  const srcDir = path.join(projectDir, 'src');
  let entries;
  try {
    entries = fs.readdirSync(srcDir);
  } catch {
    return [];
  }
  return entries
    .filter((f) => f.endsWith('.cj'))
    .map((f) => path.join(srcDir, f));
}

/**
 * Build + format + test gate report for a Cangjie project.
 * Order: cjfmt (format src/*.cj) -> BUILD -> TEST.
 * If the root itself is not a cjpm project, subdirectories (depth 1,
 * up to 10) that contain cjpm.toml are each gated in turn.
 * @returns {source:'cangjie', query, ok, output}
 */
async function cjCheck(projectDir, opts = {}) {
  if (!fs.existsSync(HARNESS)) {
    return {
      source: 'cangjie', query: '(cjcheck)', ok: false,
      output: 'cj-harness 하네스를 찾을 수 없습니다: ' + HARNESS
    };
  }

  const hasToml = fs.existsSync(path.join(projectDir, 'cjpm.toml'));
  if (hasToml) {
    return cjCheckOne(projectDir, opts);
  }

  /* Multi-project mode: gate every immediate cjpm sub-project. */
  let subProjects = [];
  try {
    subProjects = fs.readdirSync(projectDir, { withFileTypes: true })
      .filter((e) => e.isDirectory())
      .map((e) => path.join(projectDir, e.name))
      .filter((d) => fs.existsSync(path.join(d, 'cjpm.toml')))
      .slice(0, 10);
  } catch { /* unreadable root */ }

  if (subProjects.length === 0) {
    return {
      source: 'cangjie', query: '(cjcheck)', ok: false,
      output: `${projectDir}에 cjpm.toml이 없고 cjpm 하위 프로젝트도 없습니다.`
    };
  }

  const results = [];
  let allOk = true;
  for (const sub of subProjects) {
    const r = await cjCheckOne(sub, opts);
    allOk = allOk && r.ok;
    results.push(`===== ${path.basename(sub)} =====\n${r.output}`);
  }
  return {
    source: 'cangjie', query: '(cjcheck multi)', ok: allOk,
    output: `하위 창제 프로젝트 ${subProjects.length}개 게이트:\n\n` + results.join('\n\n')
  };
}

/**
 * When a gate fails, run the raw cjpm command once and extract the first
 * ERROR_LINES non-empty lines so the report carries the actual compiler
 * diagnostics, not just the FAIL verdict.
 */
const ERROR_LINES = 10;

async function errorSnippet(projectDir, target) {
  const res = await run('cjpm', [target], { cwd: projectDir, timeout: 300000 });
  const lines = (res.stdout + '\n' + res.stderr)
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l.length > 0);
  return lines.slice(0, ERROR_LINES).join('\n') || '(추가 오류 출력 없음)';
}

/** Gate exactly one cjpm project (assumes cjpm.toml exists). */
async function cjCheckOne(projectDir, opts = {}) {
  const lines = [];

  /* Format gate: cjfmt -f on each src/*.cj (per-file, per toolchain docs). */
  const srcFiles = cjSourceFiles(projectDir);
  let fmtOk = true;
  for (const file of srcFiles) {
    const res = await run('cjfmt', ['-f', file], { timeout: 60000 });
    if (!res.ok) {
      fmtOk = false;
      lines.push(`FMT FAIL: ${path.basename(file)}: ${(res.stderr || res.err || '').slice(0, 200)}`);
    }
  }
  if (srcFiles.length === 0) {
    lines.push('FMT: (src/*.cj 없음 — 건너뜀)');
  } else {
    lines.push(`FMT: ${fmtOk ? 'PASS' : 'FAIL'} (${srcFiles.length}개 파일)`);
  }

  const build = await gate('BUILD', projectDir);
  lines.push(`BUILD: ${build.ok ? 'PASS' : 'FAIL'}`);
  lines.push(build.output);
  if (!build.ok) {
    lines.push('');
    lines.push('BUILD 오류 스니펫 (원시 출력 첫 줄들):');
    lines.push(await errorSnippet(projectDir, 'build'));
  }
  let test = null;
  if (build.ok && !opts.buildOnly) {
    test = await gate('TEST', projectDir);
    lines.push('');
    lines.push(`TEST: ${test.ok ? 'PASS' : 'FAIL'}`);
    lines.push(test.output);
    if (!test.ok) {
      lines.push('');
      lines.push('TEST 오류 스니펫 (원시 출력 첫 줄들):');
      lines.push(await errorSnippet(projectDir, 'test'));
    }
  }
  const ok = fmtOk && build.ok && (test ? test.ok : true);
  return { source: 'cangjie', query: '(cjcheck)', ok, output: lines.join('\n') };
}

/**
 * Native Cangjie-powered codebase search.
 * @returns {source:'cangjie', query, ok, output}
 */
async function cjSearch(pattern, opts = {}) {
  const bin = findCjBinary();
  if (!bin) {
    return {
      source: 'cangjie', query: pattern, ok: false,
      output: 'hwsearchcj 네이티브 바이너리가 없습니다. cangjie/ 폴더에서 cjpm build 후 다시 시도하세요.'
    };
  }
  const root = opts.root ? path.resolve(opts.root) : process.cwd();
  const res = await run(bin, ['search', pattern, root], { timeout: 120000 });
  return {
    source: 'cangjie',
    query: pattern,
    ok: /^NO MATCHES/.test(res.stdout.trim()) ? false : res.stdout.trim().length > 0,
    output: (res.stdout || res.stderr || '(no output)').trim()
  };
}

module.exports = { cjCheck, cjSearch, findCjBinary };
