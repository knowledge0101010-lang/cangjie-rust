package hwsearchcj

/*
 * hwsearchcj — Huawei ecosystem search CLI (Cangjie core).
 *
 * Commands:
 *   search <pattern> [root] [--max N]   search a codebase (substring or /regex/)
 *   scan                      report local Huawei software / project folders
 *   help                      usage text
 *
 * All output is plain UTF-8 text on stdout; exit code 0 on success.
 */
import std.collection.*
import std.convert.*

main(args: Array<String>) {
    if (args.size < 1) {
        printUsage()
        return
    }
    let cmd = args[0]

    if (cmd == "search") {
        if (args.size < 2) {
            println("ERROR: search needs a pattern")
            println("")
            printUsage()
            return
        }
        let pattern = args[1]
        var root = "."
        var maxHits: Int64 = 0
        var onlyExt = Option<String>.None
        let extraSkips = ArrayList<String>()
        var i = 2
        while (i < args.size) {
            if (args[i] == "--max") {
                i += 1
                if (i < args.size) {
                    try {
                        maxHits = Int64.parse(args[i])
                    } catch (_: Exception) {
                        println("ERROR: --max needs a number, got '${args[i]}'")
                        return
                    }
                }
            } else {
                if (args[i] == "--only") {
                    i += 1
                    if (i < args.size) {
                        onlyExt = Some(args[i])
                    }
                } else {
                    if (args[i] == "--skip") {
                        i += 1
                        if (i < args.size) {
                            extraSkips.add(args[i])
                        }
                    } else {
                        root = args[i]
                    }
                }
            }
            i += 1
        }
        let hits = searchCode(root, pattern, maxHits, onlyExt, extraSkips)
        if (hits.size == 0) {
            println("NO MATCHES: ${pattern}")
            return
        }
        var k = 0
        while (k < hits.size) {
            println(hits[k])
            k += 1
        }
        return
    }

    if (cmd == "scan") {
        let lines = scanLocal()
        var i = 0
        while (i < lines.size) {
            println(lines[i])
            i += 1
        }
        return
    }

    if (cmd == "kb") {
        if (args.size < 2) {
            println("ERROR: kb needs a subcommand build|query")
            println("")
            printUsage()
            return
        }
        let sub = args[1]
        if (sub == "build") {
            if (args.size < 3) {
                println("ERROR: kb build needs a root directory")
                return
            }
            let root = args[2]
            var out = "knowledge.cjkb"
            if (args.size >= 4) {
                out = args[3]
            }
            let n = kbBuild(root, out)
            if (n < 0) {
                println("ERROR: cannot write kb file '${out}'")
                return
            }
            println("KB OK: ${n} files consolidated into ${out}")
            return
        }
        if (sub == "query") {
            if (args.size < 4) {
                println("ERROR: kb query needs <db-file> and a pattern")
                return
            }
            let db = args[2]
            let pattern = args[3]
            var maxHits: Int64 = 0
            var jsonOut = false
            var i = 4
            while (i < args.size) {
                if (args[i] == "--max" && i + 1 < args.size) {
                    i += 1
                    try {
                        maxHits = Int64.parse(args[i])
                    } catch (_: Exception) {
                        println("ERROR: --max needs a number, got '${args[i]}'")
                        return
                    }
                }
                if (args[i] == "--json") {
                    jsonOut = true
                }
                i += 1
            }
            if (jsonOut) {
                println(kbQueryJson(db, pattern, maxHits))
                return
            }
            let hits = kbQuery(db, pattern, maxHits)
            if (hits.size == 0) {
                println("NO MATCHES: ${pattern}")
                return
            }
            var k = 0
            while (k < hits.size) {
                println(hits[k])
                k += 1
            }
            return
        }
        println("ERROR: unknown kb subcommand '${sub}'")
        println("")
        printUsage()
        return
    }

    if (cmd == "tlscheck") {
        if (args.size < 2) {
            println("ERROR: tlscheck needs an https:// URL")
            println("")
            printUsage()
            return
        }
        var jsonOut = false
        var i = 2
        while (i < args.size) {
            if (args[i] == "--json") {
                jsonOut = true
            }
            i += 1
        }
        if (jsonOut) {
            println(tlsCheckJson(args[1]))
            return
        }
        let report = tlsCheck(args[1])
        var k = 0
        while (k < report.size) {
            println(report[k])
            k += 1
        }
        return
    }

    if (cmd == "help") {
        printUsage()
        return
    }

    println("ERROR: unknown command '${cmd}'")
    println("")
    printUsage()
}

func printUsage(): Unit {
    println("hwsearchcj ${CLI_VERSION} (Cangjie core)")
    println("")
    println("Usage:")
    println("  hwsearchcj search <pattern> [root] [--max N] [--only ext] [--skip dir]")
    println("      substring or /regex/ search (--skip is repeatable)")
    println("  hwsearchcj kb build <root> [out]               consolidate a doc tree into one index file")
    println("  hwsearchcj kb query <db> <pattern> [--max N] [--json]")
    println("      query a knowledge index (substring or /regex/)")
    println("  hwsearchcj scan                                local Huawei environment report")
    println("  hwsearchcj tlscheck <https-url> [--json]       TLS certificate hostname verification")
    println("  hwsearchcj help                                this message")
    println("")
    println("Pattern form /body/ runs in regex mode (std.regex, Unicode flag).")
    println("--json prints machine-readable output for kb query and tlscheck.")
}
