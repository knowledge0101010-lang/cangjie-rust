/**
 * Grey-ops recon: passive probes of public Cangjie hubs.
 * No auth bypass, no exploit — HTTP GET + HTML scrape only.
 */
import * as https from "https";
import * as http from "http";

export const HUBS = {
  download: "https://cangjie-lang.cn/download",
  lts: "https://cangjie-lang.cn/download/1.0.5",
  sts: "https://cangjie-lang.cn/download/1.1.3",
  pkg: "https://pkg.cangjie-lang.cn/index",
  docs: "https://cangjie-lang.cn/docs",
  gitcode: "https://gitcode.com/Cangjie",
  marketplace:
    "https://marketplace.visualstudio.com/items?itemName=IDE-Innovation-Lab.cangjie",
  nightly: "https://gitcode.com/Cangjie/nightly_build",
  tools: "https://gitcode.com/Cangjie/cangjie_tools",
  vscodePluginDocs: "https://gitcode.com/Cangjie/vscode_cangjie",
} as const;

export interface ProbeResult {
  url: string;
  ok: boolean;
  status?: number;
  title?: string;
  ms: number;
  error?: string;
  hints: string[];
}

const UA =
  "CangjieCursorRecon/1.0 (+https://cangjie-lang.cn/; grey-ops passive probe)";

function fetchText(url: string, timeoutMs = 12000): Promise<{ status: number; body: string }> {
  return new Promise((resolve, reject) => {
    const lib = url.startsWith("https") ? https : http;
    const req = lib.get(
      url,
      {
        headers: {
          "User-Agent": UA,
          Accept: "text/html,application/xhtml+xml,*/*",
        },
        timeout: timeoutMs,
      },
      (res) => {
        const status = res.statusCode ?? 0;
        // follow one redirect
        if (status >= 300 && status < 400 && res.headers.location) {
          const next = new URL(res.headers.location, url).toString();
          res.resume();
          fetchText(next, timeoutMs).then(resolve, reject);
          return;
        }
        const chunks: Buffer[] = [];
        res.on("data", (c) => chunks.push(Buffer.isBuffer(c) ? c : Buffer.from(c)));
        res.on("end", () => {
          resolve({ status, body: Buffer.concat(chunks).toString("utf8") });
        });
      },
    );
    req.on("error", reject);
    req.on("timeout", () => {
      req.destroy();
      reject(new Error("timeout"));
    });
  });
}

function extractTitle(html: string): string | undefined {
  const m = html.match(/<title[^>]*>([^<]+)<\/title>/i);
  return m?.[1]?.trim();
}

function extractHints(html: string, url: string): string[] {
  const hints = new Set<string>();
  const hrefs = [...html.matchAll(/href="([^"]+)"/gi)].map((m) => m[1]);
  for (const h of hrefs) {
    const low = h.toLowerCase();
    if (/\/download\/\d+\.\d+\.\d+/.test(h)) {
      hints.add(`channel:${h}`);
    }
    if (low.includes("marketplace") || low.includes("ide-innovation-lab")) {
      hints.add("vscode-plugin:marketplace");
    }
    if (low.includes("nightly")) {
      hints.add("nightly");
    }
    if (low.includes("pkg.cangjie-lang.cn")) {
      hints.add("registry:pkg");
    }
    if (low.includes("docs.cangjie-lang.cn") || low.includes("cj-docs")) {
      hints.add("docs-host");
    }
    if (low.includes("gitcode.com/cangjie")) {
      hints.add(`gitcode:${h.split("gitcode.com/")[1] ?? h}`);
    }
  }
  // version numbers on download page body
  if (url.includes("/download")) {
    for (const m of html.matchAll(/\b(1\.\d+\.\d+)\b/g)) {
      hints.add(`version:${m[1]}`);
    }
  }
  return [...hints].slice(0, 40);
}

export async function probeUrl(url: string): Promise<ProbeResult> {
  const t0 = Date.now();
  try {
    const { status, body } = await fetchText(url);
    const ok = status >= 200 && status < 400;
    return {
      url,
      ok,
      status,
      title: extractTitle(body),
      ms: Date.now() - t0,
      hints: ok ? extractHints(body, url) : [],
    };
  } catch (err) {
    return {
      url,
      ok: false,
      ms: Date.now() - t0,
      error: String(err),
      hints: [],
    };
  }
}

export async function reconOfficialHubs(): Promise<ProbeResult[]> {
  const targets = [
    HUBS.download,
    HUBS.lts,
    HUBS.sts,
    HUBS.pkg,
    HUBS.docs,
    HUBS.gitcode,
  ];
  const out: ProbeResult[] = [];
  // sequential to stay polite (grey, not DDoS)
  for (const url of targets) {
    out.push(await probeUrl(url));
  }
  return out;
}

export function formatReconReport(results: ProbeResult[]): string {
  const lines: string[] = [
    "# Cangjie Grey Recon — Official Hubs",
    "",
    `_Passive GET · ${new Date().toISOString()}_`,
    "",
    "| Hub | Status | ms | Title |",
    "|-----|--------|----|-------|",
  ];
  for (const r of results) {
    const st = r.ok ? String(r.status ?? "ok") : `FAIL ${r.error ?? r.status ?? ""}`;
    const title = (r.title ?? "").replace(/\|/g, "/").slice(0, 60);
    lines.push(`| \`${r.url}\` | ${st} | ${r.ms} | ${title} |`);
  }
  lines.push("", "## Extracted hints", "");
  for (const r of results) {
    if (!r.hints.length) {
      continue;
    }
    lines.push(`### ${r.url}`);
    for (const h of r.hints) {
      lines.push(`- \`${h}\``);
    }
    lines.push("");
  }
  lines.push("## Fixed bookmarks", "");
  for (const [k, v] of Object.entries(HUBS)) {
    lines.push(`- **${k}**: ${v}`);
  }
  lines.push(
    "",
    "## Notes",
    "",
    "- LTS path pinned from live site: `/download/1.0.5`",
    "- STS path pinned from live site: `/download/1.1.3`",
    "- Official VS Code plugin: `IDE-Innovation-Lab.cangjie`",
    "- OpenCJ / cursor-cjplugin on Open VSX are **not** official (see prior RE).",
  );
  return lines.join("\n");
}
