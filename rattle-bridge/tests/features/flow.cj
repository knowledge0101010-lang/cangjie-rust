// Pipelines, extensions, closures over variables, options and named parameters.
import std.collection.*

extend Int64 {
    func squared(): Int64 { this * this }
}

extend String {
    func shout(): String { toAsciiUpper() + "!" }
}

func inc(x: Int64): Int64 { x + 1 }
func scale(x: Int64, by!: Int64 = 2): Int64 { x * by }

enum Tree {
    | Leaf
    | Node(Tree, Int64, Tree)

    func sum(): Int64 {
        match (this) {
            case Leaf => 0
            case Node(l, v, r) => l.sum() + v + r.sum()
        }
    }
}

func insert(t: Tree, v: Int64): Tree {
    match (t) {
        case Leaf => Node(Leaf, v, Leaf)
        case Node(l, x, r) where v < x => Node(insert(l, v), x, r)
        case Node(l, x, r) => Node(l, x, insert(r, v))
    }
}

func walk(t: Tree, visit: (Int64) -> Unit): Unit {
    if (let Node(l, v, r) <- t) {
        walk(l, visit)
        visit(v)
        walk(r, visit)
    }
}

func sign(x: Int64): String {
    match {
        case x < 0 => "negative"
        case x == 0 => "zero"
        case _ => "positive"
    }
}

main() {
    println(3 |> inc |> inc)
    let f = inc ~> { x: Int64 => x.squared() }
    println(f(4))
    println("hey".shout())
    println("${scale(5)} ${scale(5, by: 3)}")

    var t: Tree = Leaf
    for (v in [5, 2, 8, 1]) {
        t = insert(t, v)
    }
    var seen = 0
    let order = ArrayList<Int64>()
    walk(t) { v =>
        seen += 1
        order.append(v)
    }
    println("${order} ${seen} ${t.sum()}")

    let ages = HashMap<String, Int64>([("Ann", 31)])
    println("${ages.get("Ann") ?? 0} ${ages.get("Bob") ?? -1}")
    let none: ?String = None
    println(none?.size ?? 7)
    println("${sign(-4)} ${sign(0)} ${sign(9)}")

    var i = 0
    while (true) {
        i++
        if (i == 2) { continue }
        if (let Some(v) <- ages.get("Ann") && i > 3) {
            println("stop ${i} ${v}")
            break
        }
    }
    let grid = Array<Array<Int64>>(2, { r => Array<Int64>(3, { c => r * 3 + c }) })
    grid[1][2] += 10
    println(grid)
    let view = grid[0][1..3]
    view[0] = 99 // A slice shares its elements.
    println(grid[0])
}
// Output:
// 5
// 25
// HEY!
// 10 15
// [1, 2, 5, 8] 4 16
// 31 -1
// 7
// negative zero positive
// stop 4 31
// [[0, 1, 2], [3, 4, 15]]
// [0, 99, 2]
