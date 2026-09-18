package playground

/**
 * 仓颉编程语言 (Cangjie) playground — https://cangjie-lang.cn/
 * Cmd+Shift+B = build, Cmd+Shift+R = run.
 */
main(): Int64 {
    let name = "仓颉编程语言"
    println("Hello from ${name} (Cangjie)")
    println(greet("Cursor"))
    let xs = [1, 2, 3, 5, 8]
    println("sum=${sum(xs)}")
    return 0
}

func greet(who: String): String {
    "환영합니다, ${who}!"
}

func sum(xs: Array<Int64>): Int64 {
    var total: Int64 = 0
    for (x in xs) {
        total += x
    }
    total
}
