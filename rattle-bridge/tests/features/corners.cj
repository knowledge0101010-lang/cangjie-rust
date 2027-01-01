// Order of evaluation, recursion in generic types, and other corners.
import std.collection.*
class Counter {
    var n = 0
    public func next(): Int64 { n += 1
        return n }
}
class Node<T> { 
    var kids = ArrayList<Node<T>>()
    Node(let v: T) {}
    public func add(k: Node<T>): Unit { kids.append(k) }
}
func depth<T>(n: Node<T>): Int64 {
    var best = 0
    for (k in n.kids) { best = max(best, depth(k)) }
    return best + 1
}
interface Greeter { func hi(): String }
extend String <: Greeter { public func hi(): String { "hi " + this } }
enum Opt<T> { | Has(T) | Empty
  func or(d: T): T { match (this) { case Has(x) => x
     case Empty => d } } }
func makeAdder(k: Int64): (Int64) -> Int64 { { x => x + k } }
func early(x: Int64): String {
    for (i in 0..10) { if (i * i > x) { return "found ${i}" } }
    "none"
}
main() {
    let c = Counter()
    c.n = c.next() + c.n + c.next()
    println(c.n)
    let a = [c.next(), c.next()]
    a[a[0] - a[0]] += c.next()
    println(a)
    let r = Node<String>("r"); r.add(Node<String>("k")); println(depth(r))
    let g: Greeter = "Ann"
    println(g.hi())
    println(Opt<Int64>.Has(3).or(4))
    let e: Opt<Int64> = Empty
    println(e.or(4))
    println(makeAdder(3)(4))
    println(early(20)); println(early(2000))
    var total = 0
    let bump = { k: Int64 => total += k }
    bump(2); bump(3)
    println(total)
    let t = (1, ("x", true))
    let (p, (q, z)) = t
    println("${p} ${q} ${z} ${t[1][0]}")
    let m = HashMap<String, ArrayList<Int64>>()
    m.put("k", ArrayList<Int64>())
    m["k"].append(7)
    println(m)
    var i = 3
    do { print("${i} "); i-- } while (i > 0)
    println()
    println(-7 / 2); println(-7 % 2); println(2 ** 10); println(1 << 4 | 1)
    let s = "a" + match (i) { case 0 => "zero" case _ => "other" }
    println(s)
    let n = if (i == 0) { 10 } else { 20 }
    println(n + (if (n > 5) { 1 } else { 2 }))
    println("braces {} ${"nested ${n}"}")
}
// Output:
// 4
// [12, 6]
// 2
// hi Ann
// 3
// 4
// 7
// found 5
// none
// 5
// 1 x true x
// [(k, [7])]
// 3 2 1 
// -3
// -1
// 1024
// 17
// azero
// 11
// braces {} nested 10
