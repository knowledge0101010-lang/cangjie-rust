/**
 * Dependency-free checks for the shell-command and SDK-PATH helpers.
 *
 * These are the pure functions behind the Windows fixes, so they can be exercised
 * without launching VS Code: `vscode` is stubbed and `process.platform` is faked
 * before the compiled modules are loaded (both `IS_WINDOWS` and
 * `CANDIDATE_HOMES` are read at load time).
 *
 * Run with `npm test` (compiles first) from `extension/`.
 */
"use strict";

const assert = require("assert");
const fs = require("fs");
const os = require("os");
const path = require("path");
const Module = require("module");

/* ------------------------------------------------------------------ stubs */

const vscodeStub = {
  env: { shell: "" },
  workspace: { getConfiguration: () => ({ get: (_key, fallback) => fallback }) },
  window: { terminals: [], createTerminal: () => ({ sendText() {}, show() {} }) },
};
const realLoad = Module._load;
Module._load = function (request, parent, isMain) {
  if (request === "vscode") {
    return vscodeStub;
  }
  return realLoad.call(this, request, parent, isMain);
};

const OUT = path.join(__dirname, "..", "out");

/** Load a compiled module with `process.platform` faked to `platform`. */
function loadFor(platform, name) {
  Object.defineProperty(process, "platform", { value: platform, configurable: true });
  const file = path.join(OUT, name + ".js");
  delete require.cache[require.resolve(file)];
  return require(file);
}

/** Run `fn` with only the given PATH spellings present in `process.env`. */
function withPathEnv(entries, fn) {
  const backup = { PATH: process.env.PATH, Path: process.env.Path };
  delete process.env.PATH;
  delete process.env.Path;
  for (const [key, value] of Object.entries(entries)) {
    process.env[key] = value;
  }
  try {
    return fn();
  } finally {
    delete process.env.PATH;
    delete process.env.Path;
    if (backup.PATH !== undefined) process.env.PATH = backup.PATH;
    if (backup.Path !== undefined) process.env.Path = backup.Path;
  }
}

const results = [];
function test(name, fn) {
  try {
    fn();
    results.push({ ok: true, name });
  } catch (err) {
    results.push({ ok: false, name, error: err });
  }
}

/* ------------------------------------------------- shell command building */

const terminal = loadFor("win32", "terminal");
const { invokeCommand, buildCommandLine, quotePath } = terminal;

test("pwsh invokes a quoted executable through the & call operator", () => {
  const line = invokeCommand("C:\\sdk\\tools\\bin\\cjfmt.exe", ["-f", quotePath("C:\\a b\\x.cj")], "pwsh");
  assert.strictEqual(line, '& "C:\\sdk\\tools\\bin\\cjfmt.exe" -f "C:\\a b\\x.cj"');
});

test("cmd and posix do not prepend & (it is a separator/backgrounding there)", () => {
  const cmdLine = invokeCommand("/sdk/tools/bin/cjfmt", ["-f", quotePath("/a b/x.cj", "cmd")], "cmd");
  assert.strictEqual(cmdLine, '"/sdk/tools/bin/cjfmt" -f "/a b/x.cj"', "cmd");
  // posix quotes with single quotes so $(...), backticks and $VAR stay inert (main's shellQuote fix).
  const posixLine = invokeCommand("/sdk/tools/bin/cjfmt", ["-f", quotePath("/a b/x.cj", "posix")], "posix");
  assert.strictEqual(posixLine, "'/sdk/tools/bin/cjfmt' -f '/a b/x.cj'", "posix");
  for (const line of [cmdLine, posixLine]) {
    assert.ok(!line.startsWith("&"), line);
  }
});

test("posix quoting keeps shell substitution inert", () => {
  assert.strictEqual(quotePath("$(touch /tmp/pwn)", "posix"), "'$(touch /tmp/pwn)'");
  assert.strictEqual(quotePath("/a b/it's/x.cj", "posix"), "'/a b/it'\\''s/x.cj'");
});

test("pwsh keeps the && contract: a failed step throws before the next runs", () => {
  const line = buildCommandLine("C:\\proj", ["cjpm build", "cjpm run"], "pwsh");
  assert.strictEqual(
    line,
    'cd "C:\\proj"; cjpm build; if (-not $?) { throw \'cjpm build failed\' }; cjpm run',
  );
  assert.ok(!line.includes("&&"), "pwsh 5.1 has no &&");
});

test("pwsh single command adds no guard", () => {
  assert.strictEqual(buildCommandLine("C:\\proj", ["cjpm test"], "pwsh"), 'cd "C:\\proj"; cjpm test');
});

test("cmd uses cd /d and &&", () => {
  assert.strictEqual(
    buildCommandLine("C:\\proj", ["cjpm build", "cjpm run"], "cmd"),
    'cd /d "C:\\proj" && cjpm build && cjpm run',
  );
});

test("posix uses cd and &&", () => {
  assert.strictEqual(
    buildCommandLine("/tmp/proj", ["cjpm build", "cjpm run"], "posix"),
    "cd '/tmp/proj' && cjpm build && cjpm run",
  );
});

/* ------------------------------------------------------- SDK PATH merge */

const info = (home) => ({ home, runtimeLib: path.join(home, "runtime", "lib", "windows_x86_64_cjnative") });

