// Values of a base class: dispatch, abstract classes, super, type tests and casts.
import std.collection.*

interface Named {
    func name(): String
    func greet(): String { "I am ${name()}" }
}
interface Pet { func owner(): String }

abstract class Animal <: Named & ToString {
    static var made = 0
    static func count(): Int64 { made }
    protected var energy = 10
    let id: Int64
    init() {
        made += 1
        id = made
    }
    public func sound(): String
    public open func legs(): Int64 { 4 }
    prop size: Int64
    mut prop mood: String
    // Uses the version of the exact class, from a method that is only declared here
    public func describe(): String { "${name()} says ${sound()} on ${legs()} legs, size ${size}" }
    public func tire(n: Int64): Animal {
        energy -= n
        this
    }
    public func meet(other: Animal): String { meeting(this, other) }
    public func total(): Int64 { count() + Animal.count() }
    public open func toString(): String { "#${id} ${name()}" }
}
open class Dog <: Animal & Pet {
    var tricks = ArrayList<String>()
    var feeling = "calm"
    init() { super() }
    public func name(): String { "Dog" }
    public open func sound(): String { "woof" }
    prop size: Int64 { get() { 5 } }
    mut prop mood: String {
        get() { feeling }
        set(v) { feeling = v }
    }
    public func owner(): String { "Kim" }
    public open func play(a: Animal): String { "Dog plays with any" }
    public open func twin(): Animal { Dog() }
}
class Puppy <: Dog {
    public override func sound(): String { super.sound() + "!" }
    public override func legs(): Int64 { super.legs() - 1 }
    // Another overload, beside the one from above
    public func play(d: Dog): String { "Puppy plays with a dog" }
    public override func twin(): Puppy { Puppy() }
    public override func toString(): String { "small " + super.toString() }
    public func later(): () -> String { { => "${super.sound()} ${this.sound()}" } }
}
class Bird <: Animal {
    var feeling = "free"
    public func name(): String { "Bird" }
    public func sound(): String { "tweet" }
    public override func legs(): Int64 { 2 }
    prop size: Int64 { get() { energy / 5 } }
    mut prop mood: String { get() { feeling } set(v) { feeling = v } }
}

func meeting(a: Animal, b: Animal): String { "${a} meets ${b}" }
func kind(a: Animal): String { "any" }
func kind(d: Dog): String { "dog" }
func kind(p: Pet): Int64 { 0 }

// A global function, and a method of the same name that only a subclass has
func label(): String { "global" }
open class Top {
    public func show(): String { label() }
    public open func who(): String { "top" }
    public func chain(): String { "chain of ${who()}" }
}
open class Middle <: Top {
    public override func who(): String { "middle of " + super.who() }
}
class Bottom <: Middle {
    public func label(): String { "method" }
    public override func who(): String { "bottom of " + super.who() }
}

func look(a: Animal): String {
    match (a) {
        case p: Puppy => "puppy with ${p.tricks.size}"
        case d: Dog where d.tricks.size > 1 => "clever dog"
        case _: Dog => "dog"
        case n: Named => "named ${n.name()}"
        case _ => "?"
    }
}

extend Animal {
    func twice(): String { "${sound()} ${sound()}" }
}

main() {
    let animals: Array<Animal> = [Dog(), Puppy(), Bird()]
    for (a in animals) { println("${a.describe()}; ${a.greet()}; ${look(a)}; ${a.twice()}") }
    println("${animals[1]} ${Animal.made} ${Dog.count()} ${animals[0].total()}")

    // One object, seen through several types
    let dog = Dog()
    let same: Animal = dog
    same.tire(3).tire(4)
    same.mood = "happy"
    dog.tricks.add("sit")
    dog.tricks.add("roll")
    println("${dog.energy} ${same.energy} ${dog.mood} ${look(same)}")
    println(same.meet(animals[2]))

    // is and as
    println("${same is Dog} ${same is Puppy} ${same is Bird} ${same is Animal} ${same is Pet} ${animals[2] is Pet}")
    if (let Some(d) <- same as Dog) { d.tricks.clear() }
    println("${dog.tricks.size} ${(same as Bird).isNone()} ${(animals[1] as Dog).getOrThrow()}")
    let pet: Pet = dog
    println("${pet is Dog} ${pet is Puppy} ${pet is Animal} ${(pet as Named).getOrThrow().greet()}")
    let named: Named = animals[1]
    println("${named is Puppy} ${named is Bird} ${(named as Animal).getOrThrow().describe()}")
    println("${1 is Int64} ${1 is String} ${(1 as Int64).getOrThrow()} ${(1 as String).isNone()}")

    // Overloads: the nearest class wins, also among those from above
    let puppy = Puppy()
    println("${kind(Bird())} ${kind(same)} ${puppy.play(dog)}; ${puppy.play(Bird())}")
    let asDog: Dog = puppy
    println("${asDog.play(dog)} ${asDog.twin() is Puppy} ${puppy.twin().legs()} ${asDog.twin().legs()}")
    println(puppy.later()())

    // super goes up from where it is written
    let tops = ArrayList<Top>()
    tops.add(Bottom())
    tops.add(Middle())
    tops.add(Top())
    for (t in tops) { println("${t.chain()}, ${t.show()}") }

    let zoo = HashMap<String, Animal>()
    zoo["a"] = Bird()
    var maybe: ?Animal = Puppy()
    println("${zoo["a"].name()} ${maybe?.sound() ?? "none"}")
    maybe = None
    println(maybe.isNone())
    let pick: Animal = if (Animal.count() > 3) { Dog() } else { Bird() }
    println(pick.name())
}
// Output:
// Dog says woof on 4 legs, size 5; I am Dog; dog; woof woof
// Dog says woof! on 3 legs, size 5; I am Dog; puppy with 0; woof! woof!
// Bird says tweet on 2 legs, size 2; I am Bird; named Bird; tweet tweet
// small #2 Dog 3 3 6
// 3 3 happy clever dog
// #4 Dog meets #3 Bird
// true false false true true false
// 0 true small #2 Dog
// true false true I am Dog
// true false Dog says woof! on 3 legs, size 5
// true false 1 true
// any any Puppy plays with a dog; Dog plays with any
// Dog plays with any true 3 3
// woof woof!
// chain of bottom of middle of top, global
// chain of middle of top, global
// chain of top, global
// Bird woof!
// true
// Dog
