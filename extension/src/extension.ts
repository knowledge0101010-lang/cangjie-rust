import * as fs from "fs";
import * as path from "path";
import * as vscode from "vscode";
import { DemoTreeProvider, findDemo } from "./demos";
import { restartLsp, startLsp, stopLsp } from "./lsp";
import { activeOrWorkspaceRoot, pickNewProjectDir } from "./project";
import { doctorReport, getSdkInfo } from "./sdk";
import { invokeCommand, quotePath, runInTerminal } from "./terminal";

let statusBar: vscode.StatusBarItem;
let extContext: vscode.ExtensionContext;
let demoProvider: DemoTreeProvider | undefined;

export async function activate(context: vscode.ExtensionContext): Promise<void> {
  extContext = context;
  statusBar = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 100);
  statusBar.command = "cangjieCursor.doctor";
  context.subscriptions.push(statusBar);
  void refreshStatus();

  const root = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  demoProvider = new DemoTreeProvider(root);
  context.subscriptions.push(
    vscode.window.registerTreeDataProvider("cangjieCursor.demos", demoProvider),
  );

  const cmds: Array<[string, (...args: never[]) => unknown]> = [
    ["cangjieCursor.doctor", showDoctor],
    ["cangjieCursor.newProject", newProject],
    ["cangjieCursor.build", () => cjpmTask("build")],
    ["cangjieCursor.run", () => cjpmTask("run")],
    ["cangjieCursor.test", () => cjpmTask("test")],
    ["cangjieCursor.clean", () => cjpmTask("clean")],
    ["cangjieCursor.lint", lintProject],
    ["cangjieCursor.format", formatActive],
    ["cangjieCursor.formatFolder", formatFolder],
    ["cangjieCursor.restartLsp", restartLspCmd],
    ["cangjieCursor.openPlayground", openPlayground],
    ["cangjieCursor.openDemo", openDemo],
    ["cangjieCursor.runDemo", runDemo],
    ["cangjieCursor.showWelcome", showWelcome],
    ["cangjieCursor.showProvenance", showProvenance],
  ];
  for (const [id, fn] of cmds) {
    context.subscriptions.push(vscode.commands.registerCommand(id, fn));
  }

  context.subscriptions.push(
    vscode.workspace.onDidChangeConfiguration((e) => {
      if (e.affectsConfiguration("cangjieCursor")) {
        void refreshStatus();
        void bootstrapLsp();
      }
    }),
  );

  context.subscriptions.push(
    vscode.workspace.onDidSaveTextDocument((doc) => {
      if (doc.languageId !== "Cangjie") {
        return;
      }
      const auto = vscode.workspace
        .getConfiguration("cangjieCursor")
        .get<boolean>("autoBuildOnSave", false);
      if (auto) {
        void cjpmTask("build");
      }
    }),
  );

  await bootstrapLsp();
  const showOnStart = vscode.workspace
    .getConfiguration("cangjieCursor")
    .get<boolean>("showWelcomeOnStartup", true);
  if (showOnStart) {
    const key = "cangjieCursor.welcomeShown";
    if (!context.globalState.get(key)) {
      await showWelcome();
      await context.globalState.update(key, true);
    }
  }
}

export async function deactivate(): Promise<void> {
  await stopLsp();
}

async function refreshStatus(): Promise<void> {
  const info = getSdkInfo();
  if (!info) {
    statusBar.text = "$(warning) 仓颉: SDK?";
    statusBar.tooltip = "SDK not found — click Doctor";
    statusBar.show();
    return;
  }
  let version = "SDK";
  try {
    const { execFile } = await import("child_process");
    const { promisify } = await import("util");
    const execFileAsync = promisify(execFile);
    const { buildSdkEnv } = await import("./sdk");
    const { stdout } = await execFileAsync(info.cjc, ["--version"], {
      env: buildSdkEnv(info),
      timeout: 5000,
    });
    const m = stdout.match(/(\d+\.\d+\.\d+)/);
    if (m) {
      version = m[1];
    }
  } catch {
    // keep default
  }
  statusBar.text = `$(zap) 仓颉 ${version}`;
  statusBar.tooltip = `CANGJIE_HOME=${info.home}`;
  statusBar.show();
}

