import * as fs from "fs";
import * as os from "os";
import * as path from "path";
import * as vscode from "vscode";

export type SdkProfile = "official" | "cjpluk-eh" | "unknown";

export interface SdkInfo {
  home: string;
  cjc: string;
  cjpm: string;
  cjfmt: string;
  cjlint: string;
  cjdb: string;
  lspServer: string;
  runtimeLib: string;
  arch: string;
}

export const IS_WINDOWS = process.platform === "win32";
/** Windows SDK tool binaries carry a `.exe` suffix. */
export const EXE = IS_WINDOWS ? ".exe" : "";

const OFFICIAL_HOME = path.join(
  os.homedir(),
  "Projects/CJPLUK/sdk/cangjie-official-1.0.5/cangjie",
);

/** Windows installer default (`C:\\cangjie`) plus common user-side installs. */
function windowsCandidateHomes(): string[] {
  const homes: string[] = [];
  const systemDrive = process.env.SystemDrive || "C:";
  homes.push(path.join(systemDrive + path.sep, "cangjie"));
  const programFiles = process.env.ProgramFiles;
  if (programFiles) {
    homes.push(path.join(programFiles, "Cangjie"));
  }
  const localAppData = process.env.LOCALAPPDATA;
  if (localAppData) {
    homes.push(path.join(localAppData, "Cangjie"));
  }
  homes.push(path.join(os.homedir(), "tools", "cangjie-sdk", "cangjie"));
  return homes;
}

const CANDIDATE_HOMES = [
  process.env.CANGJIE_HOME,
  OFFICIAL_HOME,
  path.join(os.homedir(), "Projects/CJPLUK/sdk/cangjie"),
  ...(IS_WINDOWS ? windowsCandidateHomes() : []),
  path.join(os.homedir(), "Downloads", "cangjie"),
  path.join(os.homedir(), "cangjie"),
  "/opt/cangjie",
  "/usr/local/cangjie",
].filter((v): v is string => Boolean(v && v.trim()));

export function configuredSdkPath(): string {
  return vscode.workspace
    .getConfiguration("cangjieCursor")
    .get<string>("sdkPath", "")
    .trim();
}

export function resolveSdkHome(): string | undefined {
  const configured = configuredSdkPath();
  const homes = configured ? [configured, ...CANDIDATE_HOMES] : CANDIDATE_HOMES;
  for (const home of homes) {
    if (looksLikeSdk(home)) {
      return path.resolve(home);
    }
  }
  return undefined;
}

function existsExact(p: string): boolean {
  try {
    return fs.existsSync(p) && fs.statSync(p).isFile();
  } catch {
    return false;
  }
}

/** Resolve a tool inside the SDK, tolerating a missing/extra platform suffix. */
function toolPath(dir: string, base: string): string {
  const plain = path.join(dir, base);
  const withExe = path.join(dir, base + EXE);
  if (existsExact(withExe)) {
    return withExe;
  }
  if (existsExact(plain)) {
    return plain;
  }
  // Nothing exists: report the name the SDK would actually ship. Only Windows
  // appends `.exe`, so the fallback must stay on the plain path elsewhere.
  return IS_WINDOWS ? withExe : plain;
}

function looksLikeSdk(home: string): boolean {
  try {
    const hasCjc =
      existsExact(path.join(home, "bin", "cjc" + EXE)) ||
      existsExact(path.join(home, "bin", "cjc"));
    const hasCjpm =
      existsExact(path.join(home, "tools", "bin", "cjpm" + EXE)) ||
      existsExact(path.join(home, "tools", "bin", "cjpm"));
    return hasCjc && hasCjpm;
  } catch {
    return false;
  }
}

/** Cangjie runtime dirs are named `<os>_<arch>_cjnative` (windows_x86_64_cjnative). */
function runtimePlatform(): string {
  if (process.platform === "win32") {
    return "windows";
  }
  return process.platform === "darwin" ? "darwin" : process.platform;
}

function runtimeArch(): string {
  const arch = os.arch();
  if (arch === "arm64") {
    return "aarch64";
  }
  if (arch === "x64") {
    return "x86_64";
  }
  return arch;
}

function resolveRuntimeLib(home: string, archRaw: string): string {
  const expected = path.join(
    home,
    "runtime",
    "lib",
    `${runtimePlatform()}_${archRaw}_cjnative`,
  );
  if (fs.existsSync(expected)) {
    return expected;
  }
  // Fall back to whatever *_cjnative dir the SDK actually shipped.
  try {
    const libRoot = path.join(home, "runtime", "lib");
    const hit = fs
      .readdirSync(libRoot, { withFileTypes: true })
      .find((d) => d.isDirectory() && d.name.endsWith("_cjnative"));
    if (hit) {
      return path.join(libRoot, hit.name);
    }
  } catch {
    /* ignore */
  }
  return expected;
}

