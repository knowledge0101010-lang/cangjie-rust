package hwsearchcj

/*
 * hwsearchcj — codebase search engine (original implementation).
 *
 * Recursively walks a root directory, skipping well-known dependency and
 * build folders, and reports every line matching the pattern. Matching is
 * plain substring, or full regex when the pattern is /body/ form.
 */
import std.fs.*
import std.regex.*
import std.collection.*

/* Well-known directories that should never be searched. */
func ignoredDirs(): ArrayList<String> {
    let l = ArrayList<String>()
    l.add("node_modules")
    l.add(".git")
    l.add(".svn")
    l.add(".hg")
    l.add("dist")
    l.add("build")
    l.add("out")
    l.add(".next")
    l.add(".nuxt")
    l.add("target")
    l.add("__pycache__")
    l.add(".venv")
    l.add("venv")
    l.add(".idea")
    l.add(".vscode")
    l.add(".gradle")
    l.add("bin")
    l.add("obj")
    l.add(".codeforge")
    l.add(".cjpm")
    l.add("repo")
    return l
}

/* Lock files and OS noise that never contain useful code. */
func ignoredFiles(): ArrayList<String> {
    let l = ArrayList<String>()
    l.add(".DS_Store")
    l.add("Thumbs.db")
    l.add("desktop.ini")
    l.add("package-lock.json")
    l.add("pnpm-lock.yaml")
    l.add("yarn.lock")
    return l
}

let DEFAULT_MAX_HITS: Int64 = 50
let MAX_FILES: Int64 = 2000
let MAX_LINE_LEN: Int64 = 240

/*
 * A pattern of the form /body/ is a regex; everything else is substring.
 */
public func isRegexPattern(pattern: String): Bool {
    if (pattern.size < 2) {
        return false
    }
    return pattern.startsWith("/") && pattern.endsWith("/") && pattern != "//"
}

/* Extract the regex body from /body/ (first and last slash removed). */
public func regexBody(pattern: String): String {
    return pattern[1..(pattern.size - 1)]
}

/*
 * Read a text file as UTF-8; returns None for unreadable or non-UTF-8
 * content (e.g. binaries), so the walk can skip it safely.
 */
func readTextMaybe(path: String): Option<String> {
    try {
        let bytes = File.readFrom(path)
        let text = String.fromUtf8(bytes)
        return Some(text)
    } catch (_: Exception) {
        return None
    }
}

/* Trim ASCII whitespace on both ends of a single line. */
func trimLine(s: String): String {
    var start = 0
    var end = s.size - 1
    while (start <= end) {
        let b = s[start]
        if (b == 32 || b == 9 || b == 13) {
            start += 1
        } else {
            break
        }
    }
    while (end >= start) {
        let b = s[end]
        if (b == 32 || b == 9 || b == 13) {
            end -= 1
        } else {
            break
        }
    }
    if (start > end) {
        return ""
    }
    return s[start..(end + 1)]
}

/* Clip a line to the reporting limit. */
func clipLine(s: String): String {
    if (s.size <= MAX_LINE_LEN) {
        return s
    }
    return s[0..MAX_LINE_LEN] + "..."
}

/*
 * Extension filter: a comma-separated spec like "cj,md,txt" keeps files
 * matching any listed extension; an empty spec keeps everything.
 * Public so tests can verify the exact semantics.
 */
public func matchesExt(fileName: String, extSpec: String): Bool {
    if (extSpec == "") {
        return true
    }
    let parts = extSpec.split(",", removeEmpty: true)
    for (p in parts) {
        if (fileName.endsWith("." + p)) {
            return true
        }
    }
    return false
}

/*
 * Recursive bounded walk. Appends hits for every matching line.
 * rel is the workspace-relative path with '/' separators ("" for root).
 * onlyExt (Some(ext)) restricts files to *.ext (comma list allowed).
 */
func walkAndSearch(dir: String, rel: String, pattern: String, re: Option<Regex>, hits: ArrayList<String>,
    filesSeen: Int64, skipDirs: ArrayList<String>, skipFiles: ArrayList<String>, maxHits: Int64, onlyExt: Option<String>): Int64 {
    var seen = filesSeen
    if (hits.size >= maxHits || seen >= MAX_FILES) {
        return seen
    }
    let entries: Array<FileInfo>
    try {
        entries = Directory.readFrom(dir)
    } catch (_: Exception) {
        return seen
    }
    for (fi in entries) {
        if (hits.size >= maxHits || seen >= MAX_FILES) {
            break
        }
        let childPath = dir + "/" + fi.name
        if (fi.isDirectory()) {
            if (skipDirs.contains(fi.name)) {
                continue
            }
            var childRel = fi.name
            if (rel != "") {
                childRel = rel + "/" + fi.name
            }
            seen = walkAndSearch(childPath, childRel, pattern, re, hits, seen, skipDirs, skipFiles, maxHits, onlyExt)
        } else {
            if (skipFiles.contains(fi.name)) {
                continue
            }
            var extOk = true
            match (onlyExt) {
                case Some(ext) => extOk = matchesExt(fi.name, ext)
                case None => extOk = true
            }
            if (!extOk) {
                continue
            }
            seen += 1
            var childRel = fi.name
            if (rel != "") {
                childRel = rel + "/" + fi.name
            }
            searchOneFile(childPath, childRel, pattern, re, hits, maxHits)
        }
    }
    return seen
}

/* Search one file's lines for the pattern; push "rel:line: text" hits. */
func searchOneFile(path: String, rel: String, pattern: String, re: Option<Regex>, hits: ArrayList<String>,
    maxHits: Int64): Unit {
    if (hits.size >= maxHits) {
        return
    }
    let maybe = readTextMaybe(path)
    match (maybe) {
        case Some(text) =>
            if (text.contains("\u{0}")) {
                return /* binary payload — skip */
            }
            let lines = text.split("\n", removeEmpty: false)
            var i = 0
            while (i < lines.size) {
                if (hits.size >= maxHits) {
                    break
                }
                var matched = false
                match (re) {
                    case Some(rx) => matched = rx.matches(lines[i])
                    case None => matched = lines[i].contains(pattern)
                }
                if (matched) {
                    let shown = clipLine(trimLine(lines[i]))
                    hits.add("${rel}:${i + 1}: ${shown}")
                }
                i += 1
            }
        case None => return
    }
}

/*
 * Entry point used by main: search root for pattern with a hit cap.
 * /body/ patterns run in regex mode. onlyExt (Some(ext)) restricts files
 * to *.ext; extraSkips adds directory names to the ignore list.
 */
public func searchCode(root: String, pattern: String, maxHits: Int64, onlyExt: Option<String>,
    extraSkips: ArrayList<String>): ArrayList<String> {
    var cap = maxHits
    if (cap <= 0) {
        cap = DEFAULT_MAX_HITS
    }
    let hits = ArrayList<String>()
    let skipDirs = ignoredDirs()
    for (s in extraSkips) {
        skipDirs.add(s)
    }
    let skipFiles = ignoredFiles()
    var reOpt = Option<Regex>.None
    if (isRegexPattern(pattern)) {
        let flags = ArrayList<RegexFlag>()
        flags.add(RegexFlag.Unicode)
        let re = Regex(regexBody(pattern), flags.toArray())
        reOpt = Some(re)
    }
    walkAndSearch(root, "", pattern, reOpt, hits, 0, skipDirs, skipFiles, cap, onlyExt)
    return hits
}
