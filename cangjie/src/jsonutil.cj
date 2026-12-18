package hwsearchcj

/*
 * hwsearchcj — JSON output helpers (original implementation).
 *
 * Machine-readable output for `kb query --json` and `tlscheck --json`.
 * JSON strings are escaped per RFC 8259: quote, backslash, and the
 * common control escapes; any other raw control byte (< 0x20) is
 * stripped so the emitted JSON is always valid.
 */
import std.core.*

/* CLI version — keep in sync with package.json. */
public let CLI_VERSION: String = "0.6.0"

/*
 * Escape a UTF-8 string for use inside a JSON string literal.
 * ASCII runs are appended in bulk; multibyte UTF-8 sequences pass
 * through unchanged (they are already valid JSON payload).
 */
public func jsonEscape(s: String): String {
    let sb = StringBuilder()
    var runStart = 0
    var i = 0
    while (i < s.size) {
        let b = s[i]
        if (b == 34 || b == 92 || b == 10 || b == 13 || b == 9 || b < 32) {
            if (i > runStart) {
                sb.append(s[runStart..i])
            }
            if (b == 34) {
                sb.append("\\\"")
            } else if (b == 92) {
                sb.append("\\\\")
            } else if (b == 10) {
                sb.append("\\n")
            } else if (b == 13) {
                sb.append("\\r")
            } else if (b == 9) {
                sb.append("\\t")
            }
            /* other control bytes are stripped to keep the JSON valid */
            runStart = i + 1
        }
        i += 1
    }
    if (runStart < s.size) {
        sb.append(s[runStart..s.size])
    }
    return sb.toString()
}