export function getSdkInfo(): SdkInfo | undefined {
  const home = resolveSdkHome();
  if (!home) {
    return undefined;
  }
  const archRaw = runtimeArch();
  const runtimeLib = resolveRuntimeLib(home, archRaw);
  const toolsBin = path.join(home, "tools", "bin");
  const bin = path.join(home, "bin");
  return {
    home,
    cjc: toolPath(bin, "cjc"),
    cjpm: toolPath(toolsBin, "cjpm"),
    cjfmt: toolPath(toolsBin, "cjfmt"),
    cjlint: toolPath(toolsBin, "cjlint"),
    cjdb: toolPath(toolsBin, "cjdb"),
    lspServer: toolPath(toolsBin, "LSPServer"),
    runtimeLib,
    arch: archRaw,
  };
}

export function classifySdkProfile(versionText: string, home: string): SdkProfile {
  const v = versionText.toLowerCase();
  if (
    home.includes("cangjie-eh-beta") ||
    v.includes("eh-beta") ||
    v.includes("0.0.1") ||
    v.includes("incorrect")
  ) {
    return "cjpluk-eh";
  }
  // Any 1.x release is the official Huawei toolchain (1.0.5, 1.1.x, 1.2.1, ...).
  if (/\b1\.\d+\.\d+\b/.test(versionText)) {
    return "official";
  }
  return "unknown";
}

export function resolveMacSdkRoot(): string | undefined {
  try {
    const { execFileSync } = require("child_process") as typeof import("child_process");
    return execFileSync("xcrun", ["--sdk", "macosx", "--show-sdk-path"], {
      encoding: "utf8",
    }).trim();
  } catch {
    return undefined;
  }
}

/**
 * Windows env blocks normally spell the variable `Path`, POSIX spells it `PATH`.
 * Pick the key that exists in the inherited environment so its value is merged
 * instead of shadowed by a second, empty spelling of the same variable.
 */
function pathEnvKey(env: NodeJS.ProcessEnv): string {
  if (!IS_WINDOWS) {
    return "PATH";
  }
  // Keep the Windows spelling when the inherited block uses it.
  return env.Path !== undefined || env.PATH === undefined ? "Path" : "PATH";
}

export function buildSdkEnv(info: SdkInfo): NodeJS.ProcessEnv {
  const env: NodeJS.ProcessEnv = { ...process.env };
  env.CANGJIE_HOME = info.home;

  // Keep exactly one spelling of the variable: an inherited env can carry both
  // `Path` and `PATH`, and a child process would drop one of them, losing either
  // the SDK prefix or the system path.
  const pathKey = pathEnvKey(env);
  const inheritedPath = env[pathKey] || "";
  delete env.PATH;
  delete env.Path;
  env[pathKey] = [
    path.join(info.home, "bin"),
    path.join(info.home, "tools", "bin"),
    path.join(os.homedir(), ".cjpm", "bin"),
    inheritedPath,
  ]
    .filter(Boolean)
    .join(path.delimiter);

  const toolsLib = path.join(info.home, "tools", "lib");
  if (process.platform === "darwin") {
    env.DYLD_LIBRARY_PATH = [info.runtimeLib, toolsLib, env.DYLD_LIBRARY_PATH || ""]
      .filter(Boolean)
      .join(path.delimiter);
    if (!env.SDKROOT) {
      const sdkRoot = resolveMacSdkRoot();
      if (sdkRoot) {
        env.SDKROOT = sdkRoot;
      }
    }
  } else if (process.platform === "linux") {
    env.LD_LIBRARY_PATH = [info.runtimeLib, toolsLib, env.LD_LIBRARY_PATH || ""]
      .filter(Boolean)
      .join(path.delimiter);
  } else if (IS_WINDOWS) {
    // Windows resolves DLLs via PATH: runtime + tools lib must be visible.
    env[pathKey] = [info.runtimeLib, toolsLib, env[pathKey] || ""]
      .filter(Boolean)
      .join(path.delimiter);
  }
  return env;
}

