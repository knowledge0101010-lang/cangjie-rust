package vsix_security

/**
 * Open VSX / local VSIX security scanner (pure Cangjie + curl/unzip/shasum).
 * Default presets: cangjie/cursor-cjplugin, OpenCJ/cangjie
 *
 * Usage:
 *   cjpm run -- --preset
 *   cjpm run -- namespace/name
 *   cjpm run -- /path/to/file.vsix
 *   cjpm run -- --local /path/to/file.vsix --fail-critical
 */

import std.collection.*
import std.env.*
import std.fs.*
import std.process.*

enum Severity {
    | Critical
    | High
    | Medium
    | Info
}

func severityLabel(s: Severity): String {
    match (s) {
        case Critical => "critical"
        case High => "high"
        case Medium => "medium"
        case Info => "info"
    }
}

func severityRank(s: Severity): Int64 {
    match (s) {
        case Critical => 4
        case High => 3
        case Medium => 2
        case Info => 1
    }
}

struct Finding {
    let severity: Severity
    let rule: String
    let detail: String

    public init(severity: Severity, rule: String, detail: String) {
        this.severity = severity
        this.rule = rule
        this.detail = detail
    }
}

struct ScanTarget {
    let id: String
    let namespace: String
    let name: String
    let localVsix: String
    let isRemote: Bool

    public init(id: String, namespace: String, name: String, localVsix: String, isRemote: Bool) {
        this.id = id
        this.namespace = namespace
        this.name = name
        this.localVsix = localVsix
        this.isRemote = isRemote
    }
}

func bytesToString(bs: Array<Byte>): String {
    String.fromUtf8(bs)
}

func isAsciiSpaceByte(c: UInt8): Bool {
    c == 32 || c == 9 || c == 10 || c == 13
}

func trimAscii(s: String): String {
    var start: Int64 = 0
    var end: Int64 = s.size
    while (start < end) {
        if (isAsciiSpaceByte(s[start])) {
            start = start + 1
        } else {
            break
        }
    }
    while (end > start) {
        if (isAsciiSpaceByte(s[end - 1])) {
            end = end - 1
        } else {
            break
        }
    }
    if (start == 0 && end == s.size) {
        return s
    }
    s[start..end]
}

func countSubstring(hay: String, needle: String): Int64 {
    if (needle.size == 0 || hay.size < needle.size) {
        return 0
    }
    var count: Int64 = 0
    var i: Int64 = 0
    let limit = hay.size - needle.size
    while (i <= limit) {
        if (hay[i..(i + needle.size)] == needle) {
            count = count + 1
            i = i + needle.size
        } else {
            i = i + 1
        }
    }
    count
}

func endsWith(s: String, suffix: String): Bool {
    if (suffix.size > s.size) {
        return false
    }
    s[(s.size - suffix.size)..s.size] == suffix
}

func startsWith(s: String, prefix: String): Bool {
    if (prefix.size > s.size) {
        return false
    }
    s[0..prefix.size] == prefix
}

func runOut(cmd: String, args: Array<String>): (Int64, String, String) {
    let (code, out, err) = executeWithOutput(cmd, args)
    (code, bytesToString(out), bytesToString(err))
}

func runOk(cmd: String, args: Array<String>): Bool {
    let code = execute(cmd, args)
    code == 0
}

func bytesToAsciiSafe(bs: Array<Byte>): String {
    var out = ""
    for (b in bs) {
        if (b == 9 || b == 10 || b == 13) {
            out = out + "\n"
        } else if (b >= 32 && b < 127) {
            out = out + "${Rune(UInt32(b))}"
        } else {
            out = out + " "
        }
    }
    out
}

func readTextFile(path: String): String {
    bytesToString(File.readFrom(Path(path)))
}

func readScanText(path: String): String {
    bytesToAsciiSafe(File.readFrom(Path(path)))
}

func writeTextFile(path: String, content: String): Unit {
    File.writeTo(Path(path), content.toArray())
}

