package http_server

/**
 * 순수 창제 HTTP/1.1 서버 (General Edition).
 * 출처: /Volumes/Untitled/CL4R1T4S-main/cangjie-tau-pangu/cj_http_server
 * std.net / std.io 만 사용 — stdx·FFI 없음.
 */

import std.net.*
import std.io.*
import std.convert.*

func readRequestHeaders(r: InputStream): String {
    let sb = StringBuilder()
    let buf = Array<Byte>(2048, repeat: 0)
    var total = ""
    while (true) {
        let n = r.read(buf)
        if (n <= 0) {
            break
        }
        for (i in 0..n) {
            sb.append(Rune(UInt32(buf[i])))
        }
        total = sb.toString()
        if (total.contains("\r\n\r\n")) {
            break
        }
        if (total.size > 8192) {
            break
        }
    }
    total
}

func parseRequestLine(headers: String): (String, String) {
    let firstLine = headers.split("\r\n")[0]
    let parts = firstLine.split(" ")
    if (parts.size < 2) {
        return ("", "")
    }
    (parts[0], parts[1])
}

func httpResponse(status: String, contentType: String, body: String): String {
    "HTTP/1.1 ${status}\r\n" +
        "Content-Type: ${contentType}\r\n" +
        "Content-Length: ${body.size}\r\n" +
        "Connection: close\r\n" +
        "Server: Cangjie/1.0\r\n\r\n" +
        body
}

func route(method: String, path: String): String {
    if (method != "GET") {
        return httpResponse("405 Method Not Allowed", "text/plain; charset=utf-8", "only GET is supported")
    }
    if (path == "/" || path == "/index") {
        let body =
            "Cangjie HTTP Server\n" +
            "lang=cangjie edition=general\n" +
            "routes=/ /health /api/info\n"
        return httpResponse("200 OK", "text/plain; charset=utf-8", body)
    }
    if (path == "/health") {
        return httpResponse(
            "200 OK",
            "application/json; charset=utf-8",
            "{\"status\":\"ok\",\"lang\":\"cangjie\",\"product\":\"Cangjie\"}"
        )
    }
    if (path == "/api/info") {
        return httpResponse(
            "200 OK",
            "application/json; charset=utf-8",
            "{\"name\":\"Cangjie\",\"sdk\":\"1.0.5\",\"source\":\"/Volumes/Untitled\"}"
        )
    }
    httpResponse("404 Not Found", "text/plain; charset=utf-8", "no route for ${path}")
}

func serveOne(server: TcpServerSocket): Unit {
    let client = server.accept()
    let r: InputStream = client
    let w: OutputStream = client

    let headers = readRequestHeaders(r)
    let (method, reqPath) = parseRequestLine(headers)
    println("← ${method} ${reqPath}")

    let resp = route(method, reqPath)
    w.write(resp.toArray())
    client.close()
}

main(args: Array<String>): Int64 {
    var port: UInt16 = 18080
    if (args.size >= 1) {
        port = UInt16.parse(args[0])
    }

    let server = TcpServerSocket(bindAt: port)
    server.bind()
    println("Cangjie HTTP listening on http://127.0.0.1:${port}")
    println("GET /  /health  /api/info   (Ctrl+C to stop)")

    while (true) {
        serveOne(server)
    }
    0
}