export async function doctorReport(): Promise<string> {
  const lines: string[] = ["# Cangjie Cursor Extension — SDK Doctor", ""];
  lines.push(
    `Host: ${process.platform}/${os.arch()} — runtime dir hint \`${runtimePlatform()}_${runtimeArch()}_cjnative\``,
  );
  const configured = configuredSdkPath();
  lines.push(`Configured sdkPath: ${configured || "(empty -> auto-detect)"}`);
  const info = getSdkInfo();
  if (!info) {
    lines.push("", "## Result: SDK NOT FOUND", "");
    lines.push("Set `cangjieCursor.sdkPath` to the official Huawei Cangjie SDK root, e.g.:");
    lines.push("`" + OFFICIAL_HOME + "`");
    if (IS_WINDOWS) {
      lines.push("`C:\\\\cangjie` (Windows installer default)");
    }
    lines.push("", "Expected layout:");
    lines.push(`- \`bin/cjc${EXE}\``);
    lines.push(`- \`tools/bin/cjpm${EXE}\``);
    lines.push(`- \`tools/bin/LSPServer${EXE}\``);
    lines.push(IS_WINDOWS ? "- `envsetup.ps1`" : "- `envsetup.sh`");
    lines.push("", `PATH seen by the host: ${process.env.PATH?.split(path.delimiter).length ?? 0} entries`);
    return lines.join("\n");
  }

  lines.push(`Resolved CANGJIE_HOME: ${info.home}`);
  lines.push(`Arch hint: ${info.arch}`);
  lines.push("");
  lines.push("| Tool | Path | Exists |");
  lines.push("|------|------|--------|");
  for (const [name, p] of [
    ["cjc", info.cjc],
    ["cjpm", info.cjpm],
    ["cjfmt", info.cjfmt],
    ["cjlint", info.cjlint],
    ["cjdb", info.cjdb],
    ["LSPServer", info.lspServer],
  ] as const) {
    lines.push(`| ${name} | \`${p}\` | ${fs.existsSync(p) ? "yes" : "NO"} |`);
  }
  lines.push("");
  lines.push(
    `Runtime lib dir: \`${info.runtimeLib}\` (${fs.existsSync(info.runtimeLib) ? "ok" : "missing"})`,
  );

  const env = buildSdkEnv(info);
  lines.push("");
  if (process.platform === "darwin") {
    lines.push(
      `SDKROOT: ${env.SDKROOT || "(unset - macOS link may fail with -lSystem)"}`,
    );
  } else if (IS_WINDOWS) {
    lines.push(`DLL search: \`${info.runtimeLib}\` (prepended to PATH)`);
  }

  let versionText = "";
  try {
    const { execFile } = await import("child_process");
    const { promisify } = await import("util");
    const execFileAsync = promisify(execFile);
    const { stdout, stderr } = await execFileAsync(info.cjc, ["--version"], {
      env,
      timeout: 8000,
    });
    versionText = `${stdout}\n${stderr}`.trim();
    lines.push("", "## cjc --version", "```", versionText || stdout.trim(), "```");
  } catch (err) {
    lines.push("", "## cjc --version failed", String(err));
  }

  const profile = classifySdkProfile(versionText, info.home);
  lines.push("", `## Profile: **${profile}**`);
  if (profile === "official") {
    lines.push("Huawei official Cangjie toolchain (preferred default).");
  } else if (profile === "cjpluk-eh") {
    lines.push(
      "CJPLUK EH-beta / experimental - prefer official 1.0.5 for normal work.",
    );
  } else {
    lines.push("Could not classify; verify `cjc --version` manually.");
  }

  try {
    const { execFile } = await import("child_process");
    const { promisify } = await import("util");
    const execFileAsync = promisify(execFile);
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "cangjie-doctor-"));
    const src = path.join(tmp, "smoke.cj");
    const out = path.join(tmp, "smoke" + EXE);
    fs.writeFileSync(src, 'main() {\n    println("doctor-smoke-ok")\n}\n');
    await execFileAsync(info.cjc, [src, "-o", out], { env, timeout: 60000 });
    const { stdout } = await execFileAsync(out, [], { env, timeout: 10000 });
    lines.push("", "## Link smoke", "```", stdout.trim() || "(no stdout)", "```");
    lines.push(
      stdout.includes("doctor-smoke-ok") ? "Result: **PASS**" : "Result: unexpected output",
    );
    try {
      fs.rmSync(tmp, { recursive: true, force: true });
    } catch {
      /* ignore */
    }
  } catch (err) {
    lines.push("", "## Link smoke **FAILED**", String(err));
    if (!env.SDKROOT && process.platform === "darwin") {
      lines.push("Hint: set SDKROOT via `xcrun --sdk macosx --show-sdk-path`.");
    }
    if (IS_WINDOWS) {
      lines.push(
        "Hint: make sure the Microsoft Visual C++ runtime is installed and that",
        "`" + info.runtimeLib + "` is on PATH (the extension adds it automatically).",
      );
    }
  }

  return lines.join("\n");
}
