// Exceptions of a class with subclasses, caught with all that the class has.
abstract class Failure <: Exception {
    let code: Int64
    init(code: Int64, message: String) {
        super(message)
        this.code = code
    }
    public func advice(): String
    public open func toString(): String { "${code}: ${message}" }
}
open class Lost <: Failure {
    let key: String
    init(key: String) {
        super(404, "no ${key}")
        this.key = key
    }
    public open func advice(): String { "look for ${key}" }
}
class Gone <: Lost {
    init(key: String) { super(key) }
    public override func advice(): String { "forget it, or " + super.advice() }
}
class Busy <: Failure {
    init() { super(503, "busy") }
    public func advice(): String { "wait" }
}
class Other <: Exception { init(message: String) { super(message) } }

func make(n: Int64): Failure {
    match (n) {
        case 0 => Lost("a")
        case 1 => Gone("b")
        case _ => Busy()
    }
}
func run(n: Int64): String {
    try {
        if (n == 3) { throw Other("x") }
        throw make(n)
    } catch (e: Gone) {
        return "gone ${e.key}"
    } catch (e: Lost | Busy) {
        return "${e.code} ${e.advice()} ${e is Lost} ${(e as Lost)?.key ?? "-"}"
    } catch (e: Exception) {
        return "${e is Failure} ${(e as Other).isSome()} ${e.message}"
    }
}
main() {
    for (i in 0..4) { println(run(i)) }
    for (i in 0..3) {
        try { try { throw make(i) } catch (e: Failure) { println(e.advice()); throw e } } catch (e: Exception) {
            println("${e} ${(e as Failure).getOrThrow().code} ${e is Lost}")
            match (e) {
                case g: Gone => println("gone ${g.key}")
                case f: Failure => println("failure ${f.code}")
                case _ => println("?")
            }
        }
    }
}
// Output:
// 404 look for a true a
// gone b
// 503 wait false -
// false true x
// look for a
// 404: no a 404 true
// failure 404
// forget it, or look for b
// 404: no b 404 true
// gone b
// wait
// 503: busy 503 false
// failure 503
