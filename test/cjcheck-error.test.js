'use strict';
/**
 * Verify ③: when the BUILD gate fails, the cjcheck report must carry a
 * raw error snippet (first lines of the actual compiler output).
 * Fixture: a cjpm project whose src has a deliberate syntax error.
 */
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { execFileSync } = require('node:child_process');

const FORGE = path.resolve(__dirname, '..');
const { cjCheck } = require(path.join(FORGE, 'tools', 'hwsearch', 'lib', 'cangjie.js'));

async function main() {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'cjc-err-'));
  fs.writeFileSync(path.join(tmp, 'cjpm.toml'),
    '[package]\ncjc-version = "1.0.5"\nname = "broken_fixture"\nversion = "0.1.0"\noutput-type = "executable"\n');
  fs.mkdirSync(path.join(tmp, 'src'));
  // Deliberate syntax error: unclosed string literal.
  fs.writeFileSync(path.join(tmp, 'src', 'main.cj'), 'package broken_fixture\n\nmain() {\n    println("oops\n}\n');

  const r = await cjCheck(tmp);
  console.log(r.output.split('\n').slice(0, 8).join('\n'));
  assert.strictEqual(r.ok, false, 'fixture must fail the gate');
  assert.ok(r.output.includes('BUILD: FAIL'), 'BUILD FAIL verdict');
  assert.ok(r.output.includes('BUILD 오류 스니펫'), 'snippet section present');

  fs.rmSync(tmp, { recursive: true, force: true });
  console.log('\nCJCHECK ERROR SNIPPET: ALL PASS');
}

main().catch((e) => { console.error('FAILURE:', e); process.exit(1); });