async function bootstrapLsp(): Promise<void> {
  const info = getSdkInfo();
  if (!info) {
    return;
  }
  try {
    await startLsp(extContext, info);
  } catch (err) {
    void vscode.window.showWarningMessage(`Cangjie LSP failed to start: ${String(err)}`);
  }
}

async function requireSdk() {
  const info = getSdkInfo();
  if (!info) {
    const choice = await vscode.window.showErrorMessage(
      "Cangjie SDK not found. Run Doctor or set cangjieCursor.sdkPath.",
      "Doctor",
      "Open Settings",
    );
    if (choice === "Doctor") {
      await showDoctor();
    } else if (choice === "Open Settings") {
      await vscode.commands.executeCommand(
        "workbench.action.openSettings",
        "cangjieCursor.sdkPath",
      );
    }
    return undefined;
  }
  return info;
}

async function showDoctor(): Promise<void> {
  const md = await doctorReport();
  const doc = await vscode.workspace.openTextDocument({
    content: md,
    language: "markdown",
  });
  await vscode.window.showTextDocument(doc, { preview: true });
  await refreshStatus();
}

async function cjpmTask(task: "build" | "run" | "test" | "clean"): Promise<void> {
  const info = await requireSdk();
  if (!info) {
    return;
  }
  const root = activeOrWorkspaceRoot();
  if (!root || !fs.existsSync(path.join(root, "cjpm.toml"))) {
    void vscode.window.showErrorMessage(
      "No cjpm.toml found. Open a Cangjie project, pick a Demo, or run New Project.",
    );
    return;
  }
  runInTerminal(info, root, `cjpm ${task}`);
}

async function lintProject(): Promise<void> {
  const info = await requireSdk();
  if (!info) {
    return;
  }
  const root = activeOrWorkspaceRoot();
  if (!root) {
    return;
  }
  const src = fs.existsSync(path.join(root, "src")) ? path.join(root, "src") : root;
  if (!fs.existsSync(info.cjlint)) {
    void vscode.window.showWarningMessage(
      `cjlint not found in SDK tools/bin (${info.cjlint})`,
    );
    return;
  }
  // cjlint accepts a file or a directory after -f.
  runInTerminal(info, root, invokeCommand(info.cjlint, ["-f", quotePath(src)]));
}

async function newProject(): Promise<void> {
  const info = await requireSdk();
  if (!info) {
    return;
  }
  const picked = await pickNewProjectDir();
  if (!picked) {
    return;
  }
  if (fs.existsSync(picked.dir) && fs.readdirSync(picked.dir).length > 0) {
    void vscode.window.showErrorMessage(`Directory not empty: ${picked.dir}`);
    return;
  }
  fs.mkdirSync(picked.dir, { recursive: true });
  runInTerminal(
    info,
    path.dirname(picked.dir),
    invokeCommand(info.cjpm, [
      "init",
      "--name",
      picked.name,
      "--path",
      quotePath(picked.dir),
      "--type=executable",
    ]),
  );
  const open = await vscode.window.showInformationMessage(
    `Creating ${picked.name}… Open folder when init finishes?`,
    "Open",
  );
  if (open === "Open") {
    setTimeout(() => {
      void vscode.commands.executeCommand("vscode.openFolder", vscode.Uri.file(picked.dir), true);
    }, 1500);
  }
}

async function formatActive(): Promise<void> {
  const info = await requireSdk();
  if (!info) {
    return;
  }
  const editor = vscode.window.activeTextEditor;
  if (!editor || editor.document.languageId !== "Cangjie") {
    void vscode.window.showWarningMessage("Open a .cj file to format");
    return;
  }
  await editor.document.save();
  const file = editor.document.uri.fsPath;
  const cwd = path.dirname(file);
  runInTerminal(info, cwd, invokeCommand(info.cjfmt, ["-f", quotePath(file)]));
  setTimeout(() => {
    void vscode.commands.executeCommand("workbench.action.files.revert");
  }, 800);
}

