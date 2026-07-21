import * as fs from "fs";
import * as path from "path";
import * as vscode from "vscode";

export interface DemoEntry {
  id: string;
  label: string;
  description: string;
  relativeDir: string;
}

export const COMMERCIAL_DEMOS: DemoEntry[] = [
  {
    id: "asian_charset",
    label: "Asian Charset",
    description: "범아시아 문자 체계 enum/match — magic_build 상용 재현",
    relativeDir: "apps/asian_charset",
  },
  {
    id: "http_server",
    label: "HTTP Server",
    description: "순수 창제 HTTP/1.1 — tau-pangu 포트",
    relativeDir: "apps/http_server",
  },
  {
    id: "agent_lab",
    label: "Agent Lab",
    description: "Tau 에이전트 루프 — FakeProvider 실재 데모",
    relativeDir: "apps/agent_lab",
  },
  {
    id: "playground",
    label: "Playground",
    description: "Hello / sum 샘플",
    relativeDir: "playground",
  },
];

export class DemoTreeProvider implements vscode.TreeDataProvider<DemoEntry> {
  private readonly _onDidChange = new vscode.EventEmitter<DemoEntry | undefined>();
  readonly onDidChangeTreeData = this._onDidChange.event;

  constructor(private readonly workspaceRoot: string | undefined) {}

  refresh(): void {
    this._onDidChange.fire(undefined);
  }

  getTreeItem(element: DemoEntry): vscode.TreeItem {
    const item = new vscode.TreeItem(element.label, vscode.TreeItemCollapsibleState.None);
    item.description = element.id;
    item.tooltip = element.description;
    item.iconPath = new vscode.ThemeIcon("symbol-class");
    item.command = {
      command: "cangjieCursor.openDemo",
      title: "Open Demo",
      arguments: [element.id],
    };
    const dir = this.resolveDir(element);
    if (!dir || !fs.existsSync(path.join(dir, "cjpm.toml"))) {
      item.iconPath = new vscode.ThemeIcon("warning");
      item.description = "missing";
    }
    return item;
  }

  getChildren(): DemoEntry[] {
    return COMMERCIAL_DEMOS;
  }

  resolveDir(entry: DemoEntry): string | undefined {
    if (!this.workspaceRoot) {
      return undefined;
    }
    return path.join(this.workspaceRoot, entry.relativeDir);
  }
}

export function findDemo(id: string): DemoEntry | undefined {
  return COMMERCIAL_DEMOS.find((d) => d.id === id);
}