func ensureDir(path: String): Unit {
    if (!exists(Path(path))) {
        Directory.create(Path(path), recursive: true)
    }
}

func sha256File(path: String): String {
    let (code, out, err) = runOut("shasum", ["-a", "256", path])
    if (code != 0) {
        println("shasum failed: ${err}")
        return ""
    }
    let parts = trimAscii(out).split(" ")
    if (parts.size == 0) {
        return ""
    }
    trimAscii(parts[0])
}

func downloadUrl(url: String, dest: String): Bool {
    println("↓ ${url}")
    runOk("curl", ["-fsSL", "-A", "Cangjie-VSIX-Security/1.0", "-o", dest, url])
}

func unzipTo(vsix: String, dest: String): Bool {
    ensureDir(dest)
    runOk("unzip", ["-oq", vsix, "-d", dest])
}

func jsonBoolField(json: String, key: String): ?Bool {
    let trueNeedle = "\"${key}\":true"
    let falseNeedle = "\"${key}\":false"
    let trueSp = "\"${key}\": true"
    let falseSp = "\"${key}\": false"
    if (json.contains(trueNeedle) || json.contains(trueSp)) {
        return Some(true)
    }
    if (json.contains(falseNeedle) || json.contains(falseSp)) {
        return Some(false)
    }
    None
}

func jsonStringField(json: String, key: String): String {
    let needles = ["\"${key}\":\"", "\"${key}\": \""]
    for (needle in needles) {
        let idx = json.indexOf(needle)
        match (idx) {
            case Some(i) =>
                let start = i + needle.size
                var end = start
                while (end < json.size && json[end] != 34) {
                    if (json[end] == 92 && end + 1 < json.size) {
                        end = end + 2
                    } else {
                        end = end + 1
                    }
                }
                if (end > start && end <= json.size) {
                    return json[start..end]
                }
            case None => ()
        }
    }
    ""
}

func collectFiles(root: String, out: ArrayList<String>): Unit {
    if (!exists(Path(root))) {
        return
    }
    Directory.walk(Path(root), { info =>
        let p = info.path.toString()
        if (info.isDirectory()) {
            collectFiles(p, out)
        } else if (info.isRegular()) {
            out.add(p)
        }
        true
    })
}

func isJsLike(path: String): Bool {
    endsWith(path, ".js") || endsWith(path, ".mjs") || endsWith(path, ".cjs") || endsWith(path, ".ts")
}

func isNativeBinary(path: String): Bool {
    let lower = path
    endsWith(lower, ".exe") ||
        endsWith(lower, ".dll") ||
        endsWith(lower, ".so") ||
        endsWith(lower, ".dylib") ||
        endsWith(lower, ".node") ||
        endsWith(lower, ".wasm") ||
        lower.contains("dap_server")
}

func fileMagic(path: String): String {
    let (code, out, _) = runOut("file", ["-b", path])
    if (code != 0) {
        return "unknown"
    }
    trimAscii(out)
}

func escapeJson(s: String): String {
    var out = ""
    for (ch in s.runes()) {
        if (ch == r'"') {
            out = out + "\\\""
        } else if (ch == r'\\') {
            out = out + "\\\\"
        } else if (ch == r'\n') {
            out = out + "\\n"
        } else if (ch == r'\r') {
            out = out + "\\r"
        } else if (ch == r'\t') {
            out = out + "\\t"
        } else {
            out = out + "${ch}"
        }
    }
    out
}

func maxSeverity(findings: ArrayList<Finding>): Severity {
    var best = Severity.Info
    for (f in findings) {
        if (severityRank(f.severity) > severityRank(best)) {
            best = f.severity
        }
    }
    best
}

func countBySeverity(findings: ArrayList<Finding>, s: Severity): Int64 {
    var n: Int64 = 0
    let want = severityRank(s)
    for (f in findings) {
        if (severityRank(f.severity) == want) {
            n = n + 1
        }
    }
    n
}

