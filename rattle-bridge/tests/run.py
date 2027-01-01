"""python3 tests/run.py [RATTLE]: translates, compiles and runs every case. With a checkout of Rattle whose AnTT is
built, it also parses the translations with Rattle's reference front end."""
import concurrent.futures as cf
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from cj2rt.__main__ import build  # noqa: E402
from cj2rt.gen import translate  # noqa: E402
from cj2rt.syntax import CjError  # noqa: E402
from rust import compile_with_rustc  # noqa: E402
from small import SMALL  # noqa: E402

# Lessons that cj2rt refuses, each with a part of the reason. Any other lesson has to work.
REFUSED = {
    "04-values": "Float16", "09-Range": "iterator", "10-arrays": "VArray", "01-IO": "Console",
    "02-reading-writing-files": "ByteArrayStream", "03-Path": "Path", "04-Directories": "Directory",
    "05-regex": "Regex", "06-sorting": "Random", "07-JSON": "JsonValue", "08-Time": "DateTime",
    "09-random": "Random", "16-TCP": "TcpServerSocket", "17-UDP": "UdpSocket",
    "18-HTTP": "..", "20-effectHandlers": "effect handlers", "21-resumption": "effect handlers",
}
# Lessons whose threads print in an order that isn't fixed, so their lines are compared as a set.
UNORDERED = {"10-threads", "13-thread_variables"}
# A lesson that expects its thread to start within 10 ms. On a busy machine it may need another try.
TIMED = {"15-monitors"}
# Programs that are wrong, or that would need a guess.
WRONG = {
    "main() { let x = 1\n x = 2 }": "cannot be assigned",
    "main() { let x: Int64 = \"a\" }": "expected Int64, found String",
    "main() { println(y) }": "not declared",
    "func f(): Int64 { }\nmain() { }": "expected a value",
    "struct P { var x = 0\n func f() { x = 1 } }\nmain() { }": "only a mut function",
    "open class A {}\nclass B <: A {}\nmain() { let b: B = A() }": "expected B, found A",
    "open class A {}\nclass B <: A {}\nclass C <: A {}\nmain() { let b: B = C() }": "expected B, found C",
    "open class A {}\nclass B <: A { func f() { } }\nmain() { let a: A = B()\n a.f() }": "no supported method f",
    "class A {}\nclass B <: A {}\nmain() { }": "is not open",
    "open class A <: A {}\nmain() { }": "inherits",
    "open class A { func f() { } }\nclass B <: A { func f() { } }\nmain() { }": "cannot be overridden",
    "abstract class A { func f(): Unit }\nclass B <: A { }\nmain() { }": "B lacks a body of f of A",
    "abstract class A { func f(): Unit }\nmain() { let a = A() }": "is abstract",
    "abstract class A { func f(): Unit }\nclass B <: A { func f(): Unit { super.f() } }\nmain() { }": "is abstract",
    "abstract class A { func f(): Int64 }\nclass B <: A { func f(): String { \"\" } }\nmain() { }": "expected Int64",
    "class A { func f() { super.f() } }\nmain() { }": "outside a subclass",
    "open class A {}\nclass B<T> <: A {}\nmain() { let a: A = B<Int64>() }": "generic B",
    "func f<T>(x: T): Bool { x is String }\nmain() { }": "type parameter",
    "open class A {}\nclass B <: A {}\nfunc f(a: A, b: B) { }\nfunc f(b: B, a: A) { }\nmain() { f(B(), B()) }": "ambiguous",
    "interface I { func f(): Unit }\nclass C <: I {}\nmain() { }": "lacks f()",
    "main() { let f = spawn { x: Int64 => 1 } }": "no parameters",
    "main() { let f: Future<String> = spawn { 1 } }": "expected String, found Int64",
    "main() { synchronized(1) { } }": "needs a mutex",
    "main() { println(spawn { 1 }) }": "no toString()",
    "main() { break }": "outside a loop",
    "class C {}\nmain() { println(C()) }": "no toString()",
    "main() { let a = 1 + 2.0 }": "expected Int64, found Float64",
    "class C {}\nmain() { }\nclass C {}": "declared twice",
    "main() { try { } }": "needs a catch",
    "class C {}\nmain() { try { } catch (e: C) { } }": "not an exception",
    "main() { try { throw 1 } catch (e: Exception) { } }": "not an exception",
    "class C {}\nmain() { try (c = C()) { } }": "not a Resource",
    "class C { let x: Int64\n init() { try { x = 1 } finally { } } }\nmain() { }": "inside a try in init",
    "main() { try { } catch (e: Exception) { } handle (e: X) { } }": "effect handlers",
}
# Programs that must stop with an exception.
FAILS = {
    "main() { var x = Int64.Max\n x += 1\n println(x) }": "overflow",
    "main() { let a = [1]\n println(a[1]) }": "IndexOutOfBounds",
    "main() { let n: ?Int64 = None\n println(n.getOrThrow()) }": "NoneValue",
    "main() { println(Int8(300)) }": "Overflow",
    "main() { throw Exception(\"stop\") }": "stop",
    "main() { var z = 0\n println(1 / z) }": "divide by zero",
    "class E <: Exception { init() { super(\"mine\") } }\nmain() { throw E() }": "E: mine",
    "main() { try { throw Exception(\"on\") } catch (e: NoneValueException) { } }": "Exception: on",
    "main() { try { let a = [1]\n println(a[2]) } finally { } }": "IndexOutOfBounds",
    "let g: Int64 = Option<Int64>.None ?? throw Exception(\"early\")\nmain() { try { println(g) } catch (e: Exception) { } }":
        "early",
}


