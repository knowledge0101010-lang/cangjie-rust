import * as vscode from "vscode";
import { SdkInfo, buildSdkEnv } from "./sdk";

const TERMINAL_NAME = "Cangjie";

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
  // cd then run; quote paths for spaces
  const q = (p: string) => `"${p.replace(/"/g, '\\"')}"`;
  term.sendText(`cd ${q(cwd)} && ${command}`);
}
