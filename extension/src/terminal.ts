import * as vscode from "vscode";
import { SdkInfo, buildSdkEnv } from "./sdk";

const TERMINAL_NAME = "Cangjie";

/**
 * Quote a value as a single POSIX shell word.
 * Double quotes alone still allow $(...), backticks, and $VAR expansion,
 * so paths coming from the filesystem must never be interpolated that way.
 */
export function shellQuote(value: string): string {
  return `'${value.replace(/'/g, `'\\''`)}'`;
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
  command: string,
  reveal = true,
): void {
  const term = getOrCreateTerminal(info);
  if (reveal) {
    term.show(true);
  }
  term.sendText(`cd ${shellQuote(cwd)} && ${command}`);
}
