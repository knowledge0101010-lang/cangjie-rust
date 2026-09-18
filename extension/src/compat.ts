/**
 * Compatibility / rivalry layer — grey-hat style.
 * Survives official + OpenCJ + cursor-cjplugin co-install without silent sabotage.
 */
import * as path from "path";
import * as vscode from "vscode";

/** Official Marketplace + known community forks we may collide with. */
export const RIVAL_EXTENSION_IDS = [
  "IDE-Innovation-Lab.cangjie",
  "OpenCJ.cangjie",
  "cangjie.cursor-cjplugin",
] as const;

export interface RivalHit {
  id: string;
  version?: string;
  isActive: boolean;
}

export function detectRivals(): RivalHit[] {
  const hits: RivalHit[] = [];
  for (const id of RIVAL_EXTENSION_IDS) {
    const ext = vscode.extensions.getExtension(id);
    if (ext) {
      hits.push({
        id,
        version: ext.packageJSON?.version,
        isActive: ext.isActive,
      });
    }
  }
  return hits;
}

export function formatRivalReport(hits: RivalHit[]): string {
  if (!hits.length) {
    return "No known rival Cangjie extensions detected in this host.";
  }
  const lines = [
    "Detected co-installed Cangjie-related extensions:",
    "",
    "| Extension | Version | Active |",
    "|-----------|---------|--------|",
  ];
  for (const h of hits) {
    lines.push(
      `| \`${h.id}\` | ${h.version ?? "?"} | ${h.isActive ? "yes" : "no"} |`,
    );
  }
  lines.push(
    "",
    "**Grey note:** Official `IDE-Innovation-Lab.cangjie` and OpenCJ share command",
    "prefix `cangjie.*` and languageId `Cangjie`. This extension uses `cangjieCursor.*`",
    "to avoid command collision. `cangjie.cursor-cjplugin` may rewrite `.cursorrules`",
    "and `~/.cursor/mcp.json` — keep it disabled if you want deterministic AI context.",
  );
  return lines.join("\n");
}

/**
 * Force .cj documents onto official languageId `Cangjie` when a rival registered
 * lowercase `cangjie` or left them as Plain Text.
 */
export async function coerceCangjieLanguage(
  doc: vscode.TextDocument,
): Promise<boolean> {
  if (!doc.fileName.endsWith(".cj") && !doc.fileName.endsWith(".cj.macrocall")) {
    return false;
  }
  const id = doc.languageId;
  if (id === "Cangjie") {
    return false;
  }
  if (id === "cangjie" || id === "plaintext" || id === "Log") {
    try {
      await vscode.languages.setTextDocumentLanguage(doc, "Cangjie");
      return true;
    } catch {
      return false;
    }
  }
  return false;
}

export function watchLanguageCoercion(
  context: vscode.ExtensionContext,
): void {
  const enabled = () =>
    vscode.workspace
      .getConfiguration("cangjieCursor")
      .get<boolean>("coerceLanguageId", true);

  const run = (doc: vscode.TextDocument) => {
    if (!enabled()) {
      return;
    }
    void coerceCangjieLanguage(doc);
  };

  for (const doc of vscode.workspace.textDocuments) {
    run(doc);
  }
  context.subscriptions.push(
    vscode.workspace.onDidOpenTextDocument(run),
    vscode.window.onDidChangeActiveTextEditor((ed) => {
      if (ed) {
        run(ed.document);
      }
    }),
  );
}

/** Opt-in .cursorrules seed — never silent home mcp.json writes. */
export const RULES_MARKER_START = "<!-- Cangjie Cursor Extension Rules -->";
export const RULES_MARKER_END = "<!-- End Cangjie Cursor Extension Rules -->";

export const DEFAULT_CURSOR_RULES = `1. Prefer Context7 library id /websites/cangjie-lang_cn_1_0_0 (match installed SDK).
2. Use cjpm init / build / run / test from the module with cjpm.toml.
3. Entry is main() without func; other functions use func; returns use : Type; subtype <: .
4. On macOS set SDKROOT via xcrun before cjpm/cjc.
5. Do not invent Rust/Swift/Kotlin syntax (no fn, impl, print!).
6. Official hubs: https://cangjie-lang.cn/download · https://pkg.cangjie-lang.cn/index · https://cangjie-lang.cn/docs · https://gitcode.com/Cangjie
`;

export async function seedCursorRules(force = false): Promise<string | undefined> {
  const folder = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  if (!folder) {
    void vscode.window.showErrorMessage("No workspace folder for .cursorrules");
    return undefined;
  }
  const target = path.join(folder, ".cursorrules");
  const fs = await import("fs");
  let existing = "";
  if (fs.existsSync(target)) {
    existing = fs.readFileSync(target, "utf8");
  }
  if (existing.includes(RULES_MARKER_START) && !force) {
    const choice = await vscode.window.showWarningMessage(
      ".cursorrules already has Cangjie Cursor markers. Replace?",
      "Replace",
      "Cancel",
    );
    if (choice !== "Replace") {
      return undefined;
    }
  }
  const block = `${RULES_MARKER_START}\n${DEFAULT_CURSOR_RULES}${RULES_MARKER_END}`;
  let next: string;
  if (existing.includes(RULES_MARKER_START)) {
    next = existing.replace(
      new RegExp(`${RULES_MARKER_START}[\\s\\S]*?${RULES_MARKER_END}`, "g"),
      block,
    );
  } else {
    next = `${block}\n\n${existing}`;
  }
  fs.writeFileSync(target, next, "utf8");
  return target;
}

export async function pickAndBindSdk(): Promise<string | undefined> {
  const uris = await vscode.window.showOpenDialog({
    canSelectFiles: false,
    canSelectFolders: true,
    canSelectMany: false,
    openLabel: "Use as CANGJIE_HOME",
    title: "Select Cangjie SDK root (bin/cjc + tools/bin/cjpm)",
  });
  const picked = uris?.[0]?.fsPath;
  if (!picked) {
    return undefined;
  }
  const fs = await import("fs");
  const cjc = path.join(picked, "bin", "cjc");
  const cjpm = path.join(picked, "tools", "bin", "cjpm");
  if (!fs.existsSync(cjc) || !fs.existsSync(cjpm)) {
    void vscode.window.showErrorMessage(
      `Not a Cangjie SDK root (need bin/cjc and tools/bin/cjpm):\n${picked}`,
    );
    return undefined;
  }
  await vscode.workspace
    .getConfiguration("cangjieCursor")
    .update("sdkPath", picked, vscode.ConfigurationTarget.Workspace);
  void vscode.window.showInformationMessage(
    `Bound cangjieCursor.sdkPath → ${picked}`,
  );
  return picked;
}
