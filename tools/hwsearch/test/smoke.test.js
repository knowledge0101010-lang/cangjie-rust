'use strict';
/**
 * hwsearch smoke test: docs (KB), codebase, local scan.
 * Web is tested separately (network dependent) — not part of CI smoke.
 * Run: node test/smoke.test.js
 */
const assert = require('node:assert');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const { execFileSync } = require('node:child_process');

const ROOT = path.resolve(__dirname, '..');
const CLI = path.join(ROOT, 'bin', 'hwsearch.js');

function runCli(args) {
  return execFileSync('node', [CLI, ...args, '--json'], {
    encoding: 'utf8',
    timeout: 90000,
    windowsHide: true
  });
}

function runCliRaw(args) {
  return execFileSync('node', [CLI, ...args], {
    encoding: 'utf8',
    timeout: 90000,
    windowsHide: true
  });
}

async function main() {
  /* --- help & version --- */
  const help = runCliRaw(['--help']);
  assert.ok(help.includes('hwsearch'), 'help header');
  assert.ok(help.includes('--docs') && help.includes('--local'), 'help lists sources');
  const ver = runCliRaw(['--version']);
  assert.ok(ver.includes('hwsearch 0.1.0'), 'version string');
  console.log('PASS help/version');

  /* --- ① docs: KB reachable (skipped gracefully if skill missing) --- */
  const docs = JSON.parse(runCli(['HashMap', '--docs']));
  const d = docs.sources[0];
  assert.strictEqual(d.source, 'docs');
  assert.strictEqual(typeof d.ok, 'boolean');
  if (d.ok) assert.ok(d.output.includes('HashMap'), 'docs output has matches');
  console.log('PASS docs source (ok=' + d.ok + ')');

  /* --- ② codebase: fixture search --- */
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'hws-test-'));
  fs.writeFileSync(path.join(tmp, 'app.cj'), 'let x = 42\n// TODO: fix me\n');
  fs.mkdirSync(path.join(tmp, 'sub'));
  fs.writeFileSync(path.join(tmp, 'sub', 'util.cj'), 'func greet(name: String) { return name }\n');
  const code = JSON.parse(runCli(['TODO', '--code', '--root', tmp]));
  const c = code.sources[0];
  assert.strictEqual(c.source, 'code');
  assert.ok(c.ok, 'code hit found');
  assert.ok(c.output.includes('app.cj:2'), 'hit has file:line');
  assert.ok(!c.output.includes('node_modules'), 'ignores deps');
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log('PASS codebase source');

  /* --- ④ local: environment scan --- */
  const local = JSON.parse(runCli(['--local']));
  const l = local.sources[0];
  assert.strictEqual(l.source, 'local');
  assert.ok(Array.isArray(l.sections), 'sections array');
  const toolHeads = l.sections.map((s) => s.head).join('|');
  assert.ok(toolHeads.includes('PATH') || toolHeads.includes('소프트웨어'), 'scan sections present');
  console.log('PASS local scan (' + l.sections.length + ' sections)');

  console.log('\nSMOKE: ALL PASS');
}

main().catch((err) => {
  console.error('SMOKE FAILURE:', err);
  process.exit(1);
});