func analyzeManifest(pkgJson: String, findings: ArrayList<Finding>): (String, String) {
    let display = jsonStringField(pkgJson, "displayName")
    let version = jsonStringField(pkgJson, "version")
    let publisher = jsonStringField(pkgJson, "publisher")
    let entryMain = jsonStringField(pkgJson, "main")

    if (pkgJson.contains("\"onStartupFinished\"")) {
        findings.add(Finding(
            Severity.High,
            "activation.onStartupFinished",
            "Activates at IDE startup (broad attack surface)."
        ))
    }

    if (pkgJson.contains("\"latest\"") && pkgJson.contains("dependencies")) {
        findings.add(Finding(
            Severity.High,
            "deps.unpinned_latest",
            "package.json dependencies use floating \"latest\" (supply-chain risk)."
        ))
    }

    if (publisher.size > 0 && publisher != "Huawei" && publisher != "OpenCangjie" &&
        !publisher.contains("huawei") && !publisher.contains("Huawei")) {
        findings.add(Finding(
            Severity.Medium,
            "trust.unofficial_publisher",
            "Publisher '${publisher}' is not Huawei official Cangjie publisher."
        ))
    }

    if (entryMain.size == 0) {
        findings.add(Finding(Severity.Info, "manifest.no_main", "No main entry in package.json"))
    }

    (display, version)
}

func analyzeRegistryMeta(metaJson: String, findings: ArrayList<Finding>): Unit {
    match (jsonBoolField(metaJson, "verified")) {
        case Some(v) =>
            if (!v) {
                findings.add(Finding(
                    Severity.Medium,
                    "trust.unverified",
                    "Open VSX verified=false"
                ))
            }
        case None =>
            findings.add(Finding(Severity.Info, "trust.verified_unknown", "verified field missing"))
    }
    match (jsonBoolField(metaJson, "unrelatedPublisher")) {
        case Some(v) =>
            if (v) {
                findings.add(Finding(
                    Severity.High,
                    "trust.unrelated_publisher",
                    "Open VSX unrelatedPublisher=true (namespace not owned by publisher)."
                ))
            }
        case None => ()
    }
}

func relUnderExtension(path: String): String {
    let marker = "/extension/"
    let idx = path.indexOf(marker)
    match (idx) {
        case Some(i) => path[(i + marker.size)..path.size]
        case None => path
    }
}

func analyzeJsContent(path: String, content: String, findings: ArrayList<Finding>): Unit {
    let rel = relUnderExtension(path)
    if (content.contains("eval(") || content.contains("new Function(")) {
        findings.add(Finding(
            Severity.Critical,
            "code.eval",
            "Dynamic eval/Function in ${rel}"
        ))
    }
    if (content.contains("mcp.json")) {
        findings.add(Finding(
            Severity.Critical,
            "code.mcp_json_write",
            "References mcp.json (possible Cursor MCP config mutation) in ${rel}"
        ))
    }
    if (content.contains(".cursorrules") || content.contains("cursorrules")) {
        findings.add(Finding(
            Severity.High,
            "code.cursorrules_write",
            "References .cursorrules (workspace rule injection) in ${rel}"
        ))
    }
    if (content.contains("npx") && content.contains("-y")) {
        findings.add(Finding(
            Severity.High,
            "code.npx_yes",
            "Uses npx -y (auto-install latest package) in ${rel}"
        ))
    }
    if (content.contains("child_process") || content.contains("execSync") || content.contains("execFile")) {
        let shellHits = countSubstring(content, "/bin/sh") +
            countSubstring(content, "/bin/bash") +
            countSubstring(content, "powershell") +
            countSubstring(content, "cmd.exe")
        if (shellHits > 0) {
            findings.add(Finding(
                Severity.Medium,
                "code.child_process_shell",
                "child_process + shell markers (${shellHits}) in ${rel}"
            ))
        } else {
            findings.add(Finding(
                Severity.Info,
                "code.child_process",
                "child_process usage in ${rel} (expected for IDE tooling; review paths)."
            ))
        }
    }
    if (content.contains("kill -9")) {
        findings.add(Finding(
            Severity.Medium,
            "code.kill_process",
            "Force-kill process pattern in ${rel}"
        ))
    }
}