def expected(source):
    own = HERE / "expected" / f"{source.parent.name}.txt"
    if own.exists():
        return own.read_text(encoding="utf-8").splitlines()
    m = re.search(r"^// *output:? *\n((?://.*\n?)*)", source.read_text(encoding="utf-8"), re.I | re.M)
    if m is None:
        raise ValueError("no `// Output:` comment, and no file in tests/expected")
    return [line[2:].strip() for line in m.group(1).splitlines()]


def execute(folder):
    return subprocess.run([compile_with_rustc(folder)], capture_output=True, encoding="utf-8", timeout=20)


# Added to a program, these make it share objects between threads, or only treat exceptions as values, which must not change what it does.
THREADS = "\nfunc cjUnused(): Unit { spawn { } }\n"
CATCHES = "\nfunc cjUnused(): Unit { try { } finally { } }\n"


def case(source, folder, extra=""):
    name = source.parent.name if source.name == "script.cj" else source.stem
    want = expected(source) if name not in REFUSED else []
    if extra:
        folder.mkdir()
        source, text = folder / "case.cj", source.read_text(encoding="utf-8")
        source.write_text(text + extra, encoding="utf-8")
    try:
        build(source, folder)
    except CjError as e:
        if name in REFUSED and REFUSED[name] in e.msg:
            return "refused", f"{name}: {e}"
        return "FAILED", f"{name}: {e}"
    if name in REFUSED:
        return "FAILED", f"{name} should be refused"
    want = [line.strip() for line in want]
    for _ in range(5 if name in TIMED else 1):
        done = execute(folder)
        got = [line.strip() for line in done.stdout.splitlines()]
        if name in UNORDERED:
            got, want = sorted(got), sorted(want)
        if got == want:
            break
    # A lesson may end with any exit code, since main can return an integer. A panic writes to stderr.
    errors = [x for x in done.stderr.splitlines() if not x.startswith("An exception has occurred in a thread: ")]
    if got != want or errors:
        return "FAILED", f"{name}: found {got}, expected {want} {done.stderr}"
    return "passed", name


def small(name, folder, extra):
    text, want = SMALL[name]
    folder.mkdir()
    source = folder / "case.cj"
    source.write_text(text + extra, encoding="utf-8")
    build(source, folder)
    done = execute(folder)
    return ("passed" if done.stdout.strip() == want and not done.stderr else "FAILED"), f"{name}: {done}"


def wrong(text, part):
    try:
        translate(text)
    except CjError as e:
        return ("passed" if part in e.msg else "FAILED"), f"{text!r}: {e}"
    return "FAILED", f"{text!r} is accepted"


def fails(text, part, folder):
    source = folder / "case.cj"
    folder.mkdir()
    source.write_text(text, encoding="utf-8")
    build(source, folder)
    done = execute(folder)
    return ("passed" if done.returncode and part in done.stderr else "FAILED"), f"{text!r}: {done}"


def guarded(f, *args):
    try:
        return f(*args)
    except Exception as e:
        return "FAILED", f"{args[0]}: {type(e).__name__}: {str(e)[:1500]}"


def main():
    with tempfile.TemporaryDirectory() as t, cf.ThreadPoolExecutor() as pool:
        t = pathlib.Path(t)
        sources = sorted((HERE.parent.parent / "lessons").glob("*/*/script.cj")) + sorted(HERE.glob("features/*.cj"))
        jobs = {"programs": [pool.submit(guarded, case, s, t / f"case{i}") for i, s in enumerate(sources)],
                "programs, with exceptions as values": [
                    pool.submit(guarded, case, s, t / f"value{i}", CATCHES) for i, s in enumerate(sources)],
                "programs, with threads": [
                    pool.submit(guarded, case, s, t / f"thread{i}", THREADS) for i, s in enumerate(sources)],
                "small programs, in each way": [
                    pool.submit(guarded, small, n, t / f"small{i}_{j}", x)
                    for i, n in enumerate(SMALL) for j, x in enumerate(("", CATCHES, THREADS))],
                "wrong programs": [pool.submit(guarded, wrong, *w) for w in WRONG.items()],
                "failing programs": [pool.submit(guarded, fails, *w, t / f"fail{i}") for i, w in enumerate(FAILS.items())]}
        bad = 0
        for title, js in jobs.items():
            results = [j.result() for j in js]
            count = {k: sum(r[0] == k for r in results) for k in ("passed", "refused", "FAILED")}
            print(f"{title}: {count['passed']} passed, {count['refused']} refused as listed, {count['FAILED']} failed")
            for kind, text in results:
                if kind == "FAILED":
                    bad += 1
                    print("  FAILED", text)
        if len(sys.argv) > 1:
            files = [f for f in sorted(t.glob("*/src/main.rt"))] + [t / "case0/src/cj.rt", t / "thread0/src/cj.rt"]
            done = subprocess.run([HERE / "rattle_syntax.sh", sys.argv[1], *files], capture_output=True, encoding="utf-8")
            lines = done.stdout.splitlines()
            print(f"Rattle's reference parser: {sum(x.startswith('parses') for x in lines)} of {len(files)} files parse")
            if done.returncode:
                bad += 1
                print("\n".join(x for x in lines if not x.startswith("parses")), done.stderr)
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
