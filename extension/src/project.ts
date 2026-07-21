import * as fs from "fs";
import * as path from "path";
import * as vscode from "vscode";

/** Walk up from start until cjpm.toml is found. */
export function findCjpmRoot(start: string | undefined): string | undefined {
  if (!start) {
    return undefined;
  }
  let cur = path.resolve(start);
  const { root } = path.parse(cur);
  while (true) {
    const candidate = path.join(cur, "cjpm.toml");
    if (fs.existsSync(candidate)) {
      return cur;
    }
    if (cur === root) {
      break;
    }
    cur = path.dirname(cur);
  }
  return undefined;
}

export function activeOrWorkspaceRoot(): string | undefined {
  const editor = vscode.window.activeTextEditor;
  if (editor) {
    const fromFile = findCjpmRoot(path.dirname(editor.document.uri.fsPath));
    if (fromFile) {
      return fromFile;
    }
  }
  const folder = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  if (folder) {
    const nested = findCjpmRoot(folder);
    if (nested) {
      return nested;
    }
    // Prefer commercial apps / playground in this extension repo
    for (const rel of [
      "apps/asian_charset",
      "apps/http_server",
      "apps/agent_lab",
      "playground",
    ]) {
      const candidate = path.join(folder, rel);
      if (fs.existsSync(path.join(candidate, "cjpm.toml"))) {
        return candidate;
      }
    }
    return folder;
  }
  return undefined;
}

export async function pickNewProjectDir(): Promise<{ name: string; dir: string } | undefined> {
  const name = await vscode.window.showInputBox({
    prompt: "Cangjie project name (cjpm package name)",
    value: "hello_cj",
    validateInput: (v) =>
      /^[A-Za-z_][A-Za-z0-9_]*$/.test(v) ? undefined : "Use identifier-like name (letters/digits/_)",
  });
  if (!name) {
    return undefined;
  }

  const parentUri = await vscode.window.showOpenDialog({
    canSelectFiles: false,
    canSelectFolders: true,
    canSelectMany: false,
    openLabel: "Create project here",
    defaultUri: vscode.workspace.workspaceFolders?.[0]?.uri,
  });
  if (!parentUri?.[0]) {
    return undefined;
  }
  const dir = path.join(parentUri[0].fsPath, name);
  return { name, dir };
}
