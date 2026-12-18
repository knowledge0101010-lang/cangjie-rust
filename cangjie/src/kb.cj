package hwsearchcj

/*
 * hwsearchcj — single-file knowledge base (original implementation).
 *
 * Consolidates a documentation tree into ONE index file so later lookups
 * skip the walk entirely. Mirrors the Cangjie team's Agent Skills
 * consolidation story: many scattered sources, one file, fast queries.
 *
 * Index format (plain UTF-8 text, version 1):
 *   line 1: "CJKBI1"                     magic + version
 *   line 2: "<N>"                         entry count
 *   then per entry:
 *     "PATH" TAB <rel> LF
 *     "LEN"  TAB <content byte length> LF
 *     <content bytes>                    may contain LF; exactly LEN bytes
 */
import std.fs.*
import std.regex.*
import std.collection.*
import std.convert.*

let KB_MAGIC: String = "CJKBI1"

/*
 * Byte-cursor line reader: returns the line at [start, nl) and the
 * position just past its newline (or end of string when none remains).
 */
func kbNextLine(s: String, start: Int64): (String, Int64) {
    var j = start
    while (j < s.size) {
        if (s[j] == 10) { /* LF */
            return (s[start..j], j + 1)
        }
        j += 1
    }
    return (s[start..s.size], s.size)
}

/*
 * Recursive bounded walk that appends one entry per readable text file.
 * Returns the number of files seen (same budget as the search walk).
 */
func kbWalkAndCollect(dir: String, rel: String, sb: StringBuilder, skipDirs: ArrayList<String>,
    skipFiles: ArrayList<String>, filesSeen: Int64): Int64 {
    var seen = filesSeen
    if (seen >= MAX_FILES) {
        return seen
    }
    let entries: Array<FileInfo>
    try {
        entries = Directory.readFrom(dir)
    } catch (_: Exception) {
        return seen
    }
    for (fi in entries) {
        if (seen >= MAX_FILES) {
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
            seen = kbWalkAndCollect(childPath, childRel, sb, skipDirs, skipFiles, seen)
        } else {
            if (skipFiles.contains(fi.name)) {
                continue
            }
            seen += 1
            var childRel = fi.name
            if (rel != "") {
                childRel = rel + "/" + fi.name
            }
            kbCollectOneFile(childPath, childRel, sb)
        }
    }
    return seen
}

/* Append one entry for a readable UTF-8 text file; skip binaries. */
func kbCollectOneFile(path: String, rel: String, sb: StringBuilder): Unit {
    let maybe = readTextMaybe(path)
    match (maybe) {
        case Some(text) =>
            if (text.contains("\u{0}")) {
                return /* binary payload — skip */
            }
            sb.append("PATH\t" + rel + "\n")
            sb.append("LEN\t" + text.size.toString() + "\n")
            sb.append(text)
        case None => return
    }
}

/*
 * Build a single-file knowledge index over root and write it to outFile.
 * Returns the number of files consolidated.
 */
public func kbBuild(root: String, outFile: String): Int64 {
    let entries = StringBuilder()
    let skipDirs = ignoredDirs()
    let skipFiles = ignoredFiles()
    let seen = kbWalkAndCollect(root, "", entries, skipDirs, skipFiles, 0)
    let header = StringBuilder()
    header.append(KB_MAGIC + "\n")
    header.append(seen.toString() + "\n")
    let full = header.toString() + entries.toString()
    try {
        File.writeTo(outFile, full.toArray())
    } catch (_: Exception) {
        return -1 /* write failure — caller reports */
    }
    return seen
}

/*
 * Query a knowledge index file for a pattern (substring, or /body/ regex).
 * Hits use the same "rel:line: text" format as searchCode.
 */
