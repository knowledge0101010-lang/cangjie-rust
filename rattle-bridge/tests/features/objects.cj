// Overridden methods, base constructors, value and reference types, statics.
open class Account {
    static var made = 0
    let owner: String
    var balance = 0
    public init(owner: String) {
        this.owner = owner
        Account.made += 1
    }
    public open func fee(): Int64 { 1 }
    public func withdraw(n: Int64): Bool {
        let cost = n + fee()
        if (cost > balance) { return false }
        balance -= cost
        return true
    }
}

class Premium <: Account {
    public init(owner: String, start: Int64) {
        super(owner)
        balance = start
    }
    public override func fee(): Int64 { 0 }
}

struct Point {
    public var x = 0
    public mut func move(by: Int64): Unit { x += by }
}

class Holder { var at = Point() }

class Pair<A, B> {
    Pair(let first: A, let second: B) {}
    func swapped(): Pair<B, A> { Pair<B, A>(second, first) }
}

let greeting = "hi"
var hits = 0

func hit() { hits++ }

main() {
    let p = Premium("Ann", 10)
    println("${p.withdraw(10)} ${p.balance} ${p.owner}")
    let a = Account("Bob")
    println("${a.withdraw(0)} ${Account.made}")

    var q = Point()
    let old = q
    q.move(5)
    println("${old.x} ${q.x}")
    let h = Holder()
    let same = h
    same.at.move(3)
    println(h.at.x)

    let s = Pair<Int64, String>(1, "one").swapped()
    println("${s.first} ${s.second}")
    hit()
    hit()
    println("${greeting} ${hits}")
}
// Output:
// true 0 Ann
// false 2
// 0 5
// 3
// one 1
// hi 2
