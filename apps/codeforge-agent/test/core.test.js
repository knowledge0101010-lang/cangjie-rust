'use strict';
/* Unit tests for the core modules (no Electron needed). Run: node test/core.test.js */
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');

const { Workspace } = require('../src/workspace');
const { executeTool, isReadOnly } = require('../src/tools');

async function main() {
  // --- sandbox workspace ---
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'cfa-test-'));
  fs.writeFileSync(path.join(root, 'hello.txt'), 'line1\nline2\nline3\n');
  fs.mkdirSync(path.join(root, 'sub'), { recursive: true });
  fs.writeFileSync(path.join(root, 'sub', 'util.js'), 'function add(a, b) { return a + b; }\nmodule.exports = { add };\n');
  fs.mkdirSync(path.join(root, 'node_modules'), { recursive: true });
  fs.writeFileSync(path.join(root, 'node_modules', 'junk.js'), 'junk');
  fs.writeFileSync(path.join(root, 'package-lock.json'), '{}');

  const ws = new Workspace(root);

  // tree ignores node_modules and lock files
  const tree = await ws.tree();
  const paths = tree.map((t) => t.path);
  assert.ok(paths.includes('hello.txt'), 'tree includes hello.txt');
  assert.ok(paths.includes('sub/util.js'), 'tree includes sub/util.js');
  assert.ok(!paths.some((p) => p.startsWith('node_modules')), 'tree skips node_modules');
  assert.ok(!paths.includes('package-lock.json'), 'tree skips lockfile');
  console.log('PASS tree filtering');

  // path confinement
  assert.throws(() => ws.resolve('../outside.txt'), /벗어납니다/);
  assert.throws(() => ws.resolve('..\\..\\Windows\\System32'), /벗어납니다/);
  assert.strictEqual(ws.resolve('hello.txt'), path.join(root, 'hello.txt'));
  console.log('PASS path confinement');

  // read
  const read = await ws.readText('hello.txt');
  assert.ok(read.content.startsWith('line1'), 'read content');
  assert.strictEqual(read.truncated, false);

  // write (new file)
  const created = await ws.writeText('newdir/made.txt', 'hi');
  assert.strictEqual(created.created, true);
  const reread = await ws.readText('newdir/made.txt');
  assert.strictEqual(reread.content, 'hi');
  console.log('PASS write/read new file');

  // write (overwrite)
  const over = await ws.writeText('hello.txt', 'replaced');
  assert.strictEqual(over.created, false);
  console.log('PASS overwrite');

  // edit: unique match
  await ws.writeText('multi.txt', 'aaa\nbbb\naaa\n');
  const r1 = await ws.edit('multi.txt', 'bbb', 'ccc');
  assert.strictEqual(r1.replaced, 1);
  // edit: ambiguous
  let threw = false;
  try { await ws.edit('multi.txt', 'aaa', 'zzz'); } catch { threw = true; }
  assert.ok(threw, 'ambiguous edit must throw');
  // edit: replace_all
  const r3 = await ws.edit('multi.txt', 'aaa', 'zzz', true);
  assert.strictEqual(r3.replaced, 2);
  console.log('PASS edit (unique/ambiguous/replaceAll)');

  // list_dir
  const listing = await ws.listDir('.');
  assert.ok(listing.includes('hello.txt'), 'list includes hello.txt');
  console.log('PASS list_dir');

  // search_code
  const hits = await ws.search('add');
  assert.ok(hits.some((h) => h.path === 'sub/util.js'), 'search finds util.js');
  const regexHits = await ws.search('/module\\.exports/');
  assert.ok(regexHits.length > 0, 'regex search');
  console.log('PASS search_code');

  // executeTool dispatch
  const out = await executeTool(ws, 'read_file', { path: 'hello.txt' });
  assert.strictEqual(out, 'replaced');
  const listOut = await executeTool(ws, 'list_dir', {});
  assert.ok(listOut.length > 0);
  const searchOut = await executeTool(ws, 'search_code', { pattern: 'add' });
  assert.ok(searchOut.includes('util.js'));
  assert.ok(isReadOnly('read_file') && isReadOnly('search_code') && isReadOnly('list_dir'));
  assert.ok(!isReadOnly('write_file') && !isReadOnly('run_command'));
  console.log('PASS executeTool dispatch + readonly classification');

  // run_command (echo)
  if (process.platform === 'win32') {
    const res = await executeTool(ws, 'run_command', { command: 'echo hello-shell' });
    assert.ok(res.includes('hello-shell'), 'run_command echo: ' + res.slice(0, 80));
    console.log('PASS run_command');
  }

  // cangjie_gate on a non-Cangjie workspace: graceful guidance, no crash
  const gate = await executeTool(ws, 'cangjie_gate', {});
  assert.ok(gate.includes('cjpm.toml'), 'cangjie_gate guidance: ' + gate.slice(0, 80));
  assert.ok(!gate.includes('BUILD:'), 'cangjie_gate must not run gates on non-cangjie dir');
  console.log('PASS cangjie_gate (non-cangjie workspace guidance)');

  fs.rmSync(root, { recursive: true, force: true });
  console.log('\nALL TESTS PASSED');
}

main().catch((err) => {
  console.error('TEST FAILURE:', err);
  process.exit(1);
});
