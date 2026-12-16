import * as vscode from "vscode";
import { SdkInfo, buildSdkEnv } from "./sdk";

const TERMINAL_NAME = "Cangjie";

export type ShellKind = "posix" | "pwsh" | "cmd";

/** Which shell will receive `sendText` — decides `cd` form and command joiner. */
export function currentShellKind(): ShellKind {
  if (process.platform !== "win32") {
    return "posix";
  }
  const env = vscode.env as unknown as { shell?: string };
  const shell = (env.shell || "").toLowerCase();
  if (shell.includes("pwsh") || shell.includes("powershell")) {
    return "pwsh";
  }
  if (shell.includes("cmd.exe")) {
    return "cmd";
  }
  if (shell) {
    // Git Bash / WSL / nushell etc. behave like a POSIX shell.
    return shell.includes("bash") || shell.includes("zsh") || shell.includes("nu")
      ? "posix"
      : "pwsh";
  }
  const comspec = (process.env.ComSpec || process.env.COMSPEC || "").toLowerCase();
  return comspec.includes("cmd") ? "cmd" : "pwsh";
}

/**
 * Quote a value as a single POSIX shell word.
 * Double quotes alone still allow $(...), backticks, and $VAR expansion,
 * so paths coming from the filesystem must never be interpolated that way.
 */
export function shellQuote(value: string): string {
  return `'${value.replace(/'/g, `'\\''`)}'`;
}

/**
 * Quote a path for the host shell.
 * POSIX shells use single quotes so that $(...), backticks and $VAR stay inert;
 * cmd.exe and PowerShell escape a quote by doubling it inside `""`.
 */
export function quotePath(p: string, kind: ShellKind = currentShellKind()): string {
  if (kind === "posix") {
    return shellQuote(p);
  }
  return `"${p.replace(/"/g, '""')}"`;
}

/**
 * Build one command that runs `exe` with already-quoted `args`.
 * PowerShell only runs a quoted executable path as a command when it is
 * introduced by the `&` call operator; cmd.exe and POSIX shells take the
 * quoted path as the command name directly (`&` would background/fail there).
 */
export function invokeCommand(
  exe: string,
  args: string[] = [],
  kind: ShellKind = currentShellKind(),
): string {
  const quoted = quotePath(exe, kind);
  const head = kind === "pwsh" ? `& ${quoted}` : quoted;
  return [head, ...args].join(" ");
}

/**
 * PowerShell 5.1 has no `&&`, so a `;`-joined line would keep going after a
 * failed step. Insert an explicit exit-code guard between steps instead.
 */
function pwshGuard(previous: string): string {
  const label = previous.replace(/'/g, "''");
  return `if (-not $?) { throw '${label} failed' }`;
}

/** Join `cd` + commands into a single line that the host shell understands. */
export function buildCommandLine(
  cwd: string,
  commands: string[],
  kind: ShellKind = currentShellKind(),
): string {
  // cmd needs /d to switch drives; PowerShell `cd` handles drives natively.
  const cd = kind === "cmd" ? `cd /d ${quotePath(cwd, kind)}` : `cd ${quotePath(cwd, kind)}`;
  if (commands.length === 0) {
    return cd;
  }
  if (kind === "pwsh") {
    // `;` alone loses the `&&` contract: stop the line when a step fails.
    const chain = commands
      .map((step, i) => (i === 0 ? step : `${pwshGuard(commands[i - 1])}; ${step}`))
      .join("; ");
    return `${cd}; ${chain}`;
  }
  return [cd, ...commands].join(" && ");
}

export function getOrCreateTerminal(info: SdkInfo): vscode.Terminal {
  const existing = vscode.window.terminals.find((t) => t.name === TERMINAL_NAME);
  if (existing) {
    return existing;
  }
  return vscode.window.createTerminal({
    name: TERMINAL_NAME,
    env: buildSdkEnv(info) as { [key: string]: string | null | undefined },
    message: `CANGJIE_HOME=${info.home}`,
  });
}

export function runInTerminal(
  info: SdkInfo,
  cwd: string,
  command: string | string[],
  reveal = true,
): void {
  const term = getOrCreateTerminal(info);
  if (reveal) {
    term.show(true);
  }
  const commands = Array.isArray(command) ? command : [command];
  term.sendText(buildCommandLine(cwd, commands));
}
