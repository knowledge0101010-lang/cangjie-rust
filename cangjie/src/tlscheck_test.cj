package hwsearchcj

/*
 * hwsearchcj — TLS hostname extraction unit tests (original implementation).
 * Network calls are deliberately NOT tested here: the machine's external
 * connectivity is intermittent, and gates must be deterministic. The live
 * verification path is exercised by running the tlscheck CLI directly.
 */
import std.unittest.*

func tlsHostOf(url: String): String {
    match (tlsExtractHost(url)) {
        case Some(h) => h
        case None => "<none>"
    }
}

@Test
public func tlsExtractHost_plain_url() {
    @Assert(tlsHostOf("https://example.com/some/path"), "example.com")
    @Assert(tlsHostOf("https://cangjie-lang.cn"), "cangjie-lang.cn")
}

@Test
public func tlsExtractHost_with_port() {
    @Assert(tlsHostOf("https://host.io:8443/x"), "host.io")
    @Assert(tlsHostOf("https://127.0.0.1:9443"), "127.0.0.1")
}

@Test
public func tlsExtractHost_rejects_non_https() {
    @Assert(tlsHostOf("http://plain.example.com"), "<none>")
    @Assert(tlsHostOf("ftp://example.com"), "<none>")
    @Assert(tlsHostOf("example.com"), "<none>")
    @Assert(tlsHostOf(""), "<none>")
}

@Test
public func tlsExtractHost_empty_host_rejected() {
    @Assert(tlsHostOf("https://"), "<none>")
    @Assert(tlsHostOf("https:///path"), "<none>")
}

@Test
public func tlsCheckJson_bad_url_is_error_status() {
    let json = tlsCheckJson("http://plain.example.com")
    @Assert(json.contains("\"status\":\"error\""), true)
    @Assert(json.contains("\"host\":\"\""), true)
    @Assert(json.contains("\"httpStatus\":-1"), true)
    @Assert(json.endsWith("}"), true)
}
