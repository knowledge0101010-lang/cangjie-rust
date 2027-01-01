// Threads: results, exceptions, locks, conditions and values that threads share.
import std.sync.*
import std.time.*
import std.collection.*

class Account {
    var balance: Int64
    let lock = Mutex()
    init(balance: Int64) { this.balance = balance }
    func add(n: Int64): Int64 {
        synchronized(lock) {
            if (balance + n < 0) { throw IllegalStateException("only ${balance}") }
            balance += n
            return balance
        }
    }
}
class Queue<T> {
    let items = ArrayList<T>()
    let mutex = Mutex()
    let filled: Condition
    init() {
        let made = Mutex()
        filled = synchronized(made) { made.condition() }
    }
}
interface Task { func run(): Int64 }
class Square <: Task {
    let n: Int64
    init(n: Int64) { this.n = n }
    public func run(): Int64 { n * n }
}
struct Point { var x = 1 }

var total = 0
let hits = AtomicInt64(0)

func firstBig(xs: Array<Int64>, m: Mutex): Int64 {
    for (x in xs) {
        synchronized(m) {
            if (x < 5) { continue }
            return x
        }
    }
    0
}

main() {
    // Results of each kind of value
    let tasks: Array<Task> = [Square(2), Square(3), Square(4)]
    let futures = ArrayList<Future<Int64>>()
    for (t in tasks) { futures.add(spawn { t.run() }) }
    for (f in futures) { print("${f.get()} ") }
    println()
    let p = spawn { var q = Point(); q.x = 7; (q, Some("s")) }
    let (q, s) = p.get()
    println("${q.x} ${s}")

    // A lock makes each change whole
    let account = Account(0)
    let m = Mutex()
    let workers = ArrayList<Future<Unit>>()
    var local = 0
    for (_ in 0..8) {
        workers.add(spawn {
            for (_ in 0..500) {
                account.add(1)
                hits.fetchAdd(2)
                synchronized(m) { total += 1; local += 1 }
            }
        })
    }
    for (w in workers) { w.get() }
    println("${account.balance} ${hits.load()} ${total} ${local}")

    // An exception of a thread is thrown again by get, each time, and gives up its lock
    let broke = spawn { account.add(-9999) }
    for (_ in 0..2) {
        try { println(broke.get()) } catch (e: IllegalStateException) { println(e.message) }
    }
    println(account.add(1))

    // Who holds a mutex
    try { m.unlock() } catch (e: IllegalSynchronizationStateException) { println("not held") }
    m.lock()
    m.lock()
    println(spawn { m.tryLock() }.get())
    m.unlock()
    println(spawn { m.tryLock() }.get())
    m.unlock()
    println(spawn { if (m.tryLock()) { m.unlock(); true } else { false } }.get())
    println(firstBig([1, 2, 8, 9], m))
    println(spawn { if (m.tryLock()) { m.unlock(); true } else { false } }.get())

    // A producer and consumers
    let monitor = Monitor()
    let queue = ArrayList<Int64>()
    let consumers = ArrayList<Future<Int64>>()
    for (_ in 0..3) {
        consumers.add(spawn {
            var sum = 0
            while (true) {
                let item = synchronized(monitor) {
                    monitor.waitUntil({ => queue.size > 0 })
                    queue.remove(0)
                }
                if (item < 0) { break }
                sum += item
            }
            sum
        })
    }
    for (i in 1..=100) { synchronized(monitor) { queue.add(i); monitor.notify() } }
    for (_ in 0..3) { synchronized(monitor) { queue.add(-1); monitor.notifyAll() } }
    var sum = 0
    for (c in consumers) { sum += c.get() }
    println(sum)

    // Conditions of a mutex, and waits that end
    m.lock()
    let c = m.condition()
    println(c.wait(timeout: 5 * Duration.millisecond))
    println(c.waitUntil({ => false }, timeout: Duration.millisecond * 5))
    m.unlock()
    try { c.notify() } catch (e: Exception) { println("no lock") }
    var ready = false
    let waiter = spawn { synchronized(m) { while (!ready) { c.wait() }; "woken" } }
    synchronized(m) { ready = true; c.notifyAll() }
    println(waiter.get())

    // Limits, polling and cancelling
    let gate = Mutex()
    gate.lock()
    let slow = spawn { gate.lock(); gate.unlock(); 5 }
    println(slow.tryGet().isNone())
    try { slow.get(Duration.millisecond * 5) } catch (e: TimeoutException) { println("timeout") }
    gate.unlock()
    println(slow.get(Duration.minute))
    println(slow.tryGet().getOrThrow())
    let polite = spawn {
        while (!Thread.currentThread.hasPendingCancellation) { sleep(Duration.millisecond) }
        "stopped"
    }
    polite.cancel()
    println(polite.get())
    println(polite.thread.id == Thread.currentThread.id)

    // Values of one thread, and of all
    let mine = ThreadLocal<String>()
    mine.set("main")
    println(spawn { let before = mine.get().isNone(); mine.set("other"); before }.get())
    println(mine.get().getOrThrow())
    mine.set(None)
    println(mine.get().isNone())
    let flag = AtomicBool(false)
    println("${flag.compareAndSwap(false, true)} ${flag.compareAndSwap(false, true)} ${flag.swap(false)}")
    let bits = AtomicUInt8(12)
    println("${bits.fetchOr(3)} ${bits.fetchSub(1)} ${bits.load()}")
    let current = AtomicReference(account)
    println(spawn { current.load().balance }.get())
    println(Duration.second + Duration.millisecond > Duration.second)
}
// Output:
// 4 9 16
// 7 Some(s)
// 4000 8000 4000 4000
// only 4000
// only 4000
// 4001
// not held
// false
// false
// true
// 8
// true
// 5050
// false
// false
// no lock
// woken
// true
// timeout
// 5
// 5
// stopped
// false
// true
// main
// true
// true false true
// 12 15 14
// 4001
// true
