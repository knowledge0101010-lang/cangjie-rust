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
  lspServer: string;
  runtimeLib: string;
  arch: string;
}

const OFFICIAL_HOME = path.join(
  os.homedir(),
  "Projects/CJPLUK/sdk/cangjie-official-1.0.5/cangjie",
);

const CANDIDATE_HOMES = [
  process.env.CANGJIE_HOME,
  OFFICIAL_HOME,
  path.join(os.homedir(), "Projects/CJPLUK/sdk/cangjie"),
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

function looksLikeSdk(home: string): boolean {
  try {
    return (
      fs.existsSync(path.join(home, "bin", "cjc")) &&
      fs.existsSync(path.join(home, "tools", "bin", "cjpm"))
    );
  } catch {
    return false;
  }
}

export function getSdkInfo(): SdkInfo | undefined {
  const home = resolveSdkHome();
  if (!home) {
    return undefined;
  }
  const archRaw = os.arch() === "arm64" ? "aarch64" : os.arch();
  const platform = process.platform === "darwin" ? "darwin" : process.platform;
  const runtimeLib = path.join(
    home,
    "runtime",
    "lib",
    `${platform}_${archRaw}_cjnative`,
  );
  const toolsBin = path.join(home, "tools", "bin");
  const bin = path.join(home, "bin");
  const lspName = process.platform === "win32" ? "LSPServer.exe" : "LSPServer";
  return {
    home,
    cjc: path.join(bin, "cjc"),
    cjpm: path.join(toolsBin, "cjpm"),
    cjfmt: path.join(toolsBin, "cjfmt"),
    lspServer: path.join(toolsBin, lspName),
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
  if (/\b1\.0\.\d+\b/.test(versionText) || /\b1\.1\.\d+\b/.test(versionText)) {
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

export function buildSdkEnv(info: SdkInfo): NodeJS.ProcessEnv {
  const env: NodeJS.ProcessEnv = { ...process.env };
  env.CANGJIE_HOME = info.home;
  const pathParts = [
    path.join(info.home, "bin"),
    path.join(info.home, "tools", "bin"),
    path.join(os.homedir(), ".cjpm", "bin"),
    env.PATH || "",
  ];
  env.PATH = pathParts.join(path.delimiter);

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
  }
  return env;
}

export async function doctorReport(): Promise<string> {
  const lines: string[] = ["# Cangjie Cursor Extension — SDK Doctor", ""];
  const configured = configuredSdkPath();
  lines.push(`Configured sdkPath: ${configured || "(empty -> auto-detect)"}`);
  const info = getSdkInfo();
  if (!info) {
    lines.push("", "## Result: SDK NOT FOUND", "");
    lines.push("Set `cangjieCursor.sdkPath` to the official Huawei Cangjie SDK root, e.g.:");
    lines.push("`" + OFFICIAL_HOME + "`");
    lines.push("", "Expected layout:");
    lines.push("- `bin/cjc`");
    lines.push("- `tools/bin/cjpm`");
    lines.push("- `tools/bin/LSPServer`");
    lines.push("- `envsetup.sh`");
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
  lines.push(
    `SDKROOT: ${env.SDKROOT || "(unset - macOS link may fail with -lSystem)"}`,
  );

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
    const out = path.join(tmp, "smoke");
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
  }

  return lines.join("\n");
}
