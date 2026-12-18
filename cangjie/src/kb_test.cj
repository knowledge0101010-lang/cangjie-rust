package hwsearchcj

/*
 * hwsearchcj — knowledge base unit tests (original implementation).
 *
 * Each test owns an isolated fixture directory under target/ so the
 * concurrent unittest runner can never observe another test's files,
 * and index files live OUTSIDE the fixture trees they are built from.
 */
import std.unittest.*
import std.collection.*
import std.fs.*

let KB_FIXTURE_MAIN: String = "target/kb-fixtures-main"
let KB_FIXTURE_MAX: String = "target/kb-fixtures-max"
let KB_DB_MAIN: String = "target/kb-main.cjkb"
let KB_DB_MAX: String = "target/kb-max.cjkb"
let KB_BAD_FILE: String = "target/kb-bad.cjkb"

func kbEnsureDir(dir: String): Unit {
    try {
        Directory.create(dir, recursive: true)
    } catch (_: Exception) {
        /* already exists — fine */
    }
}

func kbWriteFixture(dir: String, name: String, content: String): Unit {
    kbEnsureDir(dir)
    File.writeTo(dir + "/" + name, content.toArray())
}

func kbAssertSameQuery(db: String, dir: String, pattern: String): Unit {
    let viaKb = kbQuery(db, pattern, 0)
    let direct = searchCode(dir, pattern, 0, Option<String>.None, ArrayList<String>())
    @Assert(viaKb.size, direct.size)
    var i = 0
    while (i < viaKb.size) {
        @Assert(viaKb[i], direct[i])
        i += 1
    }
}

@Test
public func kbBuild_and_query_match_direct_search() {
    kbWriteFixture(KB_FIXTURE_MAIN, "alpha.md", "alpha one\nalpha two\nmiddle line\n")
    kbWriteFixture(KB_FIXTURE_MAIN, "beta.md", "beta word\nnothing here\nalpha tail\n")
    /* the index is written OUTSIDE the fixture tree it is built from */
    let n = kbBuild(KB_FIXTURE_MAIN, KB_DB_MAIN)
    @Assert(n, 2)
    /* substring query: KB results must equal a direct walk, entry for entry */
    kbAssertSameQuery(KB_DB_MAIN, KB_FIXTURE_MAIN, "alpha")
    /* regex query: same guarantee */
    kbAssertSameQuery(KB_DB_MAIN, KB_FIXTURE_MAIN, "/beta.*word/")
    /* a pattern that hits nothing must be empty on both sides */
    kbAssertSameQuery(KB_DB_MAIN, KB_FIXTURE_MAIN, "zzz-no-such-token")
}

@Test
public func kbQuery_missing_file_reports_error() {
    let hits = kbQuery("Z:/definitely/not/there.cjkb", "anything", 0)
    @Assert(hits.size, 1)
    @Assert(hits[0].startsWith("ERROR:"), true)
}

@Test
public func kbQuery_bad_magic_reports_error() {
    File.writeTo(KB_BAD_FILE, "NOT-A-KB-FILE\nwhatever".toArray())
    let hits = kbQuery(KB_BAD_FILE, "anything", 0)
    @Assert(hits.size, 1)
    @Assert(hits[0].startsWith("ERROR:"), true)
}

@Test
public func kbQuery_respects_max() {
    kbWriteFixture(KB_FIXTURE_MAX, "many.md", "needle line one\nneedle line two\nneedle line three\n")
    kbBuild(KB_FIXTURE_MAX, KB_DB_MAX)
    let capped = kbQuery(KB_DB_MAX, "needle", 2)
    @Assert(capped.size, 2)
}

let KB_FIXTURE_JSON: String = "target/kb-fixtures-json"
let KB_DB_JSON: String = "target/kb-json.cjkb"

@Test
public func kbQueryJson_reports_hits_and_escapes() {
    kbWriteFixture(KB_FIXTURE_JSON, "quoted.md", "line with \"quotes\" and \\ backslash\nneedle here too\n")
    kbBuild(KB_FIXTURE_JSON, KB_DB_JSON)
    let json = kbQueryJson(KB_DB_JSON, "quotes", 0)
    @Assert(json.startsWith("{\"tool\":\"hwsearchcj\",\"version\":\""), true)
    @Assert(json.contains("\"command\":\"kb query\""), true)
    @Assert(json.contains("\"count\":1"), true)
    @Assert(json.contains("\\\"quotes\\\""), true)
    @Assert(json.contains("\\\\"), true)
    @Assert(json.endsWith("}"), true)
}

@Test
public func kbQueryJson_error_case_has_error_field() {
    let json = kbQueryJson("Z:/definitely/not/there.cjkb", "anything", 0)
    @Assert(json.contains("\"count\":0"), true)
    @Assert(json.contains("\"error\":"), true)
    @Assert(json.endsWith("}"), true)
}
