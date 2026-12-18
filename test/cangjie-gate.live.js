'use strict';
/* Live check: cangjie_gate tool over the real hwsearchcj project. */
const path = require('node:path');
const { Workspace } = require('../apps/codeforge-agent/src/workspace');
const { executeTool } = require('../apps/codeforge-agent/src/tools');

async function main() {
  const ws = new Workspace(path.resolve(__dirname, '..', 'cangjie'));
  const report = await executeTool(ws, 'cangjie_gate', { path: '.' });
  console.log(report.split('\n').slice(0, 8).join('\n'));
  const pass = report.includes('FMT: PASS') && report.includes('BUILD: PASS') && report.includes('TEST: PASS');
  console.log(pass ? '\nCANGJIE_GATE LIVE: ALL PASS' : '\nCANGJIE_GATE LIVE: FAIL');
  process.exit(pass ? 0 : 1);
}

main().catch((e) => { console.error(e); process.exit(1); });
