package hwsearchcj

/*
 * hwsearchcj — TLS hostname verification check (original implementation).
 *
 * Cangjie 1.2.1 made the HTTP client stricter: TLS certificates are now
 * checked against the hostname. This module reproduces that behavior with
 * stdx.net.http + stdx.net.tls: every HTTPS request is sent through a
 * client whose TLS layer verifies the server certificate against the
 * URL's host (system CA, CertificateVerifyMode.Default). In the stdx
 * bundled with cjc 1.2.1 (1.2.0-beta.02.1), TlsClientConfig.verifyMode
 * is immutable and fixed at Default, so strict verification is the only
 * mode — TrustAll cannot even be expressed. Handshake or certificate
 * failures surface as TlsException and are reported, never swallowed.
 */
import std.collection.*
import std.convert.*
import stdx.net.http.*
import stdx.net.tls.*
import stdx.net.tls.common.*

/*
 * Extract the host from "https://host[:port][/path]".
 * Returns None for non-https, empty, or IPv6-literal inputs.
 */
public func tlsExtractHost(url: String): Option<String> {
    if (!url.startsWith("https://")) {
        return Option<String>.None
    }
    let rest = url[8..url.size]
    var end = 0
    while (end < rest.size && rest[end] != 47) { /* '/' */
        end += 1
    }
    var hostPort = rest[0..end]
    /* strip an explicit :port (plain IPv4/hostname form only) */
    var colon = -1
    var i = 0
    while (i < hostPort.size) {
        if (hostPort[i] == 58) { /* ':' */
            colon = i
            break
        }
        i += 1
    }
    if (colon >= 0) {
        hostPort = hostPort[0..colon]
    }
    if (hostPort.size == 0) {
        return Option<String>.None
    }
    return Some(hostPort)
}

/*
 * Run a TLS hostname verification check against an https URL.
 * Returns a plain-text report; the first line starts with TLS OK,
 * TLS FAIL, or ERROR.
 */
public func tlsCheck(url: String): ArrayList<String> {
    let report = ArrayList<String>()
    let hostOpt = tlsExtractHost(url)
    match (hostOpt) {
        case None => report.add("ERROR: tlscheck needs an https:// URL, got '${url}'")
        case Some(host) =>
            /* HTTPS without a TLS config is rejected by the client, and the
             * only available verify mode is the strict default. */
            let cfg = TlsClientConfig()
            let client = ClientBuilder().tlsConfig(cfg).build()
            try {
                let resp = client.get(url)
                report.add("TLS OK: certificate verified against '${host}' (system CA)")
                report.add("HTTP status: ${resp.status}")
            } catch (e: TlsException) {
                report.add("TLS FAIL: certificate/handshake verification failed for '${host}'")
                report.add("detail: ${e.message}")
            } catch (e: Exception) {
                report.add("ERROR: request to '${host}' failed: ${e.message}")
            }
    }
    return report
}

/*
 * Run a TLS hostname verification check and render it as one JSON object:
 *   {"tool":"hwsearchcj","version":"...","command":"tlscheck",
 *    "url":"...","host":"...","status":"ok"|"tls-fail"|"error",
 *    "httpStatus":N,          // -1 when no HTTP response was received
 *    "message":"TLS OK: ..."}
 * Built from the same report lines the plain output prints, so both
 * renderers can never disagree about what happened.
 */
public func tlsCheckJson(url: String): String {
    let report = tlsCheck(url)
    var status = "error"
    var message = ""
    if (report.size > 0) {
        message = report[0]
        if (report[0].startsWith("TLS OK:")) {
            status = "ok"
        } else if (report[0].startsWith("TLS FAIL:")) {
            status = "tls-fail"
        }
    }
    var httpStatus: Int64 = -1
    if (report.size > 1 && report[1].startsWith("HTTP status: ")) {
        try {
            httpStatus = Int64.parse(report[1][13..report[1].size])
        } catch (_: Exception) {
            httpStatus = -1
        }
    }
    var host = ""
    match (tlsExtractHost(url)) {
        case Some(h) => host = h
        case None => host = ""
    }
    let sb = StringBuilder()
    sb.append("{\"tool\":\"hwsearchcj\",\"version\":\"${CLI_VERSION}\",\"command\":\"tlscheck\"")
    sb.append(",\"url\":\"" + jsonEscape(url) + "\"")
    sb.append(",\"host\":\"" + jsonEscape(host) + "\"")
    sb.append(",\"status\":\"${status}\"")
    sb.append(",\"httpStatus\":${httpStatus}")
    sb.append(",\"message\":\"" + jsonEscape(message) + "\"")
    sb.append("}")
    return sb.toString()
}
