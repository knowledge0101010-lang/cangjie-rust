'use strict';
/**
 * Workspace: one opened root folder. All agent file operations are
 * confined to this root — path traversal outside it is rejected.
 */
const fs = require('node:fs');
const fsp = require('node:fs/promises');
const path = require('node:path');

const IGNORED_DIRS = new Set([
  'node_modules', '.git', '.svn', '.hg', 'dist', 'build', 'out',
  '.next', '.nuxt', 'target', '__pycache__', '.venv', 'venv',
  '.idea', '.vscode', '.codeforge', '.gradle', 'bin', 'obj'
]);
const IGNORED_FILES = new Set([
  '.DS_Store', 'Thumbs.db', 'desktop.ini', 'package-lock.json',
  'pnpm-lock.yaml', 'yarn.lock'
]);
const MAX_TREE_ENTRIES = 4000;
const MAX_READ_BYTES = 262144; // 256 KB per file read

class Workspace {
  constructor(root) {
    this.root = path.resolve(root);
  }

  /* ---------------- path safety ---------------- */

  /** Resolve a workspace-relative path, refusing escapes. */
  resolve(relPath) {
    const abs = path.resolve(this.root, relPath || '.');
    const norm = path.normalize(abs);
    if (norm !== this.root && !norm.startsWith(this.root + path.sep)) {
      throw new Error(`경로가 작업 폴더를 벗어납니다: ${relPath}`);
    }
    return norm;
  }

  /* ---------------- tree ---------------- */

  async tree() {
    const out = [];
    const walk = async (dir, depth) => {
      if (out.length >= MAX_TREE_ENTRIES) return;
      let entries;
      try {
        entries = await fsp.readdir(dir, { withFileTypes: true });
      } catch {
        return;
      }
      entries.sort((a, b) => {
        if (a.isDirectory() !== b.isDirectory()) return a.isDirectory() ? -1 : 1;
        return a.name.localeCompare(b.name);
      });
      for (const entry of entries) {
        if (out.length >= MAX_TREE_ENTRIES) return;
        if (entry.isDirectory()) {
          if (IGNORED_DIRS.has(entry.name)) continue;
          const rel = this.rel(path.join(dir, entry.name));
          out.push({ type: 'dir', name: entry.name, path: rel, depth });
          await walk(path.join(dir, entry.name), depth + 1);
        } else if (entry.isFile()) {
          if (IGNORED_FILES.has(entry.name)) continue;
          const rel = this.rel(path.join(dir, entry.name));
          out.push({ type: 'file', name: entry.name, path: rel, depth });
        }
      }
    };
    await walk(this.root, 0);
    return out;
  }

  rel(abs) {
    const r = path.relative(this.root, abs).replace(/\\/g, '/');
    return r || '.';
  }

  /* ---------------- file ops (agent + user) ---------------- */

  async readText(relPath) {
    const abs = this.resolve(relPath);
    const stat = await fsp.stat(abs);
    if (stat.size > MAX_READ_BYTES) {
      const buf = await fsp.readFile(abs);
      return {
        content: buf.subarray(0, MAX_READ_BYTES).toString('utf8'),
        truncated: true,
        size: stat.size
      };
    }
    return { content: await fsp.readFile(abs, 'utf8'), truncated: false, size: stat.size };
  }

  async writeText(relPath, content) {
    const abs = this.resolve(relPath);
    await fsp.mkdir(path.dirname(abs), { recursive: true });
    let before = null;
    try {
      before = await fsp.readFile(abs, 'utf8');
    } catch { /* new file */ }
    await fsp.writeFile(abs, content, 'utf8');
    return { created: before === null };
  }

  async edit(relPath, oldString, newString, replaceAll = false) {
    const abs = this.resolve(relPath);
    const current = await fsp.readFile(abs, 'utf8');
    const count = countOccurrences(current, oldString);
    if (count === 0) throw new Error('old_string이 파일에서 발견되지 않았습니다.');
    if (count > 1 && !replaceAll) {
      throw new Error(`old_string이 ${count}곳에서 발견되었습니다. 더 구체적으로 지정하거나 replace_all을 사용하세요.`);
    }
    const updated = replaceAll
      ? current.split(oldString).join(newString)
      : current.replace(oldString, newString);
    await fsp.writeFile(abs, updated, 'utf8');
    return { replaced: replaceAll ? count : 1 };
  }

  async listDir(relPath) {
    const abs = this.resolve(relPath);
    const entries = await fsp.readdir(abs, { withFileTypes: true });
    const lines = entries
      .sort((a, b) => a.name.localeCompare(b.name))
      .map((e) => `${e.isDirectory() ? 'd' : '-'} ${e.name}${e.isDirectory() ? '/' : ''}`);
    return lines.join('\n') || '(빈 폴더)';
  }

  async search(pattern, glob = null) {
    const regex = makeRegex(pattern);
    const hits = [];
    const files = [];
    this.collectFiles(this.root, files, 0);
    const filter = glob ? makeGlobFilter(glob) : () => true;
    for (const file of files) {
      if (!filter(file)) continue;
      try {
        const text = await fsp.readFile(file, 'utf8');
        if (text.includes('\u0000')) continue; // binary
        const lines = text.split('\n');
        for (let i = 0; i < lines.length && hits.length < 200; i++) {
          if (regex.test(lines[i])) {
            hits.push({
              path: this.rel(file),
              line: i + 1,
              text: lines[i].trim().slice(0, 240)
            });
          }
        }
      } catch { /* unreadable */ }
      if (hits.length >= 200) break;
    }
    return hits;
  }

  collectFiles(dir, out, depth) {
    if (depth > 12 || out.length > 3000) return;
    let entries;
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true });
    } catch {
      return;
    }
    for (const e of entries) {
      const full = path.join(dir, e.name);
      if (e.isDirectory()) {
        if (!IGNORED_DIRS.has(e.name)) this.collectFiles(full, out, depth + 1);
      } else if (e.isFile() && !IGNORED_FILES.has(e.name)) {
        out.push(full);
      }
    }
  }
}

function countOccurrences(haystack, needle) {
  if (!needle) return 0;
  let count = 0;
  let idx = 0;
  while ((idx = haystack.indexOf(needle, idx)) !== -1) {
    count++;
    idx += needle.length;
  }
  return count;
}

function makeRegex(pattern) {
  // Accepts /pattern/flags or a plain substring
  const m = /^\/(.+)\/([gimsu]*)$/.exec(pattern);
  if (m) return new RegExp(m[1], m[2].replace('g', ''));
  return new RegExp(escapeRegExp(pattern));
}

function escapeRegExp(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function makeGlobFilter(glob) {
  // Supports simple forms: "*.ts", "src/**/*.js", "src/*"
  const re = glob
    .replace(/[.+^${}()|[\]\\]/g, '\\$&')
    .replace(/\*\*/g, '\u0000')
    .replace(/\*/g, '[^/]*')
    .replace(/\u0000/g, '.*')
    .replace(/\?/g, '.');
  const full = new RegExp('^' + re + '$');
  return (absPath) => {
    const rel = absPath.split(path.sep).join('/');
    return full.test(rel) || full.test(rel.split('/').pop());
  };
}

module.exports = { Workspace };