public func kbQuery(dbFile: String, pattern: String, maxHits: Int64): ArrayList<String> {
    var cap = maxHits
    if (cap <= 0) {
        cap = DEFAULT_MAX_HITS
    }
    let hits = ArrayList<String>()
    let text: String
    try {
        let bytes = File.readFrom(dbFile)
        text = String.fromUtf8(bytes)
    } catch (_: Exception) {
        hits.add("ERROR: cannot read kb file '${dbFile}'")
        return hits
    }
    var pos = 0
    let (magic, afterMagic) = kbNextLine(text, pos)
    pos = afterMagic
    if (magic != KB_MAGIC) {
        hits.add("ERROR: bad kb magic '${magic}' — expected ${KB_MAGIC}")
        return hits
    }
    let (countLine, afterCount) = kbNextLine(text, pos)
    pos = afterCount
    var remaining: Int64 = 0
    try {
        remaining = Int64.parse(countLine)
    } catch (_: Exception) {
        hits.add("ERROR: bad kb entry count '${countLine}'")
        return hits
    }
    var reOpt = Option<Regex>.None
    if (isRegexPattern(pattern)) {
        let flags = ArrayList<RegexFlag>()
        flags.add(RegexFlag.Unicode)
        let re = Regex(regexBody(pattern), flags.toArray())
        reOpt = Some(re)
    }
    while (remaining > 0 && pos < text.size) {
        let (pathLine, afterPath) = kbNextLine(text, pos)
        pos = afterPath
        if (!pathLine.startsWith("PATH\t")) {
            hits.add("ERROR: corrupted kb entry at byte ${pos}")
            return hits
        }
        let rel = pathLine[5..pathLine.size]
        let (lenLine, afterLen) = kbNextLine(text, pos)
        pos = afterLen
        if (!lenLine.startsWith("LEN\t")) {
            hits.add("ERROR: corrupted kb entry at byte ${pos}")
            return hits
        }
        var len: Int64 = 0
        try {
            len = Int64.parse(lenLine[4..lenLine.size])
        } catch (_: Exception) {
            hits.add("ERROR: corrupted kb length '${lenLine}'")
            return hits
        }
        if (len < 0 || pos + len > text.size) {
            hits.add("ERROR: corrupted kb content length ${len}")
            return hits
        }
        let content = text[pos..(pos + len)]
        pos += len
        kbSearchBlock(rel, content, pattern, reOpt, hits, cap)
        remaining -= 1
    }
    return hits
}

/* Search one consolidated content block line by line; push "rel:line: text". */
func kbSearchBlock(rel: String, content: String, pattern: String, re: Option<Regex>, hits: ArrayList<String>,
    maxHits: Int64): Unit {
    if (hits.size >= maxHits) {
        return
    }
    let lines = content.split("\n", removeEmpty: false)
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
}

/*
 * Render one "rel:line: text" hit entry as a JSON object fragment.
 * The plain format is the documented contract, so the first two colons
 * separate path and line number from the text payload.
 */
func kbHitToJson(h: String): String {
    var i1 = 0
    while (i1 < h.size && h[i1] != 58) { /* ':' */
        i1 += 1
    }
    let path = h[0..i1]
    var j = i1 + 1
    while (j < h.size && h[j] != 58) { /* ':' */
        j += 1
    }
    var line: Int64 = 0
    try {
        line = Int64.parse(h[(i1 + 1)..j])
    } catch (_: Exception) {
        line = 0
    }
    var text = h[(j + 1)..h.size]
    if (text.size > 0 && text[0] == 32) { /* single leading space of the plain format */
        text = text[1..text.size]
    }
    return "{\"path\":\"" + jsonEscape(path) + "\",\"line\":${line},\"text\":\"" + jsonEscape(text) + "\"}"
}

/*
 * Query a knowledge index and render the result as one JSON object:
 *   {"tool":"hwsearchcj","version":"...","command":"kb query",
 *    "db":"...","pattern":"...","count":N,
 *    "hits":[{"path":"rel","line":1,"text":"..."}],
 *    "error":"..."}            // "error" present only when something failed
 */
public func kbQueryJson(dbFile: String, pattern: String, maxHits: Int64): String {
    let hits = kbQuery(dbFile, pattern, maxHits)
    let entryJson = ArrayList<String>()
    var error = ""
    for (h in hits) {
        if (h.startsWith("ERROR:")) {
            if (error == "") {
                error = h
            }
        } else {
            entryJson.add(kbHitToJson(h))
        }
    }
    let sb = StringBuilder()
    sb.append("{\"tool\":\"hwsearchcj\",\"version\":\"${CLI_VERSION}\",\"command\":\"kb query\"")
    sb.append(",\"db\":\"" + jsonEscape(dbFile) + "\"")
    sb.append(",\"pattern\":\"" + jsonEscape(pattern) + "\"")
    sb.append(",\"count\":${entryJson.size}")
    sb.append(",\"hits\":[")
    var k = 0
    while (k < entryJson.size) {
        if (k > 0) {
            sb.append(",")
        }
        sb.append(entryJson[k])
        k += 1
    }
    sb.append("]")
    if (error != "") {
        sb.append(",\"error\":\"" + jsonEscape(error) + "\"")
    }
    sb.append("}")
    return sb.toString()
}
