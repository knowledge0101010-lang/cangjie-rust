package hwsearchcj

/*
 * hwsearchcj — local Huawei environment scan (original implementation).
 *
 * Reports installed Huawei-ecosystem software under the standard program
 * directories and Huawei-ish project folders under the user's home.
 * Read-only: it only lists directory names, never touches contents.
 */
import std.fs.*
import std.env.*
import std.collection.*

/* Lowercase conversion for ASCII letters only. */
func toLowerAscii(s: String): String {
    let out = ArrayList<Byte>()
    for (b in s) {
        if (b >= 65 && b <= 90) {
            out.add(b + 32)
        } else {
            out.add(b)
        }
    }
    return String.fromUtf8(out.toArray())
}

/* Name fragments that mark an installed Huawei product folder. */
func isHuaweiInstallName(name: String): Bool {
    let lower = toLowerAscii(name)
    if (lower.contains("huawei")) {
        return true
    }
    if (lower.contains("codearts")) {
        return true
    }
    if (lower.contains("deveco")) {
        return true
    }
    if (lower.contains("cangjie")) {
        return true
    }
    if (lower.contains("harmony")) {
        return true
    }
    if (lower.contains("ohos")) {
        return true
    }
    if (lower.contains("hwsdk")) {
        return true
    }
    return false
}

/* Home-dir markers for projects/SDKs of the local Huawei ecosystem. */
func homeMarkers(): ArrayList<String> {
    let l = ArrayList<String>()
    l.add("cangjie")
    l.add("ohos")
    l.add("deveco")
    l.add("huawei")
    l.add("codearts")
    l.add("harmonyos")
    l.add("hwsdk")
    return l
}

func startsWithAny(name: String, prefixes: ArrayList<String>): Bool {
    for (p in prefixes) {
        if (name.startsWith(p)) {
            return true
        }
    }
    return false
}

/*
 * Scan one directory level: return "path" lines for entries that look
 * Huawei-related. Fails soft when the directory is not readable.
 */
func scanTopLevel(root: String, prefixes: ArrayList<String>, out: ArrayList<String>): Unit {
    let entries: Array<FileInfo>
    try {
        entries = Directory.readFrom(root)
    } catch (_: Exception) {
        return
    }
    for (fi in entries) {
        if (!fi.isDirectory()) {
            continue
        }
        var hit = isHuaweiInstallName(fi.name)
        if (!hit) {
            hit = startsWithAny(toLowerAscii(fi.name), prefixes)
        }
        if (hit) {
            out.add(root + "/" + fi.name)
        }
    }
}

/* Candidate directories for the local Cangjie toolchain. */
func toolchainDirs(home: String): ArrayList<String> {
    let l = ArrayList<String>()
    l.add(home + "/cangjie/bin")
    l.add(home + "/cangjie/tools/bin")
    l.add("C:/Program Files (x86)/Cangjie/bin")
    l.add("C:/Program Files/Cangjie/bin")
    return l
}

/* Tool binaries that mark an installed toolchain. */
func toolchainNames(): ArrayList<String> {
    let l = ArrayList<String>()
    l.add("cjc.exe")
    l.add("cjpm.exe")
    l.add("cjfmt.exe")
    return l
}

/*
 * Detect installed Cangjie toolchain binaries. Reports one line per
 * "dir: tool" hit, or nothing when absent. Read-only.
 */
public func scanToolchain(home: String): ArrayList<String> {
    let found = ArrayList<String>()
    let tools = toolchainNames()
    for (dir in toolchainDirs(home)) {
        let entries: Array<FileInfo>
        try {
            entries = Directory.readFrom(dir)
        } catch (_: Exception) {
            continue
        }
        for (fi in entries) {
            if (tools.contains(fi.name)) {
                found.add(dir + ": " + fi.name)
            }
        }
    }
    return found
}

/*
 * Full local scan. Produces report lines:
 *   "# section" headers followed by matched folder paths.
 */
public func scanLocal(): ArrayList<String> {
    let out = ArrayList<String>()

    let home = getHomeDirectory()
    let homeStr = home.toString()
    out.add("# HOME SCAN: " + homeStr)
    scanTopLevel(homeStr, homeMarkers(), out)

    out.add("# PROGRAM FILES SCAN")
    let empty = ArrayList<String>()
    scanTopLevel("C:/Program Files", empty, out)
    scanTopLevel("C:/Program Files (x86)", empty, out)

    out.add("# TOOLCHAIN SCAN")
    let tools = scanToolchain(homeStr)
    if (tools.size == 0) {
        out.add("  (cangjie toolchain not found)")
    }
    for (t in tools) {
        out.add("  " + t)
    }

    return out
}