test("Windows Path-only environment stays a single `Path` with SDK dirs prepended", () => {
  const sdk = loadFor("win32", "sdk");
  const home = "C:\\cangjie";
  const systemPath = "C:\\Windows\\System32;C:\\Git\\cmd";
  withPathEnv({ Path: systemPath }, () => {
    const env = sdk.buildSdkEnv(info(home));
    const pathKeys = Object.keys(env).filter((k) => k.toUpperCase() === "PATH");
    assert.deepStrictEqual(pathKeys, ["Path"], "exactly one spelling must remain");
    const expected = [
      info(home).runtimeLib,
      path.join(home, "tools", "lib"),
      path.join(home, "bin"),
      path.join(home, "tools", "bin"),
      path.join(os.homedir(), ".cjpm", "bin"),
      systemPath,
    ].join(path.delimiter);
    assert.strictEqual(env.Path, expected, "SDK dirs first, inherited PATH kept last");
  });
});

test("Windows env carrying both Path and PATH collapses to one key without losing the value", () => {
  const sdk = loadFor("win32", "sdk");
  const systemPath = "C:\\Windows\\System32";
  withPathEnv({ Path: systemPath, PATH: systemPath }, () => {
    const env = sdk.buildSdkEnv(info("C:\\cangjie"));
    const pathKeys = Object.keys(env).filter((k) => k.toUpperCase() === "PATH");
    assert.deepStrictEqual(pathKeys, ["Path"]);
    assert.strictEqual(env.Path.slice(-systemPath.length), systemPath);
  });
});

test("Windows env with no PATH at all still gets a Path", () => {
  const sdk = loadFor("win32", "sdk");
  const home = "C:\\cangjie";
  withPathEnv({}, () => {
    const env = sdk.buildSdkEnv(info(home));
    const pathKeys = Object.keys(env).filter((k) => k.toUpperCase() === "PATH");
    assert.deepStrictEqual(pathKeys, ["Path"]);
    const expected = [
      info(home).runtimeLib,
      path.join(home, "tools", "lib"),
      path.join(home, "bin"),
      path.join(home, "tools", "bin"),
      path.join(os.homedir(), ".cjpm", "bin"),
    ].join(path.delimiter);
    assert.strictEqual(env.Path, expected);
  });
});

test("POSIX keeps a single PATH and never invents a Path", () => {
  const sdk = loadFor("linux", "sdk");
  const home = "/opt/cangjie";
  const inherited = "/usr/bin:/bin";
  withPathEnv({ PATH: inherited }, () => {
    const env = sdk.buildSdkEnv(info(home));
    assert.ok(!("Path" in env));
    const expected = [
      path.join(home, "bin"),
      path.join(home, "tools", "bin"),
      path.join(os.homedir(), ".cjpm", "bin"),
      inherited,
    ].join(path.delimiter);
    assert.strictEqual(env.PATH, expected);
  });
});

/* --------------------------------------------------- tool path fallback */

function fakeSdk() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "cangjie-sdk-"));
  fs.mkdirSync(path.join(root, "bin"), { recursive: true });
  fs.mkdirSync(path.join(root, "tools", "bin"), { recursive: true });
  fs.writeFileSync(path.join(root, "bin", "cjc"), "");
  fs.writeFileSync(path.join(root, "tools", "bin", "cjpm"), "");
  fs.writeFileSync(path.join(root, "tools", "bin", "cjfmt"), "");
  return root;
}

test("tool paths: Windows reports the .exe name only for tools that are missing", () => {
  const root = fakeSdk();
  const saved = process.env.CANGJIE_HOME;
  process.env.CANGJIE_HOME = root;
  try {
    const sdk = loadFor("win32", "sdk");
    const info = sdk.getSdkInfo();
    assert.ok(info, "SDK with plain tool names must still be detected");
    assert.strictEqual(info.cjfmt, path.join(root, "tools", "bin", "cjfmt"), "existing plain tool wins");
    assert.strictEqual(info.cjdb, path.join(root, "tools", "bin", "cjdb.exe"), "missing tool shows the shipped name");
  } finally {
    if (saved === undefined) {
      delete process.env.CANGJIE_HOME;
    } else {
      process.env.CANGJIE_HOME = saved;
    }
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test("tool paths: non-Windows never reports a .exe fallback", () => {
  const root = fakeSdk();
  const saved = process.env.CANGJIE_HOME;
  process.env.CANGJIE_HOME = root;
  try {
    const sdk = loadFor("linux", "sdk");
    const info = sdk.getSdkInfo();
    assert.ok(info);
    assert.strictEqual(info.cjdb, path.join(root, "tools", "bin", "cjdb"));
    assert.ok(!info.cjdb.endsWith(".exe"));
  } finally {
    if (saved === undefined) {
      delete process.env.CANGJIE_HOME;
    } else {
      process.env.CANGJIE_HOME = saved;
    }
    fs.rmSync(root, { recursive: true, force: true });
  }
});

/* --------------------------------------------------------------- report */

let failed = 0;
for (const r of results) {
  if (r.ok) {
    console.log(`ok   ${r.name}`);
  } else {
    failed += 1;
    console.log(`FAIL ${r.name}\n     ${r.error.message}`);
  }
}
console.log(`\n${results.length - failed}/${results.length} checks passed`);
process.exit(failed === 0 ? 0 : 1);