func scanUnpacked(root: String, findings: ArrayList<Finding>): (Int64, Int64, Int64) {
    let files = ArrayList<String>()
    collectFiles(root, files)
    var jsCount: Int64 = 0
    var nativeCount: Int64 = 0
    var nmCount: Int64 = 0

    for (p in files) {
        if (p.contains("/node_modules/") || p.contains("\\node_modules\\")) {
            nmCount = nmCount + 1
        }
        if (isNativeBinary(p)) {
            nativeCount = nativeCount + 1
            let magic = fileMagic(p)
            let rel = relUnderExtension(p)
            findings.add(Finding(
                Severity.Medium,
                "native.binary",
                "Native/binary asset: ${rel} (${magic})"
            ))
        }
        if (isJsLike(p) && !p.contains("/node_modules/") && !p.contains("\\node_modules\\")) {
            jsCount = jsCount + 1
            // Cap huge minified files: still scan but catch may fail on huge read — OK for VSIX sizes
            try {
                let content = readScanText(p)
                analyzeJsContent(p, content, findings)
            } catch (e: Exception) {
                findings.add(Finding(Severity.Info, "scan.read_fail", "Could not read ${p}: ${e}"))
            }
        }
    }

    if (nmCount > 500) {
        findings.add(Finding(
            Severity.Medium,
            "bundle.large_node_modules",
            "Bundled node_modules file count ≈ ${nmCount} (large attack surface / unused deps risk)."
        ))
    } else if (nmCount > 0) {
        findings.add(Finding(
            Severity.Info,
            "bundle.node_modules",
            "Bundled node_modules files: ${nmCount}"
        ))
    }

    (jsCount, nativeCount, nmCount)
}

func renderMarkdown(
    target: ScanTarget,
    version: String,
    display: String,
    expectedHash: String,
    actualHash: String,
    hashOk: Bool,
    findings: ArrayList<Finding>,
    jsCount: Int64,
    nativeCount: Int64,
    nmCount: Int64
): String {
    let worst = maxSeverity(findings)
    var md = "# VSIX Security Report: ${target.id}\n\n"
    md = md + "- scanned: 2026-07-22\n"
    md = md + "- displayName: ${display}\n"
    md = md + "- version: ${version}\n"
    md = md + "- remote: ${target.isRemote}\n"
    md = md + "- overall: **${severityLabel(worst)}**\n"
    md = md + "- sha256 expected: `${expectedHash}`\n"
    md = md + "- sha256 actual:   `${actualHash}`\n"
    md = md + "- sha256 match: ${hashOk}\n"
    md = md + "- js_files(scanned): ${jsCount}\n"
    md = md + "- native_binaries: ${nativeCount}\n"
    md = md + "- node_modules_files: ${nmCount}\n\n"
    md = md + "## Findings\n\n"
    md = md + "| Severity | Rule | Detail |\n"
    md = md + "|----------|------|--------|\n"
    for (f in findings) {
        md = md + "| ${severityLabel(f.severity)} | `${f.rule}` | ${f.detail} |\n"
    }
    md = md + "\n## Policy\n\n"
    md = md + "- critical findings => fail-closed for install/package scripts\n"
    md = md + "- Open VSX Cangjie listings are **not** Huawei official unless verified publisher\n"
    md
}

