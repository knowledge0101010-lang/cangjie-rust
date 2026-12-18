'use strict';
/**
 * Agent tool definitions: JSON schemas sent to the LLM plus the
 * local executors. All executors receive (workspace, args, ctx).
 */
const { execFile } = require('node:child_process');
const os = require('node:os');

/* ------------------------------------------------------------------ */
/* Schemas (OpenAI function-calling format, works with most providers) */
/* ------------------------------------------------------------------ */

const TOOL_SCHEMAS = [
  {
    type: 'function',
    function: {
      name: 'read_file',
      description: '작업 폴더 내 파일의 내용을 읽습니다. 경로는 작업 폴더 루트 기준 상대경로입니다.',
      parameters: {
        type: 'object',
        properties: {
          path: { type: 'string', description: '상대경로 (예: src/app.js)' }
        },
        required: ['path']
      }
    }
  },
  {
    type: 'function',
    function: {
      name: 'write_file',
      description: '파일 전체를 새로 씁니다. 파일이 없으면 생성합니다. 기존 내용은 완전히 대체되므로 주의하세요. 수정이 목적이면 edit_file을 사용하세요.',
      parameters: {
        type: 'object',
        properties: {
          path: { type: 'string', description: '상대경로' },
          content: { type: 'string', description: '파일의 전체 새 내용' }
        },
        required: ['path', 'content']
      }
    }
  },
  {
    type: 'function',
    function: {
      name: 'edit_file',
      description: '파일의 일부를 교체합니다. old_string은 파일에 정확히 일치해야 하며, 두 곳 이상 일치하면 오류가 납니다(또는 replace_all=true).',
      parameters: {
        type: 'object',
        properties: {
          path: { type: 'string', description: '상대경로' },
          old_string: { type: 'string', description: '교체할 기존 텍스트' },
          new_string: { type: 'string', description: '새 텍스트' },
          replace_all: { type: 'boolean', description: '모든 일치를 교체하려면 true' }
        },
        required: ['path', 'old_string', 'new_string']
      }
    }
  },
  {
    type: 'function',
    function: {
      name: 'list_dir',
      description: '폴더의 항목을 나열합니다.',
      parameters: {
        type: 'object',
        properties: {
          path: { type: 'string', description: '상대경로 (기본값: 루트 ".")' }
        },
        required: []
      }
    }
  },
  {
    type: 'function',
    function: {
      name: 'search_code',
      description: '작업 폴더 전체에서 텍스트/정규식을 검색합니다. pattern은 일반 텍스트 또는 /regex/flags 형식입니다.',
      parameters: {
        type: 'object',
        properties: {
          pattern: { type: 'string', description: '검색할 텍스트 또는 /regex/' },
          glob: { type: 'string', description: '파일 필터 (예: "*.js", "src/**/*.ts")' }
        },
        required: ['pattern']
      }
    }
  },
  {
    type: 'function',
    function: {
      name: 'run_command',
      description: '작업 폴더에서 셸 명령을 실행합니다 (npm test, git status 등). 위험할 수 있으므로 항상 사용자 승인이 필요합니다. 60초 후 타임아웃.',
      parameters: {
        type: 'object',
        properties: {
          command: { type: 'string', description: '실행할 명령 (예: "npm test")' },
          cwd: { type: 'string', description: '작업 폴더 내 상대경로 (기본값: 루트)' }
        },
        required: ['command']
      }
    }
  }
];

/* Which tools are read-only (may be auto-approved) */
const READONLY_TOOLS = new Set(['read_file', 'list_dir', 'search_code']);

function isReadOnly(name) {
  return READONLY_TOOLS.has(name);
}

/* ------------------------------------------------------------------ */
/* Executors                                                           */
/* ------------------------------------------------------------------ */

async function executeTool(workspace, name, args) {
  switch (name) {
    case 'read_file': {
      const r = await workspace.readText(args.path);
      return r.truncated
        ? r.content + `\n\n... (${r.size} 바이트 중 앞부분만 표시됨)`
        : r.content;
    }
    case 'write_file': {
      const r = await workspace.writeText(args.path, args.content ?? '');
      return r.created ? '파일을 생성했습니다: ' + args.path : '파일을 덮어썼습니다: ' + args.path;
    }
    case 'edit_file': {
      const r = await workspace.edit(args.path, args.old_string, args.new_string ?? '', !!args.replace_all);
      return `${args.path}에서 ${r.replaced}곳을 교체했습니다.`;
    }
    case 'list_dir': {
      return await workspace.listDir(args.path || '.');
    }
    case 'search_code': {
      const hits = await workspace.search(args.pattern, args.glob || null);
      if (hits.length === 0) return '일치하는 결과가 없습니다.';
      return hits.map((h) => `${h.path}:${h.line}: ${h.text}`).join('\n');
    }
    case 'run_command': {
      return await runCommand(workspace, args.command, args.cwd || '.');
    }
    default:
      throw new Error('알 수 없는 도구: ' + name);
  }
}

/* ------------------------------------------------------------------ */
/* Shell runner — cmd on Windows, /bin/sh elsewhere                     */
/* ------------------------------------------------------------------ */

function runCommand(workspace, command, cwd) {
  return new Promise((resolve) => {
    const absCwd = workspace.resolve(cwd);
    const isWin = process.platform === 'win32';
    const shell = isWin ? 'cmd.exe' : '/bin/sh';
    const args = isWin ? ['/d', '/s', '/c', command] : ['-c', command];

    let stdout = '';
    let stderr = '';
    let killed = false;

    const child = execFile(shell, args, {
      cwd: absCwd,
      timeout: 60000,
      maxBuffer: 1024 * 1024,
      windowsHide: true,
      env: { ...process.env, ELECTRON_NO_ATTACH_CONSOLE: '1' }
    });

    child.stdout.on('data', (d) => { stdout += d; });
    child.stderr.on('data', (d) => { stderr += d; });

    child.on('close', (code, signal) => {
      const out = stdout.length > 60000 ? stdout.slice(0, 60000) + '\n...(truncated)' : stdout;
      const err = stderr.length > 20000 ? stderr.slice(0, 20000) + '\n...(truncated)' : stderr;
      let text = `exit code: ${code}${signal ? ` (signal: ${signal})` : ''}`;
      if (out) text += `\nstdout:\n${out}`;
      if (err) text += `\nstderr:\n${err}`;
      resolve(text);
    });

    child.on('error', (err) => {
      resolve(`실행 오류: ${err.message}`);
    });
  });
}

module.exports = { TOOL_SCHEMAS, executeTool, isReadOnly };