async function formatFolder(): Promise<void> {
  const info = await requireSdk();
  if (!info) {
    return;
  }
  const root = activeOrWorkspaceRoot();
  if (!root) {
    return;
  }
  const src = fs.existsSync(path.join(root, "src")) ? path.join(root, "src") : root;
  runInTerminal(info, root, invokeCommand(info.cjfmt, ["-d", quotePath(src)]));
}

async function restartLspCmd(): Promise<void> {
  const info = await requireSdk();
  if (!info) {
    return;
  }
  await restartLsp(extContext, info);
}

async function openPlayground(): Promise<void> {
  await openDemo("playground");
}

async function openDemo(id?: string): Promise<void> {
  const demoId =
    id ??
    (
      await vscode.window.showQuickPick(
        [
          { label: "Asian Charset", id: "asian_charset" },
          { label: "HTTP Server", id: "http_server" },
          { label: "Agent Lab", id: "agent_lab" },
          { label: "Playground", id: "playground" },
        ],
        { placeHolder: "Open commercial Cangjie demo" },
      )
    )?.id;
  if (!demoId) {
    return;
  }
  const entry = findDemo(demoId);
  const folder = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  if (!entry || !folder) {
    return;
  }
  const mainCj = path.join(folder, entry.relativeDir, "src", "main.cj");
  if (!fs.existsSync(mainCj)) {
    void vscode.window.showWarningMessage(`${entry.relativeDir}/src/main.cj not found`);
    return;
  }
  const doc = await vscode.workspace.openTextDocument(mainCj);
  await vscode.window.showTextDocument(doc);
}

async function runDemo(id?: string): Promise<void> {
  const info = await requireSdk();
  if (!info) {
    return;
  }
  const demoId =
    id ??
    (
      await vscode.window.showQuickPick(
        [
          { label: "Asian Charset", id: "asian_charset" },
          { label: "HTTP Server (binds :18080)", id: "http_server" },
          { label: "Agent Lab", id: "agent_lab" },
          { label: "Playground", id: "playground" },
        ],
        { placeHolder: "Build & run commercial demo" },
      )
    )?.id;
  if (!demoId) {
    return;
  }
  const entry = findDemo(demoId);
  const folder = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  if (!entry || !folder) {
    return;
  }
  const dir = path.join(folder, entry.relativeDir);
  if (!fs.existsSync(path.join(dir, "cjpm.toml"))) {
    void vscode.window.showErrorMessage(`Missing ${entry.relativeDir}/cjpm.toml`);
    return;
  }
  // Two steps: build must succeed before the demo runs.
  runInTerminal(info, dir, ["cjpm build", "cjpm run"]);
}

async function showWelcome(): Promise<void> {
  const md = [
    "# 仓颉编程语言\n\nhttps://cangjie-lang.cn/",
    "",
    "상용급 창제(Cangjie / 仓颉) Cursor 언어 확장 — `/Volumes/Untitled` 실재 소스 재현.",
    "",
    "## 바로 실행",
    "",
    "| Demo | 명령 |",
    "|------|------|",
    "| Asian Charset | `Cangjie: Run Commercial Demo` → asian_charset |",
    "| HTTP Server | `cjpm run` in `apps/http_server` → http://127.0.0.1:18080 |",
    "| Agent Lab | tau-style 루프 실재 실행 |",
    "| Playground | Hello / sum |",
    "",
    "## SDK",
    "",
    "기본 경로: `~/Projects/CJPLUK/sdk/cangjie-official-1.0.5/cangjie`",
    "",
    "Command Palette에서 `Cangjie:` 로 검색하세요.",
  ].join("\n");
  const doc = await vscode.workspace.openTextDocument({ content: md, language: "markdown" });
  await vscode.window.showTextDocument(doc, { preview: true });
}

async function showProvenance(): Promise<void> {
  const folder = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
  const catalog = folder ? path.join(folder, "PROVENANCE.md") : "";
  if (catalog && fs.existsSync(catalog)) {
    const doc = await vscode.workspace.openTextDocument(catalog);
    await vscode.window.showTextDocument(doc);
    return;
  }
  void vscode.window.showInformationMessage("PROVENANCE.md not found in workspace root");
}
