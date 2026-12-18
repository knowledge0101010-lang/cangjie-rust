package hwsearchcj

/*
 * hwsearchcj — unit tests (original implementation).
 * Covers the pure helpers used by the search and scan engines.
 */
import std.unittest.*
import std.collection.*

@Test
public func trimLine_removes_ascii_whitespace() {
    @Assert(trimLine("  hello  "), "hello")
    @Assert(trimLine("\ttabs\t"), "tabs")
    @Assert(trimLine("   "), "")
    @Assert(trimLine("no-trim"), "no-trim")
}

@Test
public func trimLine_keeps_inner_spaces() {
    @Assert(trimLine("  a b c  "), "a b c")
}

@Test
public func clipLine_short_line_untouched() {
    @Assert(clipLine("short"), "short")
}

@Test
public func clipLine_long_line_clipped() {
    let s = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    let clipped = clipLine(s)
    @Assert(clipped.size, 240 + 3)
    @Assert(clipped.endsWith("..."), true)
}

@Test
public func toLowerAscii_upper_to_lower() {
    @Assert(toLowerAscii("CodeArts"), "codearts")
    @Assert(toLowerAscii("ABC"), "abc")
    @Assert(toLowerAscii("abc-123"), "abc-123")
}

@Test
public func isHuaweiInstallName_markers() {
    @Assert(isHuaweiInstallName("CodeArts Agent"), true)
    @Assert(isHuaweiInstallName("Cangjie"), true)
    @Assert(isHuaweiInstallName("DevEco Studio"), true)
    @Assert(isHuaweiInstallName("ohos-sdk-60"), true)
    @Assert(isHuaweiInstallName("Windows NT"), false)
    @Assert(isHuaweiInstallName("Google"), false)
}

@Test
public func startsWithAny_prefix_match() {
    let prefixes = ArrayList<String>()
    prefixes.add("cangjie")
    prefixes.add("ohos")
    @Assert(startsWithAny("cangjie-vibe", prefixes), true)
    @Assert(startsWithAny("OHOS-SYSROOT", prefixes), false)
    @Assert(startsWithAny("unrelated", prefixes), false)
}

@Test
public func searchCode_empty_root_is_safe() {
    /* An unreadable root must yield zero hits instead of crashing. */
    let hits = searchCode("Z:/definitely/not/there", "anything", 0, Option<String>.None, ArrayList<String>())
    @Assert(hits.size, 0)
}

@Test
public func isRegexPattern_detection() {
    @Assert(isRegexPattern("/TODO.*fix/"), true)
    @Assert(isRegexPattern("/x/"), true)
    @Assert(isRegexPattern("TODO"), false)
    @Assert(isRegexPattern("a/b"), false)
    @Assert(isRegexPattern("/"), false)
    @Assert(isRegexPattern("//"), false)
    @Assert(isRegexPattern(""), false)
}

@Test
public func regexBody_extraction() {
    @Assert(regexBody("/TODO.*fix/"), "TODO.*fix")
    @Assert(regexBody("/x/"), "x")
}

@Test
public func searchCode_max_hits_is_respected() {
    /* Runtime-built needle so the test source cannot self-match. */
    let needle = "zzz" + "no" + "such" + "token"
    let misses = searchCode(".", "/" + needle + "/", 5, Option<String>.None, ArrayList<String>())
    @Assert(misses.size, 0)
    /* "func" occurs many times in src — the cap must bound the result. */
    let capped = searchCode(".", "func", 3, Option<String>.None, ArrayList<String>())
    @Assert(capped.size, 3)
}

@Test
public func searchCode_only_ext_filter() {
    /* .cj files in src contain ArrayList usages (this test file itself). */
    let onlyCj = searchCode(".", "ArrayList", 10, Some("cj"), ArrayList<String>())
    @Assert(onlyCj.size > 0, true)
    /* No .md files ship in this project — extension filter must empty it. */
    let onlyMd = searchCode(".", "ArrayList", 10, Some("md"), ArrayList<String>())
    @Assert(onlyMd.size, 0)
}

@Test
public func matchesExt_comma_separated_list() {
    @Assert(matchesExt("a.cj", "cj,md,txt"), true)
    @Assert(matchesExt("b.md", "cj,md,txt"), true)
    @Assert(matchesExt("c.txt", "cj,md,txt"), true)
    @Assert(matchesExt("d.js", "cj,md,txt"), false)
    @Assert(matchesExt("anything", ""), true)
    @Assert(matchesExt("x.cj", "cj"), true)
    @Assert(matchesExt("x.cjx", "cj"), false) /* suffix must be exact */
}

@Test
public func searchCode_extra_skip_is_honored() {
    /* "main" appears in src files; skipping src must leave no hits. */
    let skipped = searchCode(".", "main", 10, Option<String>.None, ArrayList<String>())
    @Assert(skipped.size > 0, true)
    let empty = ArrayList<String>()
    empty.add("src")
    let withoutSrc = searchCode(".", "main", 10, Option<String>.None, empty)
    @Assert(withoutSrc.size, 0)
}
