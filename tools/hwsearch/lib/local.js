'use strict';
/**
 * ④ local — scan this machine for the Huawei developer ecosystem:
 * installed software, toolchains on PATH, env vars, and home-dir
 * project/SDK folders. Read-only, bounded scan.
 */
const fs = require('node:fs');
const fsp = require('node:fs/promises');
const path = require('node:path');
const { execFile } = require('node:child_process');
const {
  HOME, scanHomeMarkers, scanProgramDirs, findCangjieSkill, truncate
} = require('./util');

const PATH_TOOLS = ['cjc', 'cjpm', 'hdc', 'ohpm', 'hvigorw', 'deveco', 'codearts-agent'];
const ENV_MARKERS = /CANGJIE|HARMONY|DEVECO|HUAWEI|OHOS|HWSDK|CODEARTS/i;

function which(tool) {
  return new Promise((resolve) => {
    execFile('where.exe', [tool], { timeout: 5000, windowsHide: true }, (err, stdout) => {
      resolve(err ? null : stdout.trim().split('\n')[0].trim());
    });
  });
}

function versionOf(cmd, args) {
  return new Promise((resolve) => {
    execFile(cmd, args, { timeout: 8000, windowsHide: true }, (err, stdout) => {
      resolve(err ? null : (stdout || '').trim().split('\n')[0].slice(0, 120));
    });
  });
}

async function dirBrief(dir) {
  try {
    const entries = await fsp.readdir(dir, { withFileTypes: true });
    const names = entries.slice(0, 12).map((e) => e.name).sort();
    return {
      exists: true,
      count: entries.length,
      sample: names.join(', ') + (entries.length > 12 ? ', …' : '')
    };
  } catch {
    return { exists: false, count: 0, sample: '' };
  }
}

/**
 * @param {string} filter optional text filter for folder names
 * @returns report object { sections: [{head, lines:[...] }], ok }
 */
async function scanLocal(filter = '') {
  const f = filter.toLowerCase();
  const sections = [];
  const add = (head, lines) => {
    if (lines.length > 0) {
      const keep = f
        ? lines.filter((l) => l.toLowerCase().includes(f) || head.toLowerCase().includes(f))
        : lines;
      if (keep.length || !f) sections.push({ head, lines: keep });
    }
  };

  /* --- installed software --- */
  const pf = await scanProgramDirs();
  const swLines = [];
  for (const dir of pf) {
    const brief = await dirBrief(dir);
    swLines.push(`${dir}  (${brief.count}개 항목: ${truncate(brief.sample, 80)})`);
  }
  add('설치된 화웨이 소프트웨어', swLines);

  /* --- PATH toolchains --- */
  const toolLines = [];
  for (const tool of PATH_TOOLS) {
    const p = await which(tool);
    if (p) {
      let ver = '';
      if (tool === 'cjc' || tool === 'cjpm') {
        ver = (await versionOf(tool, ['-v'])) || '';
      }
      toolLines.push(`${tool}: ${p}${ver ? '  [' + ver + ']' : ''}`);
    }
  }
  add('PATH 도구 체인', toolLines);

  /* --- env vars --- */
  const envLines = Object.entries(process.env)
    .filter(([k]) => ENV_MARKERS.test(k))
    .map(([k, v]) => `${k}=${truncate(v, 140)}`);
  add('관련 환경변수', envLines);

  /* --- home dirs --- */
  const homeDirs = await scanHomeMarkers();
  const dirLines = [];
  for (const dir of homeDirs) {
    const brief = await dirBrief(dir);
    dirLines.push(`~/${path.basename(dir)}/  (${brief.count}개 항목: ${truncate(brief.sample, 70)})`);
  }
  add('홈 디렉터리 내 화웨이 관련 폴더', dirLines);

  /* --- knowledge base --- */
  const skill = findCangjieSkill();
  add('로컬 지식베이스', skill
    ? [`cangjie-coding: ${skill.root} (search_docs.py 인터페이스 사용)`]
    : []);

  const lines = sections.flatMap((s) => [`# ${s.head}`, ...s.lines.map((l) => '  ' + l)]);
  return {
    source: 'local',
    query: filter || '(전체 스캔)',
    ok: sections.some((s) => s.lines.length > 0),
    output: lines.join('\n') || '발견된 화웨이 관련 항목이 없습니다.',
    sections
  };
}

module.exports = { scanLocal };
