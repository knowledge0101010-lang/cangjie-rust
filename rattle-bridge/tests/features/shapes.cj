// Interfaces as values, default methods, properties and operators.
interface Shape {
    prop name: String
    func area(): Float64
    func describe(): String {
        "${name}: ${area()}"
    }
}

struct Square <: Shape {
    Square(let side: Float64) {}
    public prop name: String { get() { "square" } }
    public func area(): Float64 { side * side }
}

class Circle <: Shape & ToString {
    var radius: Float64
    public init(r: Float64) { radius = r }
    public prop name: String { get() { "circle" } }
    public prop diameter: Float64 {
        get() { radius * 2.0 }
        set(v) { radius = v / 2.0 }
    }
    public func area(): Float64 { 3.0 * radius ** 2 }
    public func toString(): String { "Circle(${radius})" }
}

struct Vec2 {
    Vec2(let x: Int64, let y: Int64) {}
    public operator func +(o: Vec2): Vec2 { Vec2(x + o.x, y + o.y) }
    public operator func ==(o: Vec2): Bool { x == o.x && y == o.y }
}

func total(shapes: Array<Shape>): Float64 {
    var sum = 0.0
    for (s in shapes) {
        sum += s.area()
    }
    sum
}

main() {
    let c = Circle(1.0)
    let shapes: Array<Shape> = [Square(2.0), c]
    println(total(shapes))
    c.diameter = 4.0 // The array holds the same object.
    println(total(shapes))
    for (s in shapes) {
        println(s.describe())
    }
    println("${c} ${c.diameter}")
    let v = Vec2(1, 2) + Vec2(3, 4)
    println("${v.x} ${v.y} ${v == Vec2(4, 6)}")
}
// Output:
// 7.000000
// 16.000000
// square: 4.000000
// circle: 12.000000
// Circle(2.000000) 4.000000
// 4 6 true