func renderJson(
    target: ScanTarget,
    version: String,
    display: String,
    expectedHash: String,
    actualHash: String,
    hashOk: Bool,
    findings: ArrayList<Finding>,
    jsCount: Int64,
    nativeCount: Int64,
    nmCount: Int64
): String {
    let worst = maxSeverity(findings)
    var json = "{"
    json = json + "\"id\":\"${escapeJson(target.id)}\","
    json = json + "\"displayName\":\"${escapeJson(display)}\","
    json = json + "\"version\":\"${escapeJson(version)}\","
    json = json + "\"overall\":\"${severityLabel(worst)}\","
    json = json + "\"sha256Expected\":\"${escapeJson(expectedHash)}\","
    json = json + "\"sha256Actual\":\"${escapeJson(actualHash)}\","
    json = json + "\"sha256Match\":${hashOk},"
    json = json + "\"jsFiles\":${jsCount},"
    json = json + "\"nativeBinaries\":${nativeCount},"
    json = json + "\"nodeModulesFiles\":${nmCount},"
    json = json + "\"counts\":{"
    json = json + "\"critical\":${countBySeverity(findings, Severity.Critical)},"
    json = json + "\"high\":${countBySeverity(findings, Severity.High)},"
    json = json + "\"medium\":${countBySeverity(findings, Severity.Medium)},"
    json = json + "\"info\":${countBySeverity(findings, Severity.Info)}"
    json = json + "},"
    json = json + "\"findings\":["
    var first = true
    for (f in findings) {
        if (!first) {
            json = json + ","
        }
        first = false
        json = json + "{"
        json = json + "\"severity\":\"${severityLabel(f.severity)}\","
        json = json + "\"rule\":\"${escapeJson(f.rule)}\","
        json = json + "\"detail\":\"${escapeJson(f.detail)}\""
        json = json + "}"
    }
    json = json + "]}"
    json
}

func printSummary(target: ScanTarget, findings: ArrayList<Finding>, hashOk: Bool): Unit {
    let worst = maxSeverity(findings)
    println("==== ${target.id} ====")
    println("overall=${severityLabel(worst)} hashOk=${hashOk}")
    println(
        "critical=${countBySeverity(findings, Severity.Critical)} " +
            "high=${countBySeverity(findings, Severity.High)} " +
            "medium=${countBySeverity(findings, Severity.Medium)} " +
            "info=${countBySeverity(findings, Severity.Info)}"
    )
    for (f in findings) {
        println("  [${severityLabel(f.severity)}] ${f.rule}: ${f.detail}")
    }
}

func scanLocalVsix(
    target: ScanTarget,
    workRoot: String,
    reportsDir: String,
    metaJson: String
): Severity {
    let findings = ArrayList<Finding>()
    let vsixPath = target.localVsix
    if (!exists(Path(vsixPath))) {
        findings.add(Finding(Severity.Critical, "io.missing_vsix", "VSIX not found: ${vsixPath}"))
        printSummary(target, findings, false)
        return Severity.Critical
    }

    let actual = sha256File(vsixPath)
    var expected = ""
    var hashOk = true

    if (metaJson.size > 0) {
        analyzeRegistryMeta(metaJson, findings)
    }

    let unpackDir = "${workRoot}/unpack_${target.id.replace("/", "_")}"
    if (exists(Path(unpackDir))) {
        remove(Path(unpackDir), recursive: true)
    }
    if (!unzipTo(vsixPath, unpackDir)) {
        findings.add(Finding(Severity.Critical, "io.unzip_failed", "Failed to unzip ${vsixPath}"))
        printSummary(target, findings, false)
        return Severity.Critical
    }

    let pkgPath = "${unpackDir}/extension/package.json"
    var display = ""
    var version = "unknown"
    if (exists(Path(pkgPath))) {
        let pkg = readTextFile(pkgPath)
        let pair = analyzeManifest(pkg, findings)
        display = pair[0]
        version = pair[1]
    } else {
        findings.add(Finding(Severity.High, "manifest.missing", "extension/package.json missing"))
    }

    // Optional local .sha256 sibling
    let shaSibling = "${vsixPath}.sha256"
    if (exists(Path(shaSibling))) {
        expected = trimAscii(readTextFile(shaSibling).split(" ")[0].split("\n")[0])
        hashOk = expected.size > 0 && expected == actual
        if (!hashOk) {
            findings.add(Finding(
                Severity.Critical,
                "integrity.sha256_mismatch",
                "SHA256 mismatch expected=${expected} actual=${actual}"
            ))
        } else {
            findings.add(Finding(Severity.Info, "integrity.sha256_ok", "SHA256 matches sibling file"))
        }
    } else if (expected.size == 0) {
        findings.add(Finding(Severity.Info, "integrity.sha256_local", "SHA256=${actual} (no registry hash)"))
    }

    let stats = scanUnpacked("${unpackDir}/extension", findings)
    let jsCount = stats[0]
    let nativeCount = stats[1]
    let nmCount = stats[2]

    ensureDir(reportsDir)
    let safeId = target.id.replace("/", "_")
    let mdPath = "${reportsDir}/${safeId}-${version}.md"
    let jsonPath = "${reportsDir}/${safeId}-${version}.json"
    writeTextFile(
        mdPath,
        renderMarkdown(target, version, display, expected, actual, hashOk, findings, jsCount, nativeCount, nmCount)
    )
    writeTextFile(
        jsonPath,
        renderJson(target, version, display, expected, actual, hashOk, findings, jsCount, nativeCount, nmCount)
    )
    println("report: ${mdPath}")
    printSummary(target, findings, hashOk)
    maxSeverity(findings)
}

