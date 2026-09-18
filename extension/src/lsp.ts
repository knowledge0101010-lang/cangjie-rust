import * as fs from "fs";
import * as vscode from "vscode";
import {
  LanguageClient,
  LanguageClientOptions,
  ServerOptions,
} from "vscode-languageclient/node";
import { SdkInfo, buildSdkEnv } from "./sdk";

let client: LanguageClient | undefined;

export async function startLsp(
  context: vscode.ExtensionContext,
  info: SdkInfo,
): Promise<void> {
  const enabled = vscode.workspace
    .getConfiguration("cangjieCursor")
    .get<boolean>("enableLsp", true);
  if (!enabled) {
    return;
  }
  if (!fs.existsSync(info.lspServer)) {
    void vscode.window.showWarningMessage(
      `Cangjie LSPServer not found at ${info.lspServer}`,
    );
    return;
  }

  await stopLsp();

  // LSPServer speaks stdio by default (ark::StdioTransport).
  const serverOptions: ServerOptions = {
    command: info.lspServer,
    args: [],
    options: {
      env: buildSdkEnv(info),
      cwd: vscode.workspace.workspaceFolders?.[0]?.uri.fsPath,
    },
  };

  const clientOptions: LanguageClientOptions = {
    documentSelector: [
      { scheme: "file", language: "Cangjie" },
      { scheme: "untitled", language: "Cangjie" },
    ],
    synchronize: {
      fileEvents: vscode.workspace.createFileSystemWatcher("**/{*.cj,cjpm.toml}"),
    },
    outputChannelName: "Cangjie Language Server",
  };

  client = new LanguageClient(
    "cangjieCursorLsp",
    "Cangjie Language Server",
    serverOptions,
    clientOptions,
  );

  context.subscriptions.push({ dispose: () => void stopLsp() });
  await client.start();
}

export async function stopLsp(): Promise<void> {
  if (!client) {
    return;
  }
  try {
    await client.stop();
  } finally {
    client = undefined;
  }
}

export async function restartLsp(
  context: vscode.ExtensionContext,
  info: SdkInfo,
): Promise<void> {
  await stopLsp();
  await startLsp(context, info);
  void vscode.window.showInformationMessage("Cangjie LSP restarted");
}
