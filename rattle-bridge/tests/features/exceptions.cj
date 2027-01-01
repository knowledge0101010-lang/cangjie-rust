// try, catch and finally: what is caught, by whom, and what runs on each way out.
open class AppError <: Exception {
    let code: Int64
    init(code: Int64, message: String) {
        super(message)
        this.code = code
    }
}
class NotFound <: AppError {
    let key: String
    init(key: String) {
        super(404, "no ${key}")
        this.key = key
    }
}
class Custom <: Exception {
    public override prop message: String { get() { "computed" } }
    public override func toString(): String { "<Custom>" }
}
class Door <: Resource {
    let name: String
    var open: Bool = true
    init(name: String) { this.name = name; println("open ${name}") }
    public func isClosed(): Bool { !open }
    public func close(): Unit { open = false; println("close ${name}") }
}
interface Shape { func area(): Int64 }
class Square <: Shape {
    let side: Int64
    init(side: Int64) {
        if (side < 0) { throw IllegalArgumentException("side ${side}") }
        this.side = side
    }
    public func area(): Int64 { side * side }
}
struct Counter {
    var n: Int64 = 0
    mut func bump(fail: Bool) { n += 1; if (fail) { throw Exception("bumped") } }
}
class Holder { var counter = Counter() }

func find(key: String): Int64 { if (key == "a") { 1 } else { throw NotFound(key) } }

func builtin(which: Int64): String {
    let a = [1, 2, 3]
    let zero = a[0] - 1
    try {
        let n = match (which) {
            case 0 => a[3]
            case 1 => a[0] / zero
            case 2 => Int64.Max + a[0]
            case 3 => Int64(Int8(a[2] * 100))
            case 4 => Option<Int64>.None.getOrThrow()
            case 5 => HashMap<String, Int64>()["x"]
            case 6 => -Int64.Min * a[0]
            case 7 => Int64(a[1..9].size)
            case 8 => throw TimeoutException()
            case _ => a[2]
        }
        return "value ${n}"
    } catch (e: OverflowException) {
        return "overflow"
    } catch (e: ArithmeticException) {
        return "arithmetic"
    } catch (e: IndexOutOfBoundsException | NoneValueException) {
        return if (e is NoneValueException) { "none" } else { "index" }
    } catch (e: Exception) {
        return e.toString()
    }
}

func ways(k: Int64): Int64 {
    try {
        if (k == 0) { return 10 }
        if (k == 1) { throw Exception("one") }
        println("body")
    } catch (e: Exception) {
        println("caught ${e.message}")
        return 20
    } finally {
        println("finally ${k}")
    }
    30
}

func overridden(): Int64 {
    try { throw Exception("lost") } finally { return 7 }
}

func apply(f: (Int64) -> Int64, x: Int64): Int64 { f(x) }

main() {
    // By class, and by a class above it
    try { println(find("a")); println(find("b")); println("never") } catch (e: NotFound) {
        println("${e.code} ${e.key} ${e.message}")
    }
    try { find("c") } catch (e: AppError) { println(e.message) }
    try { throw Custom() } catch (e: Exception) { println("${e} ${e.message}") }
    for (i in 0..10) { println("${i} ${builtin(i)}") }

    // finally runs on every way out, and its own way out wins
    for (k in 0..3) { println(ways(k)) }
    println(overridden())
    var seen = 0
    for (i in 0..5) {
        try {
            if (i == 1) { continue }
            if (i == 3) { break }
            seen += 10
        } finally { seen += 1 }
    }
    println(seen)

    // Nested, and thrown on from a catch
    try {
        try { throw IllegalStateException("inner") }
        catch (e: NoneValueException) { println("wrong") }
        finally { println("unwinding") }
    } catch (e: IllegalStateException) { println(e) }
    try {
        try { find("d") } catch (e: Exception) { println("again"); throw e } finally { println("and finally") }
    } catch (e: NotFound) { println("same ${e.key}") }

    // As a value
    let n = try { find("e") } catch (_: Exception) { -1 } finally { println("value") }
    println(n)
    let e: Exception = NotFound("f")
    println(e.message)

    // Through closures, constructors, interfaces and methods that change a struct
    let half = { x: Int64 => if (x % 2 == 1) { throw Exception("odd ${x}") }; x / 2 }
    println(try { apply(half, 8) + apply(half, 3) } catch (e: Exception) { println(e.message); 0 })
    try { let s: Shape = Square(3); println(s.area()); Square(-1) } catch (e: Exception) { println(e) }
    println(try { Array<Int64>(3, { i => 6 / (2 - i) })[0] } catch (e: ArithmeticException) { -2 })
    let holder = Holder()
    try { holder.counter.bump(true) } catch (_: Exception) { }
    println(holder.counter.n)
    let list = ArrayList<Int64>([1, 2, 3])
    try { for (x in list) { list.add(x) } } catch (e: ConcurrentModificationException) { println("modified ${list.size}") }

    // Resources close in reverse order, before the catch
    try (a = Door("a"), b = Door("b")) {
        println("inside ${a.name}${b.name}")
        throw Exception("slam")
    } catch (e: Exception) { println(e.message) } finally { println("done") }
    try (c = Door("c")) { c.close() }

    let later: Int64
    try { later = find("a") } finally { println("set") }
    println(later)
    var either: Int64
    try { either = find("z") } catch (_: Exception) { either = -5 }
    either += 1
    println(either)
}
// Output:
// 1
// 404 b no b
// no c
// <Custom> computed
// 0 index
// 1 arithmetic
// 2 overflow
// 3 overflow
// 4 none
// 5 none
// 6 overflow
// 7 index
// 8 TimeoutException
// 9 value 3
// finally 0
// 10
// caught one
// finally 1
// 20
// body
// finally 2
// 30
// 7
// 24
// unwinding
// IllegalStateException: inner
// again
// and finally
// same d
// value
// -1
// no f
// odd 3
// 0
// 9
// IllegalArgumentException: side -1
// -2
// 1
// modified 4
// open a
// open b
// inside ab
// close b
// close a
// slam
// done
// open c
// close c
// set
// 1
// -4
