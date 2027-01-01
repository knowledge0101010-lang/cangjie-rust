"""Small programs about subclasses, each with its output."""
SMALL = {
'threads':('''open class J { open func run(): Int64 { 1 } }
class K <: J { override func run(): Int64 { 2 } }
main() { let js: Array<J> = [J(), K()]
 for (j in js) { println(spawn { j.run() }.get()) }
 let r = AtomicReference<J>(K())
 println(r.load().run()) }''','1\n2\n2'),
'empty abstract':('''abstract class A { var x = 1
 func f(): Int64 }
func g(a: A): Int64 { a.x = 2
 a.f() + a.x }
main() { println("ok") }''','ok'),
'mid abstract':('''abstract class A { func f(): Int64 }
abstract class B <: A { func g(): Int64 { f() + 1 } }
class C <: B { func f(): Int64 { 5 } }
main() { let b: B = C()
 let a: A = b
 println("${b.g()} ${a.f()} ${a is B} ${a is C}") }''','6 5 true true'),
'generic method':('''open class A { open func pick<T>(a: T, b: T): T { a } }
class B <: A { override func pick<U>(a: U, b: U): U { b } }
main() { let a: A = B()
 println(a.pick<Int64>(1, 2)); println(a.pick("x", "y")); println(A().pick(1, 2)) }''','2\ny\n1'),
'ext after':('''open class A { }
class B <: A { }
interface H { func hi(): String }
extend A <: H { public func hi(): String { "hi" } }
main() { let h: H = B()
 println(h.hi()); println(h is B) 
 println(h is A) }''','hi\ntrue\ntrue'),
'generic iface':('''interface S { func s(): Int64 }
class Box<T> <: S { let v: T
 init(v: T) { this.v = v }
 func s(): Int64 { 1 } }
main() { let s: S = Box(3)
 println("${s is Box<Int64>} ${s is Box<String>}")
 match (s) { case b: Box<Int64> => println(b.v)
 case _ => println("no") } }''','true false\n3'),
'prim iface':('''interface S { func s(): Int64 }
extend Int64 <: S { public func s(): Int64 { this } }
class C <: S { func s(): Int64 { 9 } }
main() { let xs: Array<S> = [4, C()]
 for (x in xs) { match (x) { case n: Int64 => println(n + 1)
 case c: C => println(c.s())
 case _ => println("?") } } }''','5\n9'),
'por':('''open class A {}
class B <: A {}
class C <: A {}
class D <: A {}
func f(a: A): Int64 { match (a) { case _: B | _: C => 1
 case _ => 2 } }
main() { println("${f(B())} ${f(C())} ${f(D())} ${f(A())}") }''','1 1 2 2'),
'option nested':('''open class A { open func n(): Int64 { 1 } }
class B <: A { override func n(): Int64 { 2 } }
func f(a: ?A): Int64 { if (let Some(x) <- a) { x.n() } else { 0 } }
main() { println("${f(B())} ${f(A())} ${f(None)}")
 let t: (A, Int64) = (B(), 3)
 match (t) { case (b: B, n) => println(b.n() + n)
 case _ => println("?") } }''','2 1 0\n5'),
'static in inherited':('''open class A { static let k = 7
 static func s(): Int64 { k }
 func f(): Int64 { k + s() } }
class B <: A { static func s(): Int64 { 100 } 
 func g(): Int64 { k + s() } }
main() { let b = B()
 println("${b.f()} ${b.g()} ${B.s()} ${A.s()} ${B.k}") }''','14 107 100 7 7'),
'covariant this':('''open class A { open func me(): A { this }
 func two(): A { me().me() } }
class B <: A { override func me(): B { this } 
 func only(): Int64 { 3 } }
main() { let b = B()
 println(b.me().only())
 let a: A = b
 println(a.two() is B) 
 let f = { => a.me() }
 println(f() is B) }''','3\ntrue\ntrue'),
'super two up':('''open class A { open prop p: Int64 { get() { 1 } }
 open func f(n: Int64): Int64 { n } 
 open func f(s: String): Int64 { 50 } }
open class B <: A { }
class C <: B { override prop p: Int64 { get() { super.p + 10 } }
 override func f(n: Int64): Int64 { super.f(n) * 2 + super.f("x") + super.p } }
main() { let a: A = C()
 println("${a.p} ${a.f(4)}") }''','11 59'),
'by reference':('''open class N { var v = 0
 var next: ?N = None }
class M <: N { }
main() { let m = M()
 let n: N = m
 n.next = m
 n.v = 5
 println(m.next.getOrThrow().v)
 m.next = None
 println(n.next.isNone()) }''','5\ntrue'),
'operators':('''abstract class E { operator func +(o: E): E { Sum(this, o) }
 func v(): Int64 }
class Num <: E { let n: Int64
 init(n: Int64) { this.n = n }
 func v(): Int64 { n } }
class Sum <: E { let a: E
 let b: E
 init(a: E, b: E) { this.a = a
 this.b = b }
 func v(): Int64 { a.v() + b.v() } }
main() { println((Num(1) + Num(2) + Num(3)).v()) }''','6'),
'hangul':('''open class 동물 { open func 소리(): String { "?" } }
class 개 <: 동물 { override func 소리(): String { "멍" } }
main() { let a: 동물 = 개()
 println(a.소리()) 
 println(a is 개) }''','멍\ntrue'),
'sealed':('''sealed abstract class A { func f(): Int64 }
class B <: A { func f(): Int64 { 1 } }
main() { let a: A = B()
 println(a.f()) }''','1'),
'for cond as':('''open class A {}
class B <: A { let z = 4 }
main() { let a: A = B()
 if (let Some(b) <- (a as B)) { println(b.z) }
 if (a is B && !(a is Int64)) { println("b") } }''','4\nb'),
}
