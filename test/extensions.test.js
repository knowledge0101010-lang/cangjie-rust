'use strict';
/* Verify two-extension loading, per-project detection, and precedence. */
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');

const FORGE = path.resolve(__dirname, '..');
const e = require(path.join(FORGE, 'tools', 'hwsearch', 'lib', 'extensions.js'));

const exts = e.loadExtensions();
const names = exts.map((x) => x.name).sort();
console.log('loaded:', JSON.stringify(names));
assert.deepStrictEqual(names, ['cangjie-support', 'codeforge-agent-support'], 'both extensions load');

/* Cangjie project -> cangjie-support (with gateCommand surfaced) */
const cj = e.detectProject(path.join(FORGE, 'cangjie'), exts);
console.log('cangjie ->', JSON.stringify(cj));
assert.strictEqual(cj.extension, 'cangjie-support');
assert.strictEqual(cj.marker, 'cjpm.toml');
assert.ok(cj.gateCommand && cj.gateCommand.includes('--cjcheck'), 'gateCommand surfaces');

/* Annotation line must include the gate hint (auto-linking). */
const cb = require(path.join(FORGE, 'tools', 'hwsearch', 'lib', 'codebase.js'));
const codeResult = cb.searchCode('searchCode', { root: path.join(FORGE, 'cangjie'), maxHits: 3 });
console.log('annotation ->', codeResult.output.split('\n')[0]);
assert.ok(codeResult.output.includes('게이트: hwsearch --cjcheck'), 'gate hint auto-linked');

/* Electron app -> codeforge-agent-support */
const app = e.detectProject(path.join(FORGE, 'apps', 'codeforge-agent'), exts);
console.log('codeforge-agent ->', JSON.stringify(app));
assert.strictEqual(app.extension, 'codeforge-agent-support');
assert.strictEqual(app.marker, 'renderer/index.html');

/* Neutral dir -> null */
const none = e.detectProject('C:/Windows', exts);
assert.strictEqual(none, null);

/* Precedence: dir with BOTH markers resolves deterministically
   (extensions iterate in load order; cangjie-support comes first). */
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'ext-prec-'));
fs.writeFileSync(path.join(tmp, 'cjpm.toml'), '[package]\n');
fs.writeFileSync(path.join(tmp, 'preload.js'), '');
const both = e.detectProject(tmp, exts);
console.log('both-markers ->', JSON.stringify(both));
assert.strictEqual(both.extension, 'cangjie-support');

fs.rmSync(tmp, { recursive: true, force: true });
console.log('EXT SYSTEM: ALL PASS (2 extensions)');
