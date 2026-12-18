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
    let hits = searchCode("Z:/definitely/not/there", "anything", 0)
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
    let misses = searchCode(".", "/" + needle + "/", 5)
    @Assert(misses.size, 0)
    /* "func" occurs many times in src — the cap must bound the result. */
    let capped = searchCode(".", "func", 3)
    @Assert(capped.size, 3)
}