func fetchOpenVsx(namespace: String, name: String, workRoot: String): (String, String, String) {
    // returns (vsixPath, metaJson, expectedSha)
    let metaUrl = "https://open-vsx.org/api/${namespace}/${name}"
    let metaPath = "${workRoot}/meta_${namespace}_${name}.json"
    if (!downloadUrl(metaUrl, metaPath)) {
        println("Failed to fetch metadata ${metaUrl}")
        return ("", "", "")
    }
    let meta = readTextFile(metaPath)
    let version = jsonStringField(meta, "version")
    if (version.size == 0) {
        println("No version in Open VSX metadata")
        return ("", meta, "")
    }
    // Prefer files.download from known pattern
    let vsixName = "${namespace}.${name}-${version}.vsix"
    let downloadUrlStr = "https://open-vsx.org/api/${namespace}/${name}/${version}/file/${vsixName}"
    // OpenCJ uses OpenCJ.cangjie-0.3.0.vsix; cangjie uses cangjie.cursor-cjplugin-0.0.5.vsix
    // Try to extract from "download":"..."
    var finalUrl = downloadUrlStr
    let dlField = jsonStringField(meta, "download")
    if (startsWith(dlField, "http")) {
        finalUrl = dlField
    } else {
        // nested files.download often appears as "download":"https://..."
        let marker = "\"download\":\""
        let idx = meta.indexOf(marker)
        match (idx) {
            case Some(i) =>
                let start = i + marker.size
                var end = start
                while (end < meta.size && meta[end] != 34) {
                    end = end + 1
                }
                if (end > start) {
                    finalUrl = meta[start..end]
                }
            case None => ()
        }
    }

    let vsixPath = "${workRoot}/${namespace}.${name}-${version}.vsix"
    if (!downloadUrl(finalUrl, vsixPath)) {
        println("Failed to download ${finalUrl}")
        return ("", meta, "")
    }

    var expected = ""
    let shaUrlMarker = "\"sha256\":\""
    let sidx = meta.indexOf(shaUrlMarker)
    match (sidx) {
        case Some(i) =>
            let start = i + shaUrlMarker.size
            var end = start
            while (end < meta.size && meta[end] != 34) {
                end = end + 1
            }
            if (end > start) {
                let shaUrl = meta[start..end]
                if (startsWith(shaUrl, "http")) {
                    let shaPath = "${vsixPath}.sha256"
                    if (downloadUrl(shaUrl, shaPath)) {
                        expected = trimAscii(readTextFile(shaPath).split(" ")[0].split("\n")[0])
                        writeTextFile(shaPath, expected)
                    }
                }
            }
        case None => ()
    }

    let actual = sha256File(vsixPath)
    if (expected.size > 0 && expected != actual) {
        println("CRITICAL: registry SHA256 mismatch for ${namespace}/${name}")
    } else if (expected.size > 0) {
        println("SHA256 OK for ${namespace}/${name}")
    }
    (vsixPath, meta, expected)
}

