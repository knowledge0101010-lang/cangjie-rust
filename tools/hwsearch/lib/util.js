'use strict';
/* hwsearch — shared utilities (original implementation) */
const fs = require('node:fs');
const fsp = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');

const HOME = os.homedir();

/* ---------------- terminal colors ---------------- */
const isTTY = process.stdout.isTTY;
const c = (code) => (isTTY ? (s) => `\u001b[${code}m${s}\u001b[0m` : (s) => s);
const color = {
  title: c('1;36'),
  head: c('1'),
  accent: c('36'),
  dim: c('2'),
  ok: c('32'),
  warn: c('33'),
  err: c('31'),
  path: c('35')
};

/* ---------------- text helpers ---------------- */
function stripAnsi(s) {
  return String(s).replace(/\u001b\[[0-9;]*m/g, '');
}

function truncate(s, n = 200) {
  const str = String(s ?? '').replace(/\s+/g, ' ').trim();
  return str.length > n ? str.slice(0, n - 1) + '…' : str;
}

function excerpt(s, maxLines = 30) {
  const lines = String(s ?? '').split('\n');
  if (lines.length <= maxLines) return String(s ?? '');
  return lines.slice(0, maxLines).join('\n') + `\n… (+${lines.length - maxLines} lines)`;
}

/* ---------------- process runner ---------------- */
function run(cmd, args, opts = {}) {
  const { execFile } = require('node:child_process');
  return new Promise((resolve) => {
    const child = execFile(cmd, args, {
      timeout: opts.timeout ?? 30000,
      maxBuffer: 4 * 1024 * 1024,
      windowsHide: true,
      cwd: opts.cwd,
      env: { ...process.env, PYTHONIOENCODING: 'utf-8' },
      encoding: 'utf8'
    }, (err, stdout, stderr) => {
      resolve({ ok: !err, stdout: stdout || '', stderr: stderr || '', err: err ? err.message : null });
    });
  });
}

/* ---------------- candidate discovery ---------------- */

/** Locate the cangjie-coding knowledge skill root (never bypass its script). */
function findCangjieSkill() {
  const candidates = [
    path.join(HOME, '.agents', 'skills', 'cangjie-coding'),
    path.join(HOME, '.vibe', 'skills', 'cangjie-coding')
  ];
  for (const dir of candidates) {
    const script = path.join(dir, 'scripts', 'search_docs.py');
    if (fs.existsSync(script)) return { root: dir, script };
  }
  return null;
}

/** Common Huawei-ish directories under the home dir. */
const HOME_MARKERS = [
  'cangjie', 'cangjie-ohos', 'cangjie-repos', 'cangjie-sites', 'cangjie-stdx',
  'cangjie-vibe', 'cangjie-sdk-windows-x64-1.2.0', 'cangjie-backup-20261209',
  'ohos-sdk-60', 'ohos-sysroot', 'deveco-tmp', 'huawei', 'codearts', 'harmonyos',
  'hwsdk', 'ohos', 'devecostudio'
];

/** Program-files level markers for installed Huawei software. */
const PF_MARKERS = /huawei|codearts|deveco|cangjie|harmony|ohos|hwsdk/i;

async function scanHomeMarkers() {
  const found = [];
  let entries;
  try { entries = await fsp.readdir(HOME, { withFileTypes: true }); } catch { return found; }
  for (const e of entries) {
    const hit = HOME_MARKERS.find((m) => e.name.toLowerCase() === m) ||
      (HOME_MARKERS.find((m) => e.name.toLowerCase().startsWith(m + '-')) ? e.name : null);
    if (hit && e.isDirectory()) {
      found.push(path.join(HOME, e.name));
    }
  }
  return found;
}

async function scanProgramDirs() {
  const roots = [
    'C:\\Program Files',
    'C:\\Program Files (x86)',
    path.join(process.env.LOCALAPPDATA || '', 'Programs')
  ];
  const found = [];
  for (const root of roots) {
    if (!root || root.length < 12) continue;
    let entries;
    try { entries = await fsp.readdir(root, { withFileTypes: true }); } catch { continue; }
    for (const e of entries) {
      if (e.isDirectory() && PF_MARKERS.test(e.name)) {
        found.push(path.join(root, e.name));
      }
    }
  }
  return found;
}

/* ---------------- codebase search (original algorithm) ---------------- */

const IGNORED_DIRS = new Set([
  'node_modules', '.git', '.svn', '.hg', 'dist', 'build', 'out', '.next',
  '.nuxt', 'target', '__pycache__', '.venv', 'venv', '.idea', '.vscode',
  '.gradle', 'bin', 'obj', '.codeforge', '.cjpm'
]);
const IGNORED_FILES = new Set([
  '.DS_Store', 'Thumbs.db', 'desktop.ini', 'package-lock.json',
  'pnpm-lock.yaml', 'yarn.lock'
]);

function escapeRegExp(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function makeRegex(pattern) {
  const m = /^\/(.+)\/([gimsu]*)$/.exec(pattern);
  if (m) return new RegExp(m[1], m[2].replace('g', ''));
  return new RegExp(escapeRegExp(pattern), 'i');
}

function collectFiles(dir, out, depth, maxFiles) {
  if (depth > 14 || out.length >= maxFiles) return;
  let entries;
  try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { return; }
  for (const e of entries) {
    if (out.length >= maxFiles) return;
    const full = path.join(dir, e.name);
    if (e.isDirectory()) {
      if (!IGNORED_DIRS.has(e.name) && !e.name.startsWith('.')) {
        collectFiles(full, out, depth + 1, maxFiles);
      }
    } else if (e.isFile() && !IGNORED_FILES.has(e.name)) {
      out.push(full);
    }
  }
}

/**
 * Search a codebase root for a pattern (text or /regex/).
 * opts.exts (array of extensions, no dots) filters files when non-empty.
 * Returns [{path, line, text}]
 */
function searchCodebase(root, pattern, { maxHits = 50, maxFiles = 2000, exts = null } = {}) {
  const regex = makeRegex(pattern);
  const files = [];
  collectFiles(path.resolve(root), files, 0, maxFiles);
  const hits = [];
  const extList = Array.isArray(exts) && exts.length > 0
    ? exts.map((e) => (e.startsWith('.') ? e.slice(1) : e).toLowerCase())
    : null;
  for (const file of files) {
    if (extList) {
      const lower = file.toLowerCase();
      if (!extList.some((e) => lower.endsWith('.' + e))) continue;
    }
    if (hits.length >= maxHits) break;
    let text;
    try { text = fs.readFileSync(file, 'utf8'); } catch { continue; }
    if (text.includes('\u0000')) continue; // binary
    const lines = text.split('\n');
    for (let i = 0; i < lines.length; i++) {
      if (regex.test(lines[i])) {
        hits.push({
          path: path.relative(path.resolve(root), file).replace(/\\/g, '/'),
          line: i + 1,
          text: lines[i].trim().slice(0, 240)
        });
        if (hits.length >= maxHits) break;
      }
    }
  }
  return hits;
}

/** List files (for tree-ish overview) under a root. */
function listFiles(root, { maxEntries = 300 } = {}) {
  const out = [];
  const walk = (dir, depth) => {
    if (out.length >= maxEntries) return;
    let entries;
    try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { return; }
    entries.sort((a, b) => (a.isDirectory() === b.isDirectory())
      ? a.name.localeCompare(b.name)
      : (a.isDirectory() ? -1 : 1));
    for (const e of entries) {
      if (out.length >= maxEntries) return;
      if (e.isDirectory()) {
        if (IGNORED_DIRS.has(e.name) || e.name.startsWith('.')) continue;
        out.push({ type: 'dir', depth, name: e.name });
        walk(path.join(dir, e.name), depth + 1);
      } else if (!IGNORED_FILES.has(e.name)) {
        out.push({ type: 'file', depth, name: e.name, path: path.relative(path.resolve(root), path.join(dir, e.name)).replace(/\\/g, '/') });
      }
    }
  };
  walk(path.resolve(root), 0);
  return out;
}

module.exports = {
  HOME, color, truncate, excerpt, stripAnsi, run,
  findCangjieSkill, scanHomeMarkers, scanProgramDirs,
  searchCodebase, listFiles, IGNORED_DIRS
};