func defaultPresets(): ArrayList<ScanTarget> {
    let list = ArrayList<ScanTarget>()
    list.add(ScanTarget("cangjie/cursor-cjplugin", "cangjie", "cursor-cjplugin", "", true))
    list.add(ScanTarget("OpenCJ/cangjie", "OpenCJ", "cangjie", "", true))
    list
}

func expandArgTokens(raw: Array<String>): ArrayList<String> {
    let out = ArrayList<String>()
    for (a in raw) {
        if (a.contains(" ") && startsWith(a, "-")) {
            let parts = a.split(" ")
            for (p in parts) {
                let t = trimAscii(p)
                if (t.size > 0) {
                    out.add(t)
                }
            }
        } else {
            out.add(a)
        }
    }
    out
}

func parseArgs(args: Array<String>): (ArrayList<ScanTarget>, Bool, Bool) {
    let targets = ArrayList<ScanTarget>()
    var failCritical = false
    var wantPreset = false
    let tokens = expandArgTokens(args)
    var i: Int64 = 0
    while (i < tokens.size) {
        let a = tokens[i]
        if (a == "--preset" || a == "-p") {
            wantPreset = true
        } else if (a == "--fail-critical") {
            failCritical = true
        } else if (a == "--local" && i + 1 < tokens.size) {
            i = i + 1
            let path = tokens[i]
            let id = "local/${Path(path).fileName}"
            targets.add(ScanTarget(id, "local", Path(path).fileName, path, false))
        } else if (endsWith(a, ".vsix")) {
            let id = "local/${Path(a).fileName}"
            targets.add(ScanTarget(id, "local", Path(a).fileName, a, false))
        } else if (a.contains("/") && !startsWith(a, "-")) {
            let parts = a.split("/")
            if (parts.size >= 2) {
                targets.add(ScanTarget(a, parts[0], parts[1], "", true))
            }
        } else if (a == "--help" || a == "-h") {
            println("vsix_security — Open VSX / local VSIX scanner")
            println("  --preset                 scan cangjie/cursor-cjplugin + OpenCJ/cangjie")
            println("  namespace/name            scan one Open VSX extension")
            println("  --local path.vsix        scan a local VSIX")
            println("  path.vsix                scan a local VSIX")
            println("  --fail-critical          exit 2 if any critical finding")
        }
        i = i + 1
    }
    if (wantPreset || targets.size == 0) {
        for (t in defaultPresets()) {
            targets.add(t)
        }
    }
    (targets, failCritical, wantPreset)
}

main(args: Array<String>): Int64 {
    println("仓颉 VSIX Security Scanner 1.0.0")
    let cwd = getWorkingDirectory().toString()
    let workRoot = "${cwd}/.scan_work"
    let reportsDir = "${cwd}/reports"
    ensureDir(workRoot)
    ensureDir(reportsDir)

    let parsed = parseArgs(args)
    let targets = parsed[0]
    let failCritical = parsed[1]

    var worstOverall = Severity.Info
    var anyCritical = false

    for (t in targets) {
        var target = t
        var meta = ""
        if (t.isRemote) {
            let fetched = fetchOpenVsx(t.namespace, t.name, workRoot)
            let vsixPath = fetched[0]
            meta = fetched[1]
            let expected = fetched[2]
            if (vsixPath.size == 0) {
                println("Skip ${t.id}: download failed")
                anyCritical = true
                continue
            }
            if (expected.size > 0) {
                writeTextFile("${vsixPath}.sha256", expected)
            }
            target = ScanTarget(t.id, t.namespace, t.name, vsixPath, true)
        }
        let sev = scanLocalVsix(target, workRoot, reportsDir, meta)
        if (severityRank(sev) > severityRank(worstOverall)) {
            worstOverall = sev
        }
        if (severityRank(sev) == severityRank(Severity.Critical)) {
            anyCritical = true
        }
    }

    println("DONE overall=${severityLabel(worstOverall)}")
    if (failCritical && anyCritical) {
        return 2
    }
    0
}
