"""Type inference and generation of Rattle, in its Rust dialect.

Representation:
  class      a handle `C(Rc<RefCell<CData>>)`, so that copies share the object
  struct     a Rust struct, cloned wherever Cangjie copies it
  interface  a trait, with values as `Box<dyn I>`
  enum       a Rust enum, whose fields of enum type are boxed
  function   `Rc<dyn Fn(..) -> R>`, or a plain `fn` where it captures nothing
  variable   a local, or `Shared<T>` if a closure captures it and it is a `var`, or `Shared<Option<T>>` if it gets its
             first value inside a `try`, since Rust can't see that it has one after that
  exception  in a program that catches, `cj::Thrown` in an `Err`; each function gives a Result, and `may` passes an
             error on to the `try` around it or to the caller. In any other program, a panic.
  subclasses a value of a class that has any, or is abstract, is an enum of the exact classes that it may have
  threads    a program that uses them has `Arc` for `Rc` and a lock for `RefCell`, and always gives Results, since an
             exception ends only its thread
Anything else is refused with CjError. Nothing is translated by guess.
"""
import re
from .syntax import CjError, N, lex, parse

INTS = {"Int8": "i8", "Int16": "i16", "Int32": "i32", "Int64": "i64",
        "UInt8": "u8", "UInt16": "u16", "UInt32": "u32", "UInt64": "u64"}
FLOATS = {"Float32": "f32", "Float64": "f64"}
PRIM = {**INTS, **FLOATS, "Bool": "bool", "Rune": "char", "String": "String", "Unit": "()", "Nothing": "!",
        "Range": "cj::CjRange"}
CONT = {"Array": "cj::CjArray", "ArrayList": "cj::CjList", "HashMap": "cj::CjMap", "HashSet": "cj::CjSet",
        "Option": "Option"}
COPY = {*INTS, *FLOATS, "Bool", "Rune", "Unit", "Nothing", "Range", "Duration"}
UNIT, NEVER, I64, BOOL, STR, F64 = ("Unit",), ("Nothing",), ("Int64",), ("Bool",), ("String",), ("Float64",)
RUST_WORDS = set("""as async await box dyn fn impl loop mod move pub ref self Self trait unsafe use where yield gen crate
extern abstract become do final macro override priv typeof unsized virtual try static struct enum type const
ghost requires ensures prove String Some None Ok Err Box Vec Option Clone""".split())
SUFFIX = {"i8": "Int8", "i16": "Int16", "i32": "Int32", "i64": "Int64", "u8": "UInt8", "u16": "UInt16",
          "u32": "UInt32", "u64": "UInt64", "f32": "Float32", "f64": "Float64"}
BOUNDS = {"Comparable": "PartialOrd", "Equatable": "PartialEq", "Hashable": "Eq + std::hash::Hash",
          "ToString": "cj::CjShow"}
OPNAMES = {"+": "add", "-": "sub", "*": "mul", "/": "div", "%": "rem", "==": "eq", "!=": "ne", "<": "lt", ">": "gt",
           "<=": "le", ">=": "ge", "**": "pow", "!": "not", "&": "and", "|": "or", "^": "xor", "<<": "shl", ">>": "shr",
           "[]": "index"}
PRELUDE = """
interface Iterator<T> { func next(): Option<T> }
interface Iterable<T> { func iterator(): Iterator<T> }
interface Resource { func isClosed(): Bool
 func close(): Unit }
open class CjException <: ToString {
    let cjMessage: String
    init() { cjMessage = "" }
    init(message: String) { cjMessage = message }
    prop message: String { get() { cjMessage } }
    func getClassName(): String { "Exception" }
    func toString(): String { if (message.isEmpty()) { getClassName() } else { "${getClassName()}: ${message}" } }
}
"""
# The standard exceptions, each with the class above it.
EXC = {"Exception": None, "ArithmeticException": "Exception", "OverflowException": "ArithmeticException",
       "IllegalArgumentException": "Exception", "IllegalFormatException": "IllegalArgumentException",
       "IllegalStateException": "Exception", "IndexOutOfBoundsException": "Exception",
       "NegativeArraySizeException": "Exception", "NoneValueException": "Exception", "TimeoutException": "Exception",
       "UnsupportedException": "Exception", "IllegalSynchronizationStateException": "Exception",
       "ConcurrentModificationException": "Exception"}
# Classes of the libraries for threads and time: how many type arguments they take, and their Rust form.
LIB = {"Future": (1, "cj::CjFuture"), "ThreadLocal": (1, "cj::CjThreadLocal"), "AtomicReference": (1, "cj::CjAtomic"),
       "AtomicBool": (0, "cj::CjAtomic<bool>"), **{f"Atomic{k}": (0, f"cj::CjAtomic<{v}>") for k, v in INTS.items()},
       "Mutex": (0, "cj::CjMutex"), "ReentrantMutex": (0, "cj::CjMutex"), "Monitor": (0, "cj::CjCondition"),
       "Condition": (0, "cj::CjCondition"), "Thread": (0, "cj::CjThread"), "Duration": (0, "cj::CjDuration")}
DURATION = ("Duration",)
TIMES = {"Zero": 0, "nanosecond": 1, "microsecond": 10 ** 3, "millisecond": 10 ** 6, "second": 10 ** 9,
         "minute": 60 * 10 ** 9, "hour": 3600 * 10 ** 9, "day": 86400 * 10 ** 9}
# Members of built-in types: (type, name) -> (parameter types, result, template). $0 is the receiver; 0 and 1 in a
# type are its arguments. A property has None for its parameters.
S = ("String",)
MEMBERS = {
    ("String", "size"): (None, I64, "($0.len() as i64)"),
    ("String", "isEmpty"): ([], BOOL, "$0.is_empty()"),
    ("String", "contains"): ([S], BOOL, "$0.contains($1.as_str())"),
    ("String", "startsWith"): ([S], BOOL, "$0.starts_with($1.as_str())"),
    ("String", "endsWith"): ([S], BOOL, "$0.ends_with($1.as_str())"),
    ("String", "count"): ([S], I64, "($0.matches($1.as_str()).count() as i64)"),
    ("String", "replace"): ([S, S], S, "$0.replace($1.as_str(), $2.as_str())"),
    ("String", "split"): ([S], ("Array", S), "cj::split(&$0, &$1)"),
    ("String", "indexOf"): ([S], ("Option", I64), "cj::find(&$0, &$1)"),
    ("String", "trimStart"): ([S], S, "cj::trim_start(&$0, &$1)"),
    ("String", "trimEnd"): ([S], S, "cj::trim_end(&$0, &$1)"),
    ("String", "trimLeft"): ([S], S, "cj::trim_start(&$0, &$1)"),
    ("String", "trimRight"): ([S], S, "cj::trim_end(&$0, &$1)"),
    ("String", "trimAscii"): ([], S, "$0.trim_ascii().to_string()"),
    ("String", "toAsciiLower"): ([], S, "$0.to_ascii_lowercase()"),
    ("String", "toAsciiUpper"): ([], S, "$0.to_ascii_uppercase()"),
    ("String", "toArray"): ([], ("Array", ("UInt8",)), "cj::CjArray::from_vec($0.as_bytes().to_vec())"),
    ("String", "toRuneArray"): ([], ("Array", ("Rune",)), "cj::CjArray::from_vec($0.chars().collect())"),
    ("Array", "size"): (None, I64, "$0.size()"),
    ("Array", "isEmpty"): ([], BOOL, "($0.size() == 0)"),
    ("Array", "get"): ([I64], ("Option", 0), "$0.lookup($1)"),
    ("Array", "clone"): ([], ("Array", 0), "$0.copied()"),
    ("ArrayList", "size"): (None, I64, "$0.size()"),
    ("ArrayList", "isEmpty"): ([], BOOL, "($0.size() == 0)"),
    ("ArrayList", "get"): ([I64], ("Option", 0), "$0.lookup($1)"),
    ("ArrayList", "add"): ([0], UNIT, "$0.add($1)"),
    ("ArrayList", "append"): ([0], UNIT, "$0.add($1)"),
    ("ArrayList", "remove"): ([I64], 0, "$0.remove_at($1)"),
    ("ArrayList", "clear"): ([], UNIT, "$0.clear()"),
    ("ArrayList", "toArray"): ([], ("Array", 0), "$0.to_array()"),
    ("HashMap", "size"): (None, I64, "$0.size()"),
    ("HashMap", "isEmpty"): ([], BOOL, "($0.size() == 0)"),
    ("HashMap", "get"): ([0], ("Option", 1), "$0.lookup($1)"),
    ("HashMap", "contains"): ([0], BOOL, "$0.contains($1)"),
    ("HashMap", "put"): ([0, 1], ("Option", 1), "$0.put($1, $2)"),
    ("HashMap", "add"): ([0, 1], ("Option", 1), "$0.put($1, $2)"),
    ("HashMap", "remove"): ([0], ("Option", 1), "$0.remove($1)"),
    ("HashMap", "clear"): ([], UNIT, "$0.clear()"),
    ("HashSet", "size"): (None, I64, "$0.size()"),
    ("HashSet", "isEmpty"): ([], BOOL, "($0.size() == 0)"),
    ("HashSet", "contains"): ([0], BOOL, "$0.contains($1)"),
    ("HashSet", "add"): ([0], BOOL, "$0.add($1)"),
    ("HashSet", "put"): ([0], BOOL, "$0.add($1)"),
    ("HashSet", "remove"): ([0], BOOL, "$0.remove($1)"),
    ("HashSet", "clear"): ([], UNIT, "$0.clear()"),
    ("Option", "getOrThrow"): ([], 0, "cj::unwrapped($0)"),
    ("Option", "isSome"): ([], BOOL, "$0.is_some()"),
    ("Option", "isNone"): ([], BOOL, "$0.is_none()"),
}
# A ? marks a call that always gives a Result.
MEMBERS |= {
    ("Future", "get"): ([], 0, "?$0.get()"),
    ("Future", "get(timeout)"): ([("Duration",)], 0, "?$0.get_within($1)"),
    ("Future", "tryGet"): ([], ("Option", 0), "?$0.try_get()"),
    ("Future", "cancel"): ([], UNIT, "$0.cancel()"),
    ("Future", "thread"): (None, ("Thread",), "$0.thread()"),
    ("Thread", "id"): (None, I64, "$0.id()"),
    ("Thread", "hasPendingCancellation"): (None, BOOL, "$0.cancelled()"),
    ("ThreadLocal", "get"): ([], ("Option", 0), "$0.get()"),
    ("ThreadLocal", "set"): ([("Option", 0)], UNIT, "$0.set($1)"),
    ("AtomicReference", "load"): ([], 0, "$0.load()"),
    ("AtomicReference", "store"): ([0], UNIT, "$0.store($1)"),
    ("AtomicReference", "swap"): ([0], 0, "$0.swap($1)"),
    **{(f"Atomic{k}", m): (ps, r, f"$0.{c}") for k in [*INTS, "Bool"] for m, ps, r, c in [
        ("load", [], (k,), "load()"), ("store", [(k,)], UNIT, "store($1)"), ("swap", [(k,)], (k,), "swap($1)"),
        ("compareAndSwap", [(k,), (k,)], BOOL, "compare_and_swap($1, $2)")]},
    **{(f"Atomic{k}", f"fetch{o}"): ([(k,)], (k,), f"$0.fetch_{o.lower()}($1)")
       for k in INTS for o in ("Add", "Sub", "And", "Or", "Xor")},
    **{(k, m): v for k in ("Mutex", "ReentrantMutex", "Monitor") for m, v in {
        "lock": ([], UNIT, "$0.lock()"), "tryLock": ([], BOOL, "$0.try_lock()"),
        "unlock": ([], UNIT, "?$0.unlock()")}.items()},
    ("Mutex", "condition"): ([], ("Condition",), "?$0.condition()"),
    **{(k, m): v for k in ("Monitor", "Condition") for m, v in {
        "wait": ([], UNIT, "?$0.wait()"), "wait(timeout)": ([("Duration",)], BOOL, "?$0.wait_within($1)"),
        "waitUntil": ([("fn", BOOL)], UNIT, "?$0.wait_until($1)"),
        "waitUntil(timeout)": ([("fn", BOOL), ("Duration",)], BOOL, "?$0.wait_until_within($1, $2)"),
        "notify": ([], UNIT, "?$0.notify()"), "notifyAll": ([], UNIT, "?$0.notify_all()")}.items()},
}
RISKY = {"$0.remove_at($1)": "$0.try_remove_at($1)", "cj::unwrapped($0)": "cj::try_unwrapped($0)"}
MATH = {**{f: ([F64], F64, f"($1).{f}()") for f in ("sin", "cos", "tan", "sqrt", "floor", "ceil", "exp")},
        "log": ([F64], F64, "($1).ln()"), "pow": ([F64, F64], F64, "($1).powf($2)")}


class TV:
    """A type that is not known yet."""
    __slots__ = ("ref",)

    def __init__(self):
        self.ref = None


def prune(t):
    while isinstance(t, TV) and t.ref is not None:
        t = t.ref
    return t


def subst(t, m):
    t = prune(t)
    if isinstance(t, TV):
        return t
    if len(t) == 1:
        return m.get(t[0], t)
    return (t[0], *(subst(a, m) for a in t[1:]))


class Sym:
    def __init__(self, kind, name, rust, ty=None, mut=False, node=None, depth=0, cell=False, fn=None):
        self.kind, self.name, self.rust, self.ty, self.mut = kind, name, rust, ty, mut
        self.node, self.depth, self.cell, self.fn = node, depth, cell, fn


class Fn:
    """The function whose body is being generated."""
    def __init__(self, ret, depth, self_ty=None, self_kind=None):
        self.ret, self.depth, self.captures = ret, depth, {}
        self.self_ty, self.self_kind, self.mutates = self_ty, self_kind, False
        self.returns = []
        self.frames = []
        self.origin = None        # the type that declares the function, if a subclass has a copy of it


class Frame:
    """A `try` or a `finally` around the code that is being generated."""
    def __init__(self, label, final, depth):
        self.label, self.final, self.depth = label, final, depth
        self.ret, self.returns, self.jumps = TV(), False, []


def ident(name):
    if name in ("Iterator", "Iterable"):
        return "Cj" + name  # Rust has traits of these names
    return name + "_" if name in RUST_WORDS else name


class Gen:
    def __init__(self, src):
        prelude = parse(PRELUDE)
        self.prelude = {d.name for d in prelude}
        self.own = len(prelude)   # where the program's own declarations begin
        self.decls = prelude + parse(src)
        toks = lex(src)
        # Whether exceptions are values here, and not only the end of the program.
        self.catches = any(t.k == "kw" and t.v == "try" or
                           t.k == "id" and t.v in EXC and not (p.k == "kw" and p.v == "throw")
                           for p, t in zip(toks[:1] + toks, toks))
        self.top_frames = []
        declared = {d.name for d in self.decls if d.k == "type" and d.kind != "extend"}
        self.libs = {k: v for k, v in LIB.items() if k not in declared}
        # Whether objects may be shared between threads. Then an exception has to be a value too.
        self.threads = any(t.k == "kw" and t.v in ("spawn", "synchronized") or
                           t.k == "id" and t.v in self.libs and t.v != "Duration" for t in toks)
        self.catches = self.catches or self.threads
        self.rc = "std::sync::Arc" if self.threads else "std::rc::Rc"
        self.cell = "cj::Cell" if self.threads else "std::cell::RefCell"
        self.shared = set()       # ids of `var` nodes that a closure captures
        self.late = set()         # ids of variables that get their first value inside a `try`
        self.trail = None
        self.changed = True
        self.used_prelude = set()
        self.rets = {}

    # ---- Types
    def err(self, n, msg):
        raise CjError(getattr(n, "line", 0), msg)

    def bind(self, tv, t):
        if self.trail is not None:
            self.trail.append(tv)
        tv.ref = t

    def unify(self, a, b):
        a, b = prune(a), prune(b)
        if a is b or a == b or a == NEVER or b == NEVER:
            return True
        if isinstance(a, TV):
            self.bind(a, b)
            return True
        if isinstance(b, TV):
            self.bind(b, a)
            return True
        return a[0] == b[0] and len(a) == len(b) and all(self.unify(x, y) for x, y in zip(a[1:], b[1:]))

    def show(self, t):
        t = prune(t)
        if isinstance(t, TV):
            return "_"
        if t[0] == "fn":
            return f"({', '.join(map(self.show, t[2:]))}) -> {self.show(t[1])}"
        if t[0] == "tuple":
            return f"({', '.join(map(self.show, t[1:]))})"
        return t[0] + (f"<{', '.join(map(self.show, t[1:]))}>" if t[1:] else "")

    def check_type(self, t, n):
        """Checks that a written type exists."""
        name = t[0]
        if name in ("fn", "tuple") or name in EXC and len(t) == 1:
            pass
        elif name in self.libs:
            if len(t) - 1 != self.libs[name][0]:
                self.err(n, f"{name} takes {self.libs[name][0]} type arguments")
        elif name in PRIM or name in CONT:
            want = {"HashMap": 2, "Range": None}.get(name, 1 if name in CONT else 0)
            if name == "Range" and t[1:] in ((), (I64,)):
                return ("Range",)
            if len(t) - 1 != want:
                self.err(n, f"{name} takes {want} type arguments")
        elif name in self.tps:
            pass
        elif name in self.types:
            if len(t) - 1 != len(self.types[name].tparams):
                self.err(n, f"{name} takes {len(self.types[name].tparams)} type arguments")
            if name in ("Iterator", "Iterable"):
                self.used_prelude |= {"Iterator", "Iterable"}
            elif name in self.prelude:
                self.used_prelude.add(name)
        else:
            self.err(n, f"type {name} is not supported or not declared")
        return (name, *(self.check_type(a, n) for a in t[1:]))

    def rust(self, t):
        """The Rust type. One that is not known yet becomes a mark that `finish` fills in."""
        t = prune(t)
        if isinstance(t, TV):
            self.marks.append(t)
            return f"\x01{len(self.marks) - 1}\x02"
        name, args = t[0], [self.rust(a) for a in t[1:]]
        if name in PRIM:
            return PRIM[name]
        if name in EXC:
            return "cj::Thrown"
        if name == "fn":
            both = " + Send + Sync" if self.threads else ""
            return f"{self.rc}<dyn Fn({', '.join(args[1:])}) -> {self.res(args[0])}{both}>"
        if name == "tuple":
            return f"({', '.join(args)})"
        if name in self.families:
            return self.families[name]
        name = self.libs[name][1] if name in self.libs else CONT.get(name, ident(name))
        name += f"<{', '.join(args)}>" if args else ""
        return f"Box<dyn {name}>" if self.is_interface(t) else name

    def res(self, rust):
        """The Rust type of what a function returns."""
        return f"cj::Res<{rust}>" if self.catches else rust

    def finish(self, code):
        def fill(m):
            t = prune(self.marks[int(m.group(1))])
            return "_" if isinstance(t, TV) else self.finish(self.rust(t))
        return re.sub("\x01(\\d+)\x02", fill, code)

    def decl_of(self, t):
        t = prune(t)
        return None if isinstance(t, TV) else self.types.get(t[0])

    def is_interface(self, t):
        d = self.decl_of(t)
        return bool(d and d.kind == "interface")

    def supers(self, t):
        """All interfaces that a type declares, with the type's arguments put in."""
        t = prune(t)
        d = self.decl_of(t)
        out = []
        if d:
            m = dict(zip(d.tparams, t[1:]))
            for s in d.supers:
                s = subst(s, m)
                out += [s, *self.supers(s)]
        elif not isinstance(t, TV):
            if t[0] in self.tps:
                for s in self.tps[t[0]]:
                    out += [s, *self.supers(s)]
            out += self.ext_supers.get(t[0], [])
        return out

    def coerce(self, code, ty, want, n):
        """Converts a value to the type that its context needs."""
        if want is None:
            return code
        a, b = prune(ty), prune(want)
        if a == NEVER:
            return code
        if not isinstance(b, TV) and not isinstance(a, TV):
            if b[0] == "Option" and a[0] != "Option":
                return f"Some({self.coerce(code, a, b[1], n)})"
            if b[0] in EXC:
                if b[0] in self.kinds(a[0]):
                    return self.thrown(code, a)
            da = self.decl_of(a)
            if da and da.kind == "class" and b[0] in self.ancestors(da):
                if da.tparams:
                    self.err(n, f"using a generic {a[0]} as its base class {b[0]} is not supported")
                return f"{code}.cj_to_{b[0]}()" if a[0] in self.families else self.lift(code, a, b)
            if self.is_interface(b) and a[0] != b[0]:
                for s in self.supers(a):
                    if s[0] == b[0] and self.unify(s, b):
                        if self.is_interface(a):
                            self.err(n, f"converting interface {a[0]} to {b[0]} is not supported")
                        return f"(Box::new({code}) as {self.rust(b)})"
        if not self.unify(a, b):
            self.err(n, f"expected {self.show(b)}, found {self.show(a)}")
        return code

    # ---- Subclasses
    def find_families(self):
        """Finds the classes whose values may be of several exact classes, and names an enum for each."""
        self.subs = {}
        for d in self.types.values():
            if d.kind == "class" and not d.tparams:
                for b in self.ancestors(d):
                    self.subs.setdefault(b, []).append(d)
        for d in self.types.values():
            if d.kind == "class" and d.name != "CjException" and (d.name in self.subs or "abstract" in d.mods):
                name = "CjAny" + d.name
                while name in self.types:
                    name += "_"
                self.families[d.name] = name

    def variants(self, name):
        """The classes that a value of a class may really have."""
        return [d for d in [self.types[name], *self.subs.get(name, [])] if "abstract" not in d.mods]

    def lift(self, code, exact, t):
        """Makes a value of a type from a handle of an exact class."""
        if self.is_interface(t):
            return f"(Box::new({self.lift(code, exact, exact)}) as {self.rust(t)})"
        if t[0] not in self.families:
            return code
        if self.types[exact[0]].tparams:
            self.err(self.types[exact[0]], f"using a generic {exact[0]} as its base class {t[0]} is not supported")
        return f"{self.families[t[0]]}::{ident(exact[0])}({code})"

    def thrown(self, code, t):
        if t[0] in EXC:
            return code
        return f"{code}.cj_thrown()" if t[0] in self.families else f"cj::Thrown::of({code})"

    def method_key(self, f):
        """What a method must have in common with one that it overrides."""
        m = {p: (f"#{i}",) for i, p in enumerate(f.tparams)}
        return [subst(p.ty, m) for p in f.params]

    def version(self, d, f):
        """The method that a class has in the place of one from above it."""
        return next((x for x in d.methods.get(f.name, []) if self.method_key(x) == self.method_key(f)), f)

    def version_result(self, x, f):
        return subst(self.result(x, {}), dict(zip(x.tparams, ((p,) for p in f.tparams))))

    def family(self, d):
        """The enum of a class with subclasses. It passes each use on to the exact class."""
        name, vs = self.families[d.name], self.variants(d.name)
        def arms(make, me="*self"):
            if not vs:
                return f"match {me} {{}}"
            return "match self { " + ", ".join(f"{name}::{ident(x.name)}(o) => {make(x)}" for x in vs) + " }"
        out = []
        for f in d.fields:
            t = self.rust(self.field_type(f))
            out.append(f"fn get_{f.name}(&self) -> {t} {{ {arms(lambda x: f'o.get_{f.name}()')} }}\n")
            if f.mut:
                out.append(f"fn set_{f.name}(&self, value: {t}) {{ {arms(lambda x: f'o.set_{f.name}(value)')} }}\n")
        for f in [f for fs in d.methods.values() for f in fs]:
            keep = dict(self.tps)
            g = self.generics(f.tparams, f.bounds, f)
            ret = self.ret_of(f)
            ps = "".join(f", a{i}: {self.rust(self.check_type(p.ty, p))}" for i, p in enumerate(f.params))
            args = ", ".join(f"a{i}" for i in range(len(f.params)))
            def run(x):
                y = self.version(x, f)
                return self.adapt(f"o.{y.rust}({args})", self.version_result(y, f), ret, y)
            out.append(f"fn {f.rust}{g}(&self{ps}){self.arrow(ret)} {{ {arms(run)} }}\n")
            self.tps = keep
        for p in d.props.values():
            ty = self.check_type(p.ty, p)
            for x in vs:
                if self.check_type(x.props[p.name].ty, p) != ty:
                    self.err(x.props[p.name], f"property {p.name} must be a {self.show(ty)}, as in {d.name}")
            t = self.rust(ty)
            out.append(f"fn get_{p.name}(&self) -> {self.res(t)} {{ {arms(lambda x: f'o.get_{p.name}()')} }}\n")
            if p.set or "mut" in p.mods:
                for x in vs:
                    if not x.props[p.name].set:
                        self.err(x.props[p.name], f"property {p.name} has no set()")
                out.append(f"fn set_{p.name}(&self, value: {t}){self.arrow(UNIT)} "
                           f"{{ {arms(lambda x: f'o.set_{p.name}(value)')} }}\n")
        for b in self.ancestors(d):
            if b in self.families:
                out.append(f"fn cj_to_{b}(self) -> {self.families[b]} "
                           f"{{ {arms(lambda x: f'{self.families[b]}::{ident(x.name)}(o)', 'self')} }}\n")
        if d.exc:
            out.append(f"fn cj_thrown(self) -> cj::Thrown {{ {arms(lambda x: 'cj::Thrown::of(o)', 'self')} }}\n")
            tests = "".join(f"if let Some(o) = e.0.object().downcast_ref::<{ident(x.name)}>() "
                            f"{{ return Some({name}::{ident(x.name)}(o.clone())); }}\n" for x in vs)
            out.append(f"fn cj_caught(e: &cj::Thrown) -> Option<Self> {{\n{tests}None\n}}\n")
        cases = "".join(f"{ident(x.name)}({ident(x.name)}),\n" for x in vs)
        out = [f"#[derive(Clone)]\npub enum {name} {{\n{cases}}}\nimpl {name} {{\n{''.join(out)}}}\n"]
        for s in self.all_ifaces(d):
            out.append(self.implement(d, s, "", name, arms(lambda x: "o")))
        return "\n".join(out)

    def adapt(self, call, ty, want, n):
        """The body of a method that only calls another, whose result may be of a subclass."""
        return call if ty == want else f"{{ {self.returned(self.coerce(self.may(call), ty, want, n))} }}"

    def below(self, a, b):
        """Whether any value of a type is also of another."""
        if a == b or b[0] in self.kinds(a[0]):
            return True
        d = self.decl_of(a)
        return bool(d and d.kind == "class" and b[0] in self.ancestors(d)) or b in map(self.freeze, self.supers(a))

    def cast(self, v, t, w, n):
        """A test of whether a value is of a type: True, False, or an expression for it as an Option of the type."""
        t = self.freeze(t)
        if isinstance(t, TV):
            self.err(n, "the type of a tested value is not known")
        def open_(x):
            return isinstance(x, TV) or x[0] in self.tps or any(map(open_, x[1:]))
        if t != w and (open_(t) or open_(w)):
            self.err(n, "a type test that depends on a type parameter is not supported")
        if self.below(t, w):
            return True
        if t[0] in EXC:
            if w[0] in EXC:
                return f'(if {v}.is("{w[0]}") {{ Some({v}.clone()) }} else {{ None }})'
            if not self.kinds(w[0]):
                self.err(n, f"testing an exception for {self.show(w)} is not supported")
            return f"{self.families[w[0]]}::cj_caught(&{v})" if w[0] in self.families else \
                f"{v}.0.object().downcast_ref::<{self.rust(w)}>().cloned()"
        if t[0] in self.families:
            xs = [x for x in self.variants(t[0]) if self.below((x.name,), w)]
            if not xs:
                return False
            arms = "".join(f"{self.families[t[0]]}::{ident(x.name)}(o) => Some({self.lift('o.clone()', (x.name,), w)}), "
                           for x in xs)
            return f"(match &{v} {{ {arms}{'' if len(xs) == len(self.variants(t[0])) else '_ => None '}}})"
        if self.is_interface(t):
            xs = [(k,) for k in self.ext_supers]
            for d in self.types.values():
                if d.kind == "interface" or "abstract" in d.mods or d.name in self.prelude:
                    continue
                if not d.tparams:
                    xs.append((d.name,))
                elif any(s[0] == t[0] for s in self.supers((d.name, *((p,) for p in d.tparams)))):
                    if w[0] == d.name:
                        xs.append(w)
                    elif self.is_interface(w):
                        self.err(n, f"this test may depend on the type argument of a {d.name}, which is not supported")
            code = ""
            for x in xs:
                if self.below(x, t) and self.below(x, w):
                    rust = ident(x[0]) if x[0] in self.families else self.rust(x)
                    code += f"if let Some(o) = object.downcast_ref::<{rust}>() {{ Some({self.lift('o.clone()', x, w)}) }} else "
            return f"{{ let object = {v}.cj_object_{t[0]}(); {code}{{ None }} }}" if code else False
        if t[0] == w[0]:
            self.err(n, f"testing a {self.show(t)} for {self.show(w)} is not supported")
        return False

    def kinds(self, name):
        """The class of an exception and those above it, or [] for any other type."""
        out, d = [], self.types.get(name)
        if d and getattr(d, "exc", None):
            out, name = [d.name] + [b for b in self.ancestors(d) if b != "CjException"], d.exc
        while name in EXC:
            out.append(name)
            name = EXC[name]
        return out

    def kind_list(self, name):
        return "&[" + ", ".join(f'"{k}"' for k in self.kinds(name)) + "]"

    # ---- Exceptions
    def frames(self):
        return self.fns[-1].frames if self.fns else self.top_frames

    def throw_to(self, e):
        """Leaves for the innermost `try`, or else the caller, with an exception."""
        fs = self.frames()
        if not fs:
            return f"return Err({e})"
        return f"break '{fs[-1].label} " + (f"cj::Exit::Threw({e})" if fs[-1].final else f"Err({e})")

    def may(self, code):
        """The value of a call that gives a Result, if this program catches exceptions."""
        if not self.catches:
            return code
        if not self.frames():
            return f"{code}?"
        return f"(match {code} {{ Ok(v) => v, Err(e) => {self.throw_to('e')} }})"

    def risk(self, before, name, after):
        """A call of the runtime that may throw."""
        return self.may(f"{before}try_{name}{after}") if self.catches else before + name + after

    def leave(self, code, ty):
        """Returns from the function, through any `finally`."""
        for f in reversed(self.frames()):
            if f.final:
                f.returns = True
                self.unify(f.ret, ty)
                return f"break '{f.label} cj::Exit::Return({code})"
        return f"return Ok({code})" if self.catches else f"return {code}"

    def jump(self, kind, label, at):
        """Breaks or continues the loop at a place in `labels`, through any `finally` inside it."""
        for f in reversed(self.frames()):
            if f.final and f.depth > at:
                f.jumps.append((kind, label, at))
                return f"break '{f.label} cj::Exit::Jump({len(f.jumps) - 1})"
        return f"{kind} '{label}"

    def framed(self, final, make):
        frame = Frame(self.fresh("finally" if final else "try"), final, len(self.labels))
        frames = self.frames()
        frames.append(frame)
        try:
            return frame, *make()
        finally:
            frames.pop()

    def x_try(self, n, want, void=False):
        ty = UNIT if void or n.void or want == UNIT else want
        if n.held:
            t = self.lookup(n.held).ty
            if not any(s[0] == "Resource" for s in [prune(t), *self.supers(t)]):
                self.err(n, f"{self.show(t)} is not a Resource")
        if n.fin is None:
            return self.caught(n, ty)
        frame, code, ty = self.framed(True, lambda: self.caught(n, ty) if n.catches else self.block(n.body, ty))
        fin, end = self.block(n.fin, UNIT)
        never, out = prune(ty) == NEVER, self.fresh("exit")
        v = "()" if never else self.rust(ty)
        arms = [f"cj::Exit::Value({'_' if never else 'v'}) => {'unreachable!()' if never else 'v'}",
                f"cj::Exit::Threw(e) => {self.throw_to('e')}",
                f"cj::Exit::Return(v) => {self.leave('v', frame.ret)}" if frame.returns else
                "cj::Exit::Return(_) => unreachable!()"]
        arms += [f"cj::Exit::Jump({i}) => {self.jump(*j)}" for i, j in enumerate(frame.jumps)]
        arms.append("cj::Exit::Jump(_) => unreachable!()")
        returned = self.rust(frame.ret) if frame.returns else "()"
        return (f"{{\nlet {out}: cj::Exit<{v}, {returned}> = '{frame.label}: {{ cj::Exit::Value({{\n{code}}}) }};\n"
                f"{fin}match {out} {{\n{''.join(a + ',' + chr(10) for a in arms)}}}\n}}"), \
            NEVER if prune(end) == NEVER else ty

    def caught(self, n, ty):
        """A `try` with its catches."""
        frame, body, t = self.framed(False, lambda: self.block(n.body, ty))
        every = prune(t) == NEVER
        ty = t if ty is None and not every else ty
        done, thrown, out = self.fresh("caught"), self.fresh("thrown"), ""
        for c in n.catches:
            self.push()
            o, k = self.catch(c, thrown)
            code, t = self.block(c.body, ty)
            self.pop()
            if prune(t) != NEVER:
                every = False
                ty = t if ty is None else ty
            out += f"{{\n{o}break '{done} {{\n{code}}};\n{'}' * k}}}\n"
            if k == 0:
                break
        else:
            out += self.throw_to(thrown) + "\n"
        v, r = "()" if every or ty is None else self.rust(ty), self.fresh("tried")
        return (f"{{\nlet {r}: cj::Res<{v}> = '{frame.label}: {{ Ok({{\n{body}}}) }};\nmatch {r} {{\n"
                f"{'Ok(_) => unreachable!()' if every else 'Ok(v) => v'},\n"
                f"Err({thrown}) => '{done}: {{\n{out}}}\n}}\n}}"), NEVER if every else ty

    def catch(self, c, thrown):
        """Opens the block that is entered if a catch takes the exception."""
        names = []
        for t in c.types or [("Exception",)]:
            if not self.kinds(self.check_type(t, c)[0]):
                self.err(c, f"{self.show(t)} is not an exception")
            names.append(t[0])
        # The type of the variable is the nearest class above all that are listed.
        common = next(k for k in self.kinds(names[0]) if all(k in self.kinds(x) for x in names))
        family = self.families.get(common)
        if "Exception" in names:
            code, count = "", 0
        else:
            code, count = "if " + " || ".join(f'{thrown}.is("{x}")' for x in names) + " {\n", 1
        if c.name == "_":
            return code, count
        r = self.rust_local(c.name)
        self.declare(c.name, Sym("local", c.name, r, (common,), node=c))
        if family and common not in names:
            return f"{code}let {r} = {family}::cj_caught(&{thrown}).unwrap();\n", count
        if family:
            return f"if let Some({r}) = {family}::cj_caught(&{thrown}) {{\n", 1
        if common not in EXC:
            found = self.fresh("found")
            return (f"if let Some({found}) = {thrown}.0.object().downcast_ref::<{ident(common)}>() {{\n"
                    f"let {r} = {found}.clone();\n"), 1
        return f"{code}let {r} = {thrown}.clone();\n", count

    def ancestors(self, d):
        out = []
        while (b := d.base):
            out.append(b[0])
            d = self.types[b[0]]
        return out

    # ---- Scopes
    def push(self):
        self.scopes.append({})

    def pop(self):
        self.scopes.pop()

    def declare(self, name, sym):
        sym.depth = self.fns[-1].depth if self.fns else 0
        sym.frames = len(self.frames())
        self.scopes[-1][name] = sym
        return sym

    def lookup(self, name):
        for s in reversed(self.scopes):
            if name in s:
                return s[name]

    def use(self, sym):
        """Notes a use of a local, and its capture by the closures around the use."""
        if sym.kind != "local" and not (sym.kind == "func" and sym.cell):
            return
        for f in self.fns:
            if f.depth > sym.depth:
                f.captures[sym.rust] = sym
                if sym.mut and id(sym.node) not in self.shared:
                    self.shared.add(id(sym.node))
                    self.changed = True

    def fresh(self, stem):
        self.counter += 1
        return f"{stem}{self.counter}"

    def rust_local(self, name):
        name = ident(name)
        # A name that a type, a constant or a function also has could be read as that in a pattern.
        return name + "_v" if name in self.types or name in self.reserved else name

    def try_type(self, e, want=None):
        """The type of an expression on its own, or None."""
        outer, self.trail = self.trail, []
        keep = self.counter
        depth, fns, labels = len(self.scopes), list(self.fns), self.labels
        loops = len(labels)
        try:
            return self.freeze(self.expr(e, want)[1])
        except CjError:
            return None
        finally:
            del self.scopes[depth:]
            self.fns[:], self.labels = fns, labels
            del labels[loops:]
            for tv in self.trail:
                tv.ref = None
            self.trail, self.counter = outer, keep

    def freeze(self, t):
        t = prune(t)
        return t if isinstance(t, TV) else (t[0], *(self.freeze(a) for a in t[1:]))

    def fits(self, a, b):
        """Whether a value of type `a` may be passed as a `b`, leaving no trace."""
        outer, self.trail = self.trail, []
        try:
            self.coerce("", a, b, None)
            return True
        except CjError:
            return False
        finally:
            for tv in self.trail:
                tv.ref = None
            self.trail = outer

    # ---- Program
    def run(self):
        # Each pass may find more variables that closures capture, and changes how they are written.
        while self.changed:
            self.changed = False
            out = self.program()
        return out

    def program(self):
        self.types, self.funcs, self.exts, self.ext_supers, self.ctors = {}, {}, {}, {}, {}
        self.scopes, self.fns, self.marks, self.counter = [{}], [], [], 0
        self.tps, self.labels, self.reserved, self.inferring = {}, [], set(), set()
        self.rets, self.families, self.super_uses = {}, {}, {}
        top, out, globals_ = self.scopes[0], [], []
        for d in self.decls:
            if d.k == "type" and d.kind != "extend":
                if d.name in self.types and d.name not in self.prelude:
                    self.err(d, f"{d.name} is declared twice")
                if d.name in PRIM or d.name in CONT or d.name in EXC:
                    self.err(d, f"{d.name} hides a built-in type, which is not supported")
                self.types[d.name] = d
                d.base, d.state = None, ""
        # Extensions come first, so that subclasses get their members too.
        for d in sorted((d for d in self.decls if d.k == "type"), key=lambda d: d.kind != "extend"):
            self.prepare(d)
        self.find_families()
        for d in self.decls:
            if d.k == "func":
                self.funcs.setdefault(d.name, []).append(d)
                d.owner = None
        for name, fs in self.funcs.items():
            self.name_overloads(fs, ident(name) if name != "main" else "main")
            self.reserved.add(ident(name))
            top[name] = Sym("func", name, None, fn=fs)
        statics = [(t, m) for t in self.types.values() for m in t.statics if m.k == "var"]
        for t, d in [(None, d) for d in self.decls if d.k == "var"] + statics:
            if d.pat.k != "pvar":
                self.err(d, "a global variable must be a plain name")
            name = d.pat.name
            rust = f"{t.name}_{name}".upper() if t else f"G_{name}".upper()
            while rust in self.reserved:
                rust += "_"
            self.reserved.add(rust)
            if d.init is None:
                self.err(d, "a global variable needs an initial value")
            ty = self.check_type(d.ty, d) if d.ty else None
            code, got = self.expr(d.init, ty)
            sym = Sym("global", name, rust, ty or got, d.mut, d)
            if t:
                t.static_syms[name] = sym
            else:
                top[name] = sym
            globals_.append(rust)
            made = f"{self.cell}::new({self.sure(code, self.rust(ty or got))})"
            out.append(f"static {rust}: cj::Global<{self.rust(ty or got)}> = std::sync::LazyLock::new(|| {made});\n"
                       if self.threads else
                       f"thread_local! {{ static {rust}: {self.cell}<{self.rust(ty or got)}> = {made}; }}\n")
        # The prelude comes last, since only then is it known whether it is used.
        for d in self.decls[self.own:] + self.decls[:self.own]:
            if d.k == "type":
                out.append(self.type_decl(d))
            elif d.k == "func":
                out.append(self.main(d, globals_) if d.name == "main" else self.function(d, d.rust))
        if "main" not in self.funcs:
            raise CjError(1, "the program has no main()")
        return self.finish("\n".join(o for o in out if o))

    def sure(self, code, ty):
        return f"cj::sure((|| -> cj::Res<{ty}> {{ Ok({code}) }})())" if self.catches else code

    def name_overloads(self, fs, base):
        for i, f in enumerate(fs):
            f.rust = base if len(fs) == 1 or i == 0 else f"{base}_{i + 1}"

    def main(self, d, globals_):
        if d.params:
            self.err(d, "main with parameters is not supported")
        ret = self.ret_of(d)
        if ret not in (UNIT, NEVER) and ret[0] not in INTS:
            self.err(d, "main returns Unit or an integer")
        touch = "".join(f"cj::global_start(&{g});\n" for g in globals_)
        if self.catches:
            unit = ret in (UNIT, NEVER)
            ret = UNIT if unit else ret
            run = "cj::sure(cj_main())"
            return (f"fn cj_main() -> {self.res(self.rust(ret))} {{\n{self.body(d, ret)}}}\n"
                    f"fn main() {{\n{touch}{run if unit else f'std::process::exit({run} as i32)'};\n}}\n")
        if ret == UNIT or ret == NEVER:
            body = self.body(d, UNIT)
            return f"fn main() {{\n{touch}{body}}}\n"
        return (f"fn cj_main() -> {self.rust(ret)} {{\n{self.body(d, ret)}}}\n"
                f"fn main() {{\n{touch}std::process::exit(cj_main() as i32);\n}}\n")

    # ---- Types of the program
    def prepare(self, d):
        if d.kind != "extend":
            if d.state == "open":
                self.err(d, f"{d.name} inherits itself")
            if d.state:
                return
            d.state = "open"
        d.statics, d.static_syms = [], {}
        if d.kind == "extend":
            t = d.target
            if t[0] in self.types:
                o = self.types[t[0]]
                if t[1:] and tuple((p,) for p in o.tparams) != t[1:]:
                    self.err(d, "extending one instance of a generic type is not supported")
                o.extra = getattr(o, "extra", None) or []
                if d not in o.extra:
                    o.extra.append(d)
                    o.members = o.members + d.members
                    o.supers = o.supers + d.supers
                return
            if t[0] not in PRIM or t[1:]:
                self.err(d, f"extending {t[0]} is not supported")
            d.methods = {}
            for m in d.members:
                if m.k not in ("func", "prop") or "static" in m.mods or "mut" in m.mods:
                    self.err(m, "an extension of a built-in type holds methods and properties")
                m.owner = d
                self.exts.setdefault(t[0], {})
                self.add_method(d, m)
            for name, fs in d.methods.items():
                if name in self.exts[t[0]] or (t[0], name) in MEMBERS:
                    self.err(d, f"{t[0]} already has a member {name}")
                self.exts[t[0]][name] = fs
            self.ext_supers.setdefault(t[0], []).extend(d.supers)
            return
        d.base, d.fields, d.methods, d.props, d.inits, d.exc = None, [], {}, {}, [], None
        ifaces = []
        for s in d.supers:
            if s[0] in EXC:
                if d.tparams:
                    self.err(d, "a generic exception is not supported")
                d.exc, s = s[0], ("CjException",)
                self.used_prelude.add("CjException")
            o = self.types.get(s[0])
            if s[0] in self.prelude and o.kind == "interface" and s[0] == "Resource":
                self.used_prelude.add("Resource")
            if o and o.kind == "class":
                if d.kind != "class" or d.base:
                    self.err(d, f"{d.name} cannot inherit {s[0]}")
                if s[1:] or o.tparams:
                    self.err(d, "inheriting a generic class is not supported")
                if not {"open", "abstract", "sealed"} & set(o.mods):
                    self.err(d, f"class {s[0]} is not open")
                d.base = s
            elif s[0] == "Object":
                continue
            elif not (o or s[0] in BOUNDS):
                self.err(d, f"interface {s[0]} is not supported or not declared")
            else:
                ifaces.append(s)
        abstract = "abstract" in d.mods
        if abstract and d.tparams:
            self.err(d, "a generic abstract class is not supported")
        d.ifaces = ifaces
        for c in d.ctors:
            self.ctors.setdefault(c.name, [])
            if (d, c) not in self.ctors[c.name]:
                self.ctors[c.name].append((d, c))
            same = [x for x in d.ctors if x.name == c.name]
            c.rust = ident(c.name) if same[0] is c else f"{c.name}_{same.index(c)}"
        # A subclass gets its own copies of what it inherits, so that `this` has the right type in them.
        inherited, members = [], list(d.members)
        if d.base:
            b = self.types[d.base[0]]
            self.prepare(b)
            d.fields = list(b.fields)
            d.exc = d.exc or b.exc
            inherited = [m for fs in b.methods.values() for m in fs] + list(b.props.values())
            d.ifaces = d.ifaces + [i for i in b.ifaces if i not in d.ifaces]
        for s in self.all_ifaces(d):
            o = self.types.get(s[0])
            if o and o is not d:
                for m in o.members:
                    if m.k in ("func", "prop") and not s[1:] and \
                            (abstract or (m.body if m.k == "func" else m.get) is not None):
                        m = self.copy_member(m, d)
                        m.origin, m.default = d, True
                        inherited.append(m)
        # A body wins over a mere declaration.
        inherited.sort(key=lambda m: (m.body if m.k == "func" else m.get) is None)
        for m in members:
            m.owner = m.origin = d
            static = "static" in m.mods
            if d.exc and (m.k == "var" and getattr(m.pat, "name", "") == "message" or m.k == "func" and
                          m.name == "init" and any(p.field and p.name == "message" for p in m.params)):
                self.err(m, "a field that hides an exception's message is not supported")
            if m.k == "var":
                if static:
                    d.statics.append(m)
                    continue
                if m.pat.k != "pvar":
                    self.err(m, "a field must be a plain name")
                if any(f.name == m.pat.name for f in d.fields):
                    self.err(m, f"field {m.pat.name} is declared twice")
                d.fields.append(N("field", m.line, name=m.pat.name, ty=m.ty, init=m.init, mut=m.mut, owner=d))
            elif m.k == "func" and m.name == "init":
                if static:
                    for s in m.body:
                        if not (s.k == "assign" and s.op == "" and s.target.k == "name"):
                            self.err(s, "a static init() may only assign static variables")
                        v = next((x for x in members if x.k == "var" and x.pat.name == s.target.name), None)
                        if not v:
                            self.err(s, f"no static variable {s.target.name}")
                        v.init = s.value
                else:
                    d.inits.append(m)
                    for p in m.params:
                        if p.field and not any(f.name == p.name for f in d.fields):
                            d.fields.append(N("field", p.line, name=p.name, ty=p.ty, init=None, mut=p.field == "var",
                                              owner=d))
            elif static and m.k == "func":
                d.statics.append(m)
            elif m.k in ("func", "prop"):
                self.add_method(d, m)
            else:
                self.err(m, "this member is not supported")
        if d.fields and d.kind not in ("class", "struct"):
            self.err(d, f"a {d.kind} cannot have fields")
        for m in inherited:
            mine = d.props.get(m.name) if m.k == "prop" else \
                next((f for f in d.methods.get(m.name, []) if self.method_key(f) == self.method_key(m)), None)
            if mine is None:
                self.add_method(d, self.copy_member(m, d))
            elif mine.origin is d and m.origin is not d and m.origin.name != "CjException":
                if "private" in m.mods:
                    self.err(mine, f"{m.name} has the name of a private member of {m.origin.name}, which is not supported")
                if (m.body if m.k == "func" else m.get) is not None and not hasattr(m, "default") and \
                        not {"open", "override"} & set(m.mods):
                    self.err(mine, f"{m.name} of {m.origin.name} is not open, so it cannot be overridden")
        if d.kind != "interface" and not abstract:
            for m in [m for fs in d.methods.values() for m in fs] + list(d.props.values()):
                if (m.body if m.k == "func" else m.get) is None:
                    self.err(d if m.origin is not d else m, f"{d.name} lacks a body of {m.name}"
                             + (f" of {m.origin.name}" if m.origin is not d else ""))
        for f in d.fields:
            if f.ty is None and f.init is None:
                self.err(f, f"field {f.name} needs a type")
        by_name = {}
        for m in d.statics:
            if m.k == "func":
                by_name.setdefault(m.name, []).append(m)
        d.static_funcs = by_name
        for name, fs in [*d.methods.items(), *by_name.items()]:
            self.name_overloads(fs, self.method_name(name))
        d.state = "done"

    def method_name(self, name):
        return f"op_{OPNAMES[name]}" if name in OPNAMES else ident(name)

    def copy_member(self, m, d):
        c = N(m.k, m.line)
        c.__dict__.update(m.__dict__)
        c.owner = d
        return c

    def add_method(self, d, m):
        if m.k == "prop":
            if not hasattr(d, "props"):
                d.props = {}
            d.props[m.name] = m
            if d.kind == "extend":
                self.err(m, "properties on a built-in type are not supported; use a function")
        else:
            if m.tparams and d.kind == "interface":
                self.err(m, "a generic method in an interface is not supported")
            if m.name == "getClassName" and (d.exc or d.name == "CjException") and m.k == "func" and getattr(m, "named", d.name == "CjException"):
                m.named, m.body = True, [N("str", m.line, v=[d.name])]
            d.methods.setdefault(m.name, []).append(m)

    def all_ifaces(self, d):
        out = []
        for s in d.ifaces:
            if s not in out:
                out.append(s)
            o = self.types.get(s[0])
            if o:
                self.prepare(o)
                out += [x for x in self.all_ifaces(o) if x not in out]
        return out

    def generics(self, tps, bounds, n):
        """Brings type parameters into scope, and gives their Rust form."""
        out = []
        for p in tps:
            self.tps[p] = [b for b in bounds.get(p, []) if b != (p,)]
        for p in tps:
            bs = ["Clone", "'static"] + ["Send", "Sync"] * self.threads
            for b in self.tps[p]:
                if b[0] in BOUNDS:
                    bs.append(BOUNDS[b[0]])
                elif self.is_interface(b):
                    bs.append(self.rust(b)[8:-1])
                else:
                    self.err(n, f"bound {self.show(b)} is not supported")
            out.append(f"{p}: {' + '.join(bs)}")
        return f"<{', '.join(out)}>" if out else ""

    def field_type(self, f):
        if f.ty is None:
            self.fns.append(Fn(None, 1))
            f.ty = self.freeze(self.expr(f.init)[1])
            self.fns.pop()
        return self.check_type(f.ty, f)

    def type_decl(self, d):
        if d.kind == "extend":
            return "" if d.target[0] in self.types else self.extension(d)
        if any(d is x for x in self.decls[:self.own]) and \
                (d.name not in self.used_prelude or self.types[d.name] is not d):
            return ""
        keep = dict(self.tps)
        g = self.generics(d.tparams, d.bounds, d)
        args = f"<{', '.join(d.tparams)}>" if d.tparams else ""
        me, name, out = (d.name, *((p,) for p in d.tparams)), ident(d.name), []
        if d.kind == "interface":
            out.append(self.interface(d, g, name, args))
        else:
            impl = []
            fields = [(ident(f.name), self.rust(self.field_type(f)), f) for f in d.fields]
            listed = "".join(f"{n}: {t},\n" for n, t, _ in fields)
            if d.kind == "class":
                out.append(f"pub struct {name}{g}({self.rc}<{self.cell}<{name}Data{args}>>);\n"
                           f"struct {name}Data{g} {{\n{listed}}}\n"
                           f"impl{g} Clone for {name}{args} {{\nfn clone(&self) -> Self {{ {name}(self.0.clone()) }}\n}}\n")
                for n, t, f in fields:
                    impl.append(f"fn get_{f.name}(&self) -> {t} {{ self.0.borrow().{n}.clone() }}\n")
                    if f.mut:
                        impl.append(f"fn set_{f.name}(&self, value: {t}) {{ self.0.borrow_mut().{n} = value; }}\n")
            elif d.kind == "struct":
                out.append(f"#[derive(Clone)]\npub struct {name}{g} {{\n{listed}}}\n")
            else:
                cs = []
                for c in d.ctors:
                    ts = [self.rust(self.check_type(a, c)) for a in c.args]
                    ts = [f"Box<{t}>" if self.boxed(a) else t for t, a in zip(ts, c.args)]
                    cs.append(c.rust + (f"({', '.join(ts)})" if ts else "") + ",\n")
                out.append(f"#[derive(Clone)]\npub enum {name}{g} {{\n{''.join(cs)}}}\n")
            if d.kind in ("class", "struct"):
                inits = d.inits or [N("func", d.line, name="init", params=[], body=[], ret=None, tparams=[], bounds={},
                                      mods=set(), primary=False, owner=d)]
                d.inits = inits
                for i, f in enumerate(inits):
                    f.rust = f"new_{i}" if i else "new"
                    impl.append(self.constructor(d, f, name, me))
            # The methods of an abstract class run only as the copies that its subclasses have.
            abstract = "abstract" in d.mods
            if not abstract:
                for fs in d.methods.values():
                    for f in fs:
                        impl.append(self.method(f, me, d.kind))
                for p in d.props.values():
                    impl += self.property(p, me, d.kind)
                # Versions from above that `super` asks for, which may ask for more.
                uses, done = self.super_uses.setdefault(d.name, {}), set()
                while todo := [k for k in uses if k not in done]:
                    for k in todo:
                        done.add(k)
                        m = uses[k]
                        impl += [self.method(m, me, d.kind)] if m.k == "func" else self.property(m, me, d.kind)
            for m in d.statics:
                if m.k == "func":
                    impl.append(self.function(m, m.rust))
            if impl:
                out.append(f"impl{g} {name}{args} {{\n{''.join(impl)}}}\n")
            if d.name in self.families:
                out.append(self.family(d))
            else:
                for s in self.all_ifaces(d):
                    out.append(self.implement(d, s, g, name + args))
            if d.exc and not abstract:
                text = next(f.rust for f in d.methods["toString"] if not f.params)
                out.append(f"impl cj::Throwable for {name} {{\n"
                           f"fn kinds(&self) -> &'static [&'static str] {{ {self.kind_list(d.name)} }}\n"
                           f"fn message(&self) -> cj::Res<String> {{ self.get_message() }}\n"
                           f"fn text(&self) -> cj::Res<String> {{ self.{text}() }}\n"
                           f"fn object(&self) -> &dyn std::any::Any {{ self }}\n}}\n")
        self.tps = keep
        return "\n".join(out)

    def boxed(self, t):
        d = self.types.get(t[0])
        return bool(d and d.kind == "enum")

    def signature(self, f, self_kind=None, mutates=False):
        ps = [f"{self.rust_local(p.name)}: {self.rust(self.check_type(p.ty, p))}" for p in f.params]
        if self_kind:
            ps.insert(0, "&mut self" if mutates else "&self")
        ret = self.ret_of(f)
        return f"({', '.join(ps)})" + self.arrow(ret)

    def arrow(self, ret):
        return "" if ret == UNIT and not self.catches else f" -> {self.res(self.rust(ret))}"

    def interface(self, d, g, name, args):
        ms = []
        for fs in d.methods.values():
            for f in fs:
                if f.ret is None and f.body is None:
                    f.ret = UNIT
                ms.append(f"fn {f.rust}{self.signature(f, 'interface', 'mut' in f.mods)};\n")
        for p in d.props.values():
            t = self.rust(self.check_type(p.ty, p))
            ms.append(f"fn get_{p.name}(&self) -> {self.res(t)};\n")
            if "mut" in p.mods:
                ms.append(f"fn set_{p.name}(&mut self, value: {t}){self.arrow(UNIT)};\n")
        sup = "".join(f" + {self.rust(s)[8:-1]}" for s in d.ifaces if s[0] not in BOUNDS)
        sup += "".join(" + cj::CjShow" for s in d.ifaces if s[0] == "ToString")
        sup += " + Send + Sync" * self.threads
        sup = ": " + sup[3:] if sup else ""
        if d.statics:
            self.err(d, "static members of an interface are not supported")
        return (f"pub trait {name}{g}{sup} {{\n{''.join(ms)}fn boxed_{d.name}(&self) -> Box<dyn {name}{args}>;\n"
                f"fn cj_object_{d.name}(&self) -> &dyn std::any::Any;\n}}\n"
                f"impl{g} Clone for Box<dyn {name}{args}> {{\n"
                f"fn clone(&self) -> Self {{ (**self).boxed_{d.name}() }}\n}}\n")

    def implement(self, d, s, g, me, exact="self"):
        """An impl of one interface, which forwards to the type's own methods."""
        if s[0] in BOUNDS:
            if s[0] != "ToString":
                self.err(d, f"implementing {s[0]} is not supported; define the operators")
            fs = d.methods.get("toString")
            if not fs:
                self.err(d, f"{d.name} lacks toString()")
            return (f"impl{g} cj::CjShow for {me} {{\n"
                    f"fn try_show(&self) -> cj::Res<String> {{ {'self.toString()' if self.catches else 'Ok(self.toString())'} }}\n}}\n")
        o, ms = self.types[s[0]], []
        m = dict(zip(o.tparams, s[1:]))
        path = me.split("<")[0]
        for fs in o.methods.values():
            for f in fs:
                want = [subst(self.check_type_in(p.ty, p, o), m) for p in f.params]
                ret = subst(self.ret_in(f, o), m)
                mine = [x for x in d.methods.get(f.name, [])
                        if [self.check_type(p.ty, p) for p in x.params] == want]
                if not mine:
                    self.err(d, f"{d.name} lacks {f.name}() of {s[0]}")
                x = mine[0]
                if self.ret_of(x) != ret and not self.fits(self.ret_of(x), ret):
                    self.err(x, f"{f.name}() must return {self.show(ret)}")
                mut = "mut" in f.mods
                if self.mutates(x) and not mut:
                    self.err(x, f"{f.name}() is not mut in {s[0]}")
                ps = [f"a{i}: {self.rust(t)}" for i, t in enumerate(want)]
                arrow = self.arrow(ret)
                call = f"{path}::{x.rust}({', '.join(['self', *(f'a{i}' for i in range(len(ps)))])})"
                ms.append(f"fn {f.rust}({', '.join(['&mut self' if mut else '&self', *ps])}){arrow} "
                          f"{{ {self.adapt(call, self.ret_of(x), ret, x)} }}\n")
        for p in o.props.values():
            if p.name not in d.props:
                self.err(d, f"{d.name} lacks property {p.name} of {s[0]}")
            t = self.rust(subst(p.ty, m))
            ms.append(f"fn get_{p.name}(&self) -> {self.res(t)} {{ {path}::get_{p.name}(self) }}\n")
            if "mut" in p.mods:
                ms.append(f"fn set_{p.name}(&mut self, value: {t}){self.arrow(UNIT)} {{ {path}::set_{p.name}(self, value) }}\n")
        tr = self.rust(s)[8:-1]
        ms.append(f"fn boxed_{s[0]}(&self) -> Box<dyn {tr}> {{ Box::new(self.clone()) }}\n"
                  f"fn cj_object_{s[0]}(&self) -> &dyn std::any::Any {{ {exact} }}\n")
        return f"impl{g} {tr} for {me} {{\n{''.join(ms)}}}\n"

    def check_type_in(self, t, n, d):
        keep = dict(self.tps)
        self.tps.update({p: [] for p in d.tparams})
        try:
            return self.check_type(t, n)
        finally:
            self.tps = keep

    def ret_in(self, f, d):
        keep = dict(self.tps)
        self.tps.update({p: [] for p in d.tparams})
        try:
            return self.ret_of(f)
        finally:
            self.tps = keep

    def mutates(self, f):
        return "mut" in f.mods and f.owner is not None and f.owner.kind == "struct"

    def extension(self, d):
        t = d.target
        name = f"CjExtend{t[0]}{self.fresh('')}"
        heads, bodies = [], []
        for fs in d.methods.values():
            for f in fs:
                f.rust = "ext_" + f.rust if hasattr(f, "rust") and not f.rust.startswith("ext_") else f"ext_{f.name}"
                heads.append(f"fn {f.rust}{self.signature(f, 'extend')};\n")
                bodies.append(self.method(f, t, "extend"))
        out = (f"pub trait {name} {{\n{''.join(heads)}}}\n"
               f"impl {name} for {self.rust(t)} {{\n{''.join(bodies)}}}\n")
        for s in d.supers:
            o = self.types.get(s[0])
            if not o or s[1:] or o.props:
                self.err(d, f"extending {t[0]} with {s[0]} is not supported")
            ms = []
            for fs in o.methods.values():
                for f in fs:
                    x = d.methods.get(f.name)
                    if not x:
                        self.err(d, f"the extension lacks {f.name}() of {s[0]}")
                    ps = [self.rust_local(p.name) for p in f.params]
                    ms.append(f"fn {f.rust}{self.signature(f, 'interface', 'mut' in f.mods)} "
                              f"{{ {name}::{x[0].rust}({', '.join(['self', *ps])}) }}\n")
            ms.append(f"fn boxed_{s[0]}(&self) -> {self.rust(s)} {{ Box::new(self.clone()) }}\n"
                      f"fn cj_object_{s[0]}(&self) -> &dyn std::any::Any {{ self }}\n")
            out += f"impl {ident(s[0])} for {self.rust(t)} {{\n{''.join(ms)}}}\n"
        return out

    # ---- Functions
    def ret_of(self, f):
        if f.ret is not None:
            keep = dict(self.tps)
            self.tps.update({p: f.bounds.get(p, []) for p in f.tparams})
            try:
                return self.check_type(f.ret, f)
            finally:
                self.tps = keep
        if id(f) in self.rets:
            return self.rets[id(f)]
        if f.body is None:
            return UNIT
        if id(f) in self.inferring:
            self.err(f, f"{f.name}() calls itself, so it needs a written return type")
        self.inferring.add(id(f))
        scopes, fns, labels = self.scopes, self.fns, self.labels
        if not getattr(f, "nested", False):
            self.scopes, self.fns = self.scopes[:1], []
        self.labels = []
        keep = dict(self.tps)
        self.tps.update({p: f.bounds.get(p, []) for p in f.tparams})
        if f.owner:
            self.tps.update({p: f.owner.bounds.get(p, []) for p in f.owner.tparams})
        try:
            self.open_function(f, None)
            _, ty = self.block(f.body, None)
            fn = self.close_function()
            for r in fn.returns:
                if not self.unify(ty, r):
                    self.err(f, f"{f.name}() returns {self.show(ty)} and {self.show(r)}")
                if prune(ty) == NEVER:
                    ty = r
            ty = self.freeze(ty)
        finally:
            self.scopes, self.fns, self.labels, self.tps = scopes, fns, labels, keep
            self.inferring.discard(id(f))
        self.rets[id(f)] = UNIT if ty == NEVER else ty
        return self.rets[id(f)]

    def self_of(self, f):
        o = f.owner
        if not o or "static" in f.mods:
            return None, None
        if o.kind == "extend":
            return o.target, "extend"
        return (o.name, *((p,) for p in o.tparams)), o.kind

    def open_function(self, f, ret):
        t, kind = self.self_of(f)
        depth = (self.fns[-1].depth if self.fns else 0) + 1
        fn = Fn(ret, depth, t, kind)
        fn.origin = getattr(f, "origin", None)
        if f.owner and "static" in f.mods:
            fn.static_of = f.owner
        fn.mutable_self = kind == "struct" and "mut" in f.mods
        self.fns.append(fn)
        self.push()
        for p in f.params:
            self.declare(p.name, Sym("local", p.name, self.rust_local(p.name), self.check_type(p.ty, p), node=p))

    def close_function(self):
        self.pop()
        return self.fns.pop()

    def body(self, f, ret):
        labels, self.labels = self.labels, []
        self.open_function(f, ret)
        code, _ = self.block(f.body, ret)
        self.last_fn = self.close_function()
        self.labels = labels
        return self.returned(code)

    def returned(self, code):
        """The body of a function, from a block that gives its value."""
        return f"Ok({{\n{code}}})\n" if self.catches else code

    def function(self, f, name):
        keep = dict(self.tps)
        g = self.generics(f.tparams, f.bounds, f)
        code = f"fn {name}{g}{self.signature(f)} {{\n{self.body(f, self.ret_of(f))}}}\n"
        self.tps = keep
        return code

    def method(self, f, me, kind):
        if f.body is None:
            self.err(f, f"{f.name}() has no body")
        keep = dict(self.tps)
        g = self.generics(f.tparams, f.bounds, f)
        code = f"fn {f.rust}{g}{self.signature(f, kind, self.mutates(f))} {{\n{self.body(f, self.ret_of(f))}}}\n"
        self.tps = keep
        return code

    def property(self, p, me, kind):
        if p.get is None:
            self.err(p, f"property {p.name} has no get()")
        ty, mods = self.check_type(p.ty, p), p.mods
        get = N("func", p.line, name=p.name, params=[], ret=ty, body=p.get, mods=mods - {"mut"}, owner=p.owner,
                origin=p.origin, tparams=[], bounds={})
        out = [f"fn {getattr(p, 'rust', f'get_{p.name}')}(&self) -> {self.res(self.rust(ty))} {{\n{self.body(get, ty)}}}\n"]
        if p.set:
            q = N("param", p.line, name=p.set[0], ty=ty, named=False, default=None, field=None)
            f = N("func", p.line, name=p.name, params=[q], ret=UNIT, body=p.set[1], mods=mods, owner=p.owner,
                  origin=p.origin, tparams=[], bounds={})
            me = "&mut self" if kind == "struct" else "&self"
            out.append(f"fn set_{p.name}({me}, {self.rust_local(q.name)}: {self.rust(ty)}){self.arrow(UNIT)} {{\n"
                       f"{self.body(f, UNIT)}}}\n")
        return out

    def constructor(self, d, f, name, me):
        """In `init`, each field is a local variable, and the object is made at the end."""
        ps = ", ".join(f"{self.rust_local(p.name)}: {self.rust(self.check_type(p.ty, p))}" for p in f.params)
        labels, self.labels = self.labels, []
        self.fns.append(Fn(UNIT, 1, me, "init"))
        fn = self.fns[-1]
        self.push()
        out, body = [], list(f.body)
        base = d.base and self.types[d.base[0]]
        fn.init_fields = {}
        if body and body[0].k == "call" and body[0].f.k == "this":
            call = body.pop(0)
            if body:
                self.err(call, "code after this(..) in init is not supported")
            for p in f.params:
                self.declare(p.name, Sym("local", p.name, self.rust_local(p.name), self.check_type(p.ty, p), node=p))
            code = self.construct(d, call, me)
            self.pop(), self.fns.pop()
            self.labels = labels
            return f"fn {f.rust}({ps}) -> {self.res('Self')} {{\n{self.returned(code + chr(10))}}}\n"
        for x in d.fields:
            ty = self.field_type(x)
            sym = Sym("local", x.name, f"this_{x.name}", ty, False, x, 1)
            fn.init_fields[x.name] = sym
        for p in f.params:
            self.declare(p.name, Sym("local", p.name, self.rust_local(p.name), self.check_type(p.ty, p), node=p))
        if base:
            if body and body[0].k == "call" and body[0].f.k == "super":
                call = body.pop(0)
            else:
                call = N("call", f.line, args=[], targs=())
            self.construct_prepare(base)
            out.append(f"let base = {self.construct(base, call, d.base)};\n")
        own = {p.name for p in f.params if p.field}
        for x in d.fields:
            sym = fn.init_fields[x.name]
            decl = f"let mut {sym.rust}: {self.rust(sym.ty)}"
            if base and any(y is x for y in base.fields):
                out.append(f"{decl} = base.get_{x.name}();\n")
            elif x.name in own:
                out.append(f"{decl} = {self.rust_local(x.name)}.clone();\n")
            elif x.init is not None:
                out.append(f"{decl} = {self.value(x.init, sym.ty)};\n")
            else:
                out.append(f"{decl};\n")
        code, _ = self.block(body, UNIT)
        if fn.returns:
            self.err(f, "return in init is not supported")
        out.append(code)
        fields = ", ".join(f"{ident(x.name)}: this_{x.name}" for x in d.fields)
        made = f"{name}({self.rc}::new({self.cell}::new({name}Data {{ {fields} }})))"
        out.append(made if d.kind == "class" else f"{name} {{ {fields} }}")
        self.pop()
        self.fns.pop()
        self.labels = labels
        return f"fn {f.rust}({ps}) -> {self.res('Self')} {{\n{self.returned(''.join(out) + chr(10))}}}\n"

    def construct_prepare(self, d):
        if not d.inits:
            d.inits = [N("func", d.line, name="init", params=[], body=[], ret=None, tparams=[], bounds={}, mods=set(),
                         primary=False, owner=d)]
        for i, f in enumerate(d.inits):
            f.rust = f"new_{i}" if i else "new"

    def construct(self, d, call, ty):
        self.construct_prepare(d)
        m = dict(zip(d.tparams, ty[1:]))
        f, args = self.pick(d.inits, call, m, d.name)
        turbo = f"::<{', '.join(map(self.rust, ty[1:]))}>" if ty[1:] else ""
        return self.may(f"{ident(d.name)}{turbo}::{f.rust}({', '.join(args)})")

    # ---- Calls
    def match_args(self, f, call):
        """Pairs each parameter with its argument, its default, or a list for a variadic one."""
        ps, pos, named = f.params, [], {}
        for name, e in call.args:
            if name is None:
                pos.append(e)
            elif name in named:
                return None
            else:
                named[name] = e
        out, plain = [], [p for p in ps if not p.named]
        if set(named) - {p.name for p in ps if p.named}:
            return None
        rest = None
        if len(pos) > len(plain) or len(pos) < len(plain):
            if not plain or plain[-1].ty[0] != "Array" or len(pos) < len(plain) - 1:
                return None
            k = len(plain) - 1
            rest = N("array", call.line, es=pos[k:])
            pos = pos[:k] + [rest]
        it = iter(pos)
        for p in ps:
            if not p.named:
                out.append(next(it))
            elif p.name in named:
                out.append(named[p.name])
            elif p.default is not None:
                out.append(p.default)
            else:
                return None
        return out

    def pick(self, fs, call, m, name):
        """Resolves an overload, and generates the arguments."""
        found = []
        for f in fs:
            args = self.match_args(f, call)
            if args is None and len(call.args) == 1 == len(f.params) and f.params[0].ty[0] == "Array":
                args = [call.args[0][1]]
            if args is not None:
                found.append((f, args))
        # One argument for an `Array` parameter is either that array or its only element.
        def variants(f, args):
            yield args
            last = f.params[-1] if f.params else None
            if last and last.ty[0] == "Array" and not last.named and args[-1].k != "array" and \
                    len(call.args) == len(f.params):
                yield args[:-1] + [N("array", call.line, es=[args[-1]])]
        options = [(f, v) for f, args in found for v in variants(f, args)]
        if not options:
            self.err(call, f"no {name}() takes these {len(call.args)} arguments")
        if len(options) > 1:
            good = []
            for f, args in options:
                mine = {**m, **{p: TV() for p in f.tparams}}
                ok = exact = True
                for p, e in zip(f.params, args):
                    want = subst(self.param_type(f, p), mine)
                    t = self.try_type(e, want if e.k in ("lambda", "array", "num") else None)
                    if t is None:
                        t = self.try_type(e, want)
                    ok = ok and t is not None and self.fits(t, want)
                    exact = exact and t is not None and self.freeze(want) == t
                if ok:
                    variadic = any(e.k == "array" and not any(e is x for _, x in call.args) for e in args)
                    good.append(((variadic, not exact), f, args))
            good.sort(key=lambda g: g[0])
            if not good:
                self.err(call, f"no {name}() takes these arguments")
            # Among those that fit equally, the one whose every parameter also fits the others.
            ties = [f for k, f, _ in good if k == good[0][0]]
            best = [f for f in ties if all(f is g or self.narrower(f, g) for g in ties)]
            if len(best) != 1:
                self.err(call, f"the call of {name}() is ambiguous")
            good = [g for g in good if g[1] is best[0]]
            options = [good[0][1:]]
        f, args = options[0]
        for p in f.tparams:
            m[p] = TV()
        if call.targs:
            if len(call.targs) != len(f.tparams):
                self.err(call, f"{name}() takes {len(f.tparams)} type arguments")
            for p, t in zip(f.tparams, call.targs):
                self.unify(m[p], self.check_type(t, call))
        return f, [self.value(e, subst(self.param_type(f, p), m)) for p, e in zip(f.params, args)]

    def narrower(self, f, g):
        m = {p: TV() for p in g.tparams}
        return len(f.params) == len(g.params) and all(
            self.fits(self.param_type(f, p), subst(self.param_type(g, q), m)) for p, q in zip(f.params, g.params))

    def param_type(self, f, p):
        keep = dict(self.tps)
        self.tps.update({x: [] for x in f.tparams})
        if f.owner:
            self.tps.update({x: [] for x in f.owner.tparams})
        try:
            return self.check_type(p.ty, p)
        finally:
            self.tps = keep

    def result(self, f, m):
        return subst(self.ret_in(f, f.owner) if f.owner else self.ret_of(f), m)

    def template(self, sig, recv, args, targs, call):
        ps, ret, text = sig
        fill = lambda t: targs[t] if isinstance(t, int) else (t[0], *(fill(a) for a in t[1:]))
        if len(args) != len(ps) or any(n for n, _ in args):
            self.err(call, f"expected {len(ps)} arguments")
        codes = [recv] + [self.value(e, fill(p)) for (_, e), p in zip(args, ps)]
        always = text[0] == "?"
        text = text.lstrip("?")
        risky = self.catches and text in RISKY
        code = re.sub(r"\$(\d)", lambda m: codes[int(m.group(1))], RISKY[text] if risky else text)
        return self.may(code) if risky or always else code, fill(ret)

    def call(self, n, want):
        f = n.f
        while f.k == "paren":
            f = f.e
        if f.k == "super" or f.k == "this":
            self.err(n, f"{f.k}(..) must be the first statement of init")
        if f.k == "name":
            sym = self.lookup(f.name)
            n.targs = n.targs or f.targs
            if sym and sym.kind in ("local", "global"):
                return self.call_value(n, *self.expr(f))
            if sym and sym.kind == "func":
                self.use(sym)
                m = {}
                g, args = self.pick(sym.fn, n, m, f.name)
                if sym.cell and g.closure:
                    return self.may(f"{g.rust}({', '.join(args)})"), self.result(g, m)
                turbo = "::<" + ", ".join(self.rust(m[p]) for p in g.tparams) + ">" if g.tparams else ""
                return self.may(f"{g.rust}{turbo}({', '.join(args)})"), self.result(g, m)
            member = self.own_member(f)
            if member is not None:
                return self.call_method(n, member, f.name, want)
            owner = self.static_owner()
            if owner and self.with_static(owner, "static_funcs", f.name):
                return self.call_static(n, owner, f.name)
            if f.name in self.types and self.types[f.name].kind in ("class", "struct"):
                d = self.types[f.name]
                if n.targs:
                    ty = self.check_type((f.name, *n.targs), n)
                else:
                    ty = (f.name, *(TV() for _ in d.tparams))
                w = prune(want) if want else None
                if w and not isinstance(w, TV) and w[0] == f.name:
                    self.unify(ty, w)
                n.targs = ()
                if "abstract" in d.mods:
                    self.err(n, f"{f.name} is abstract, so it has no objects of its own")
                return self.lift(self.construct(d, n, ty), ty, ty), ty
            return self.builtin(n, f.name, want)
        if f.k == "member":
            n.targs = n.targs or f.targs
            if f.e.k == "name" and not self.lookup(f.e.name) and self.own_member(f.e) is None:
                t = f.e.name
                if t == "String" and f.name == "join":
                    args = dict((a or "parts", e) for a, e in n.args)
                    by = self.value(args["delimiter"], STR) if "delimiter" in args else "String::new()"
                    return f"cj::join({self.value(args['parts'], ('Array', STR))}, &{by})", STR
                if t == "Option" and f.name == "Some":
                    return self.builtin(N("call", n.line, f=f, args=n.args, targs=f.e.targs), "Some",
                                        ("Option", *f.e.targs) if f.e.targs else want)
                d = self.types.get(t)
                if d and d.kind == "enum" and any(c.name == f.name for c in d.ctors):
                    return self.make_enum(n, d, f.name, n.args, want, f.e.targs)
                if d:
                    return self.call_static(n, d, f.name)
            return self.call_method(n, f.e, f.name, want)
        return self.call_value(n, *self.expr(f))

    def call_value(self, n, code, ty):
        ty = prune(ty)
        if isinstance(ty, TV) or ty[0] != "fn":
            self.err(n, f"{self.show(ty)} is not a function")
        if len(n.args) != len(ty) - 2 or any(a for a, _ in n.args):
            self.err(n, f"expected {len(ty) - 2} arguments")
        args = [self.value(e, t) for (_, e), t in zip(n.args, ty[2:])]
        return self.may(f"({code})({', '.join(args)})"), ty[1]

    def call_static(self, n, d, name):
        o = self.with_static(d, "static_funcs", name)
        if not o:
            self.err(n, f"{d.name} has no static function {name}")
        d = o
        m = {p: TV() for p in d.tparams}
        f, args = self.pick(d.static_funcs[name], n, m, name)
        turbo = f"::<{', '.join(self.rust(m[p]) for p in d.tparams)}>" if d.tparams else ""
        return self.may(f"{ident(d.name)}{turbo}::{f.rust}({', '.join(args)})"), self.result(f, m)

    def with_static(self, d, table, name):
        """The class that declares a static member which a class has, perhaps one above it."""
        while d:
            if name in getattr(d, table, ()):
                return d
            d = getattr(d, "base", None) and self.types[d.base[0]]

    def super_class(self, n):
        """The class above the one whose method this is, and the exact class that runs it."""
        f = next((f for f in reversed(self.fns) if f.self_ty), None)
        d = f and self.self_decl(f)
        if not d or not d.base:
            self.err(n, "super is used outside a subclass")
        if f.self_kind == "init":
            self.err(n, "super.member in init is not supported")
        return self.types[d.base[0]], self.types[f.self_ty[0]]

    def super_use(self, n, base, exact, m):
        """The name of a copy of a member from above, in the class that runs it."""
        if (m.body if m.k == "func" else m.get) is None:
            self.err(n, f"{m.name} of {base.name} is abstract")
        c = self.copy_member(m, exact)
        c.rust = f"super_{base.name}_{m.rust if m.k == 'func' else 'get_' + m.name}"
        if m.k == "prop":
            c.set = None
        self.super_uses.setdefault(exact.name, {}).setdefault(c.rust, c)
        return c.rust

    def methods_of(self, t, name):
        """The methods of a name, with what their type parameters stand for."""
        d = self.decl_of(t)
        if d:
            fs = d.methods.get(name)
            if fs:
                return fs, dict(zip(d.tparams, t[1:])), d
        elif t[0] in self.exts and name in self.exts[t[0]]:
            fs = self.exts[t[0]][name]
            for f in fs:
                if not f.rust.startswith("ext_") if hasattr(f, "rust") else True:
                    f.rust = f"ext_{f.name}"
            return fs, {}, None
        for s in self.supers(t):
            o = self.types.get(s[0])
            if o and name in o.methods:
                return o.methods[name], dict(zip(o.tparams, s[1:])), o
        return None, None, None

    def call_method(self, n, obj, name, want):
        fn = self.fns[-1] if self.fns else None
        above = None
        if obj.k == "super":
            above, exact = self.super_class(obj)
            obj = N("this", obj.line)
        if obj.k == "this" and fn.self_kind == "init":
            self.err(n, "calling a method on `this` in init is not supported")
        recv, ty, place = self.receiver(obj)
        ty = prune(ty)
        if isinstance(ty, TV):
            self.err(n, f"the type of the receiver of {name} is not known")
        fs, m, d = self.methods_of((above.name,) if above else ty, name)
        if above and not fs:
            self.err(n, f"{above.name} has no method {name}")
        if fs:
            m = dict(m)
            f, args = self.pick(fs, n, m, name)
            ret = self.result(f, m)
            turbo = "::<" + ", ".join(self.rust(m[p]) for p in f.tparams) + ">" if f.tparams else ""
            x = f
            if above:
                call = f"{self.super_use(n, above, exact, f)}{turbo}({', '.join(args)})"
            else:
                # `this` is a handle of its exact class, which may have its own version, under another name.
                x = self.version(self.decl_of(self.exact_this()), f) if obj.k == "this" and d and d.kind == "class" else f
                call = f"{x.rust}{turbo}({', '.join(args)})"
            if self.mutates(f) or ("mut" in f.mods and d and d.kind == "interface"):
                return self.on_place(obj, recv, ty, lambda r: f"{r}.{call}", ret, n), ret
            code = self.may(f"{recv}.{call}")
            return code if x is f else self.coerce(code, subst(self.version_result(x, f), m), ret, n), ret
        d = self.decl_of(ty)
        field = d and d.kind in ("class", "struct") and any(x.name == name for x in d.fields)
        if field:
            return self.call_value(n, *self.expr(N("member", n.line, e=obj, name=name, targs=())))
        if name == "toString" and not n.args:
            return self.shown(recv, ty, n), STR
        key = (ty[0], name)
        if ty[0] in self.libs and n.args and (ty[0], f"{name}(timeout)") in MEMBERS:
            limited = n.args[-1][0] == "timeout" or ty[0] == "Future" or ty[0] == "Monitor" and len(n.args) == (
                2 if name == "waitUntil" else 1)
            if limited:
                key = (ty[0], f"{name}(timeout)")
                n = N("call", n.line, args=[*n.args[:-1], (None, n.args[-1][1])])
        if key in MEMBERS and MEMBERS[key][0] is not None and not d:
            if ty[0] == "Option" and name == "getOrThrow":
                recv = self.expr(obj)[0]
            return self.template(MEMBERS[key], recv, n.args, ty[1:], n)
        if ty[0] == "Option" and name == "getOrDefault" and len(n.args) == 1:
            f = self.value(n.args[0][1], ("fn", ty[1]))
            if self.catches:
                return f"(match {recv}.clone() {{ Some(x) => x, None => {self.may(f'({f})()')} }})", ty[1]
            return f"{recv}.clone().unwrap_or_else(|| ({f})())", ty[1]
        self.err(n, f"{self.show(ty)} has no supported method {name}")

    def on_place(self, obj, recv, ty, use, ret, n):
        """Runs a method that changes a struct on the variable itself, or on a copy that is then stored."""
        place = self.place(obj)
        if place:
            return self.may(use(place))
        t, r = self.fresh("changed"), self.fresh("result")
        store = self.store(obj, t, ty)
        return f"{{ let mut {t} = {self.expr(obj)[0]}; let {r} = {use(t)}; {store} {self.may(r)} }}"

    def builtin(self, n, name, want):
        args = n.args
        plain = [e for a, e in args if a is None]
        if name in ("println", "print"):
            if not args and name == "println":
                return "println!()", UNIT
            if len(plain) != 1:
                self.err(n, f"{name} takes one argument")
            code, ty = self.expr(plain[0])
            return f'{name}!("{{}}", {self.shown(code, ty, n)})', UNIT
        if name == "Some" and len(plain) == 1:
            w = prune(want) if want else None
            inner = w[1] if w and not isinstance(w, TV) and w[0] == "Option" else TV()
            return f"Some({self.value(plain[0], inner)})", ("Option", inner)
        if name in self.ctors:
            w = prune(want) if want else None
            return self.make_enum(n, None, name, args, want, ())
        if name in INTS or name in FLOATS:
            if len(plain) != 1:
                self.err(n, f"{name}() takes one argument")
            code, ty = self.expr(plain[0])
            t, to = prune(ty), PRIM[name]
            if isinstance(t, TV) or t[0] not in {**INTS, **FLOATS, "Rune": 0}:
                self.err(n, f"cannot convert {self.show(t)} to {name}")
            if t[0] == name:
                return code, t
            if name in FLOATS:
                return f"(({code}) as {to})", (name,)
            if t[0] in FLOATS:
                return self.risk("cj::", "truncated", f"::<{to}>(({code}) as f64)"), (name,)
            return self.risk("cj::", "int", f"::<{to}>(({code}) as {'u32 as ' if t[0] == 'Rune' else ''}i128)"), (name,)
        if name == "Rune" and len(plain) == 1:
            code, ty = self.expr(plain[0])
            if prune(ty)[0] not in INTS:
                self.err(n, "Rune() takes an integer")
            return self.risk("cj::", "rune", f"(({code}) as i64)"), ("Rune",)
        if name in ("abs", "min", "max") and plain:
            code, ty = self.expr(plain[0])
            t = prune(ty)
            if t[0] not in INTS and t[0] not in FLOATS or t[0].startswith("U") and name == "abs":
                self.err(n, f"{name}() takes numbers")
            if name == "abs" and len(plain) == 1 and t[0] in INTS and self.catches:
                v = self.fresh("value")
                return f"{{ let {v} = {code}; if {v} < 0 {{ {self.may(f'cj::CjInt::try_neg({v})')} }} else {{ {v} }} }}", t
            if name == "abs" and len(plain) == 1:
                return (f"{code}.checked_abs().unwrap_or_else(|| cj::fail(\"OverflowException\"))"
                        if t[0] in INTS else f"({code}).abs()"), t
            if name != "abs" and len(plain) == 2:
                if t[0] in FLOATS:
                    self.err(n, f"{name}() of floats is not supported")
                return f"({code}).{name}({self.value(plain[1], t)})", t
        if name in MATH:
            return self.template(MATH[name], "", args, (), n)
        if name == "Range":
            if len(plain) != 6 or any(e.k != "bool" for e in plain[3:]) or plain[4].v != "true":
                self.err(n, "Range(..) needs six arguments, and a literal hasEnd of true")
            a, b, s = (self.value(e, I64) for e in plain[:3])
            return self.risk("cj::", "range", f"({a}, {b}, {s}, {plain[5].v})"), ("Range",)
        if name in CONT and name != "Option":
            return self.container(n, name, want)
        if name == "sleep" and len(plain) == 1:
            return f"cj::sleep({self.value(plain[0], DURATION)})", UNIT
        if name in self.libs:
            return self.library(n, name, plain, want)
        if name in EXC:
            if len(plain) != len(args) or len(args) > 1:
                self.err(n, f"{name}() takes at most a message")
            msg = self.value(plain[0], STR) if plain else "String::new()"
            return f"cj::exception({self.kind_list(name)}, {msg})", (name,)
        self.err(n, f"{name} is not declared, or is not supported")

    def library(self, n, name, plain, want):
        """Makes an object of a library class."""
        rust = self.libs[name][1]
        if name in ("Mutex", "ReentrantMutex", "Monitor") and not n.args:
            return f"{rust}::{'monitor' if name == 'Monitor' else 'new'}()", (name,)
        if name == "ThreadLocal" and not n.args:
            ty = self.check_type((name, *n.targs), n) if n.targs else (name, TV())
            if want is not None:
                self.fits(ty, want) and self.unify(ty, want)
            return f"{rust}::<{self.rust(ty[1])}>::new()", ty
        if name.startswith("Atomic") and len(plain) == len(n.args) == 1:
            if name != "AtomicReference":
                return f"cj::CjAtomic::new({self.value(plain[0], (name[6:],))})", (name,)
            ty = self.check_type((name, *n.targs), n) if n.targs else (name, TV())
            code = self.value(plain[0], ty[1])
            d = self.decl_of(ty[1])
            if not d or d.kind != "class":
                self.err(n, "AtomicReference holds an object of a class")
            return f"cj::CjAtomic::new({code})", ty
        self.err(n, f"this way to make a {name} is not supported")

    def x_spawn(self, n, want):
        w = prune(want) if want else None
        ret = w[1] if w and not isinstance(w, TV) and w[0] == "Future" else None
        code, ty = self.closure(n, [], n.body, ret)
        return f"cj::spawn({code})", ("Future", ty[1])

    def x_synchronized(self, n, want, void=False):
        """Takes the lock, and gives it back as if in a `finally`."""
        code, ty = self.expr(n.e)
        t = prune(ty)
        if isinstance(t, TV) or t[0] not in ("Mutex", "ReentrantMutex", "Monitor") or t[0] not in self.libs:
            self.err(n, f"synchronized needs a mutex, found {self.show(t)}")
        v = self.fresh("held")
        self.push()
        self.declare(v, Sym("local", v, v, t, node=n))
        give = N("call", n.line, f=N("member", n.line, e=N("name", n.line, name=v, targs=()), name="unlock", targs=()),
                 args=[], targs=())
        body, ty = self.x_try(N("try", n.line, body=n.body, catches=[], fin=[give], void=False, held=None), want, void)
        self.pop()
        return f"{{\nlet {v} = {code};\n{v}.lock();\n{body}\n}}", ty

    def container(self, n, name, want):
        k = 2 if name == "HashMap" else 1
        ty = self.check_type((name, *n.targs), n) if n.targs else (name, *(TV() for _ in range(k)))
        w = prune(want) if want else None
        if w and not isinstance(w, TV) and w[0] == name:
            self.unify(ty, w)
        rust, args = CONT[name], n.args
        elem = ("tuple", *ty[1:]) if k == 2 else ty[1]
        turbo = f"{rust}::<{', '.join(map(self.rust, ty[1:]))}>"
        if not args:
            return f"{turbo}::from_vec(vec![])", ty
        first = self.try_type(args[0][1], ("Array", elem) if args[0][1].k == "array" else None)
        if len(args) == 1:
            if first and first[0] in INTS:
                if name == "Array":
                    self.err(n, "Array(size) needs an initial value")
                return f"{turbo}::from_vec(vec![])", ty
            if first and first[0] in ("Array", "ArrayList", "HashSet"):
                v = self.value(args[0][1], (first[0], elem))
                return f"{turbo}::from_vec({v}.to_vec())", ty
            if first and first[0] == "HashMap" and k == 2:
                return f"{turbo}::from_vec({self.value(args[0][1], ty)}.to_vec())", ty
        if len(args) == 2 and first and first[0] in INTS:
            size = self.value(args[0][1], I64)
            if args[1][0] == "item" or args[1][0] == "repeat":
                if name == "Array":
                    return self.risk(f"{turbo}::", "filled", f"({size}, {self.value(args[1][1], ty[1])})"), ty
            elif args[1][0] is None:
                f = self.value(args[1][1], ("fn", elem, I64))
                made = self.risk(f"cj::CjArray::<{self.rust(elem)}>::", "built", f"({size}, {f})")
                return made if name == "Array" else f"{turbo}::from_vec({made}.to_vec())", ty
        self.err(n, f"this way to make a {name} is not supported")

    def make_enum(self, n, d, name, args, want, targs):
        w = prune(want) if want else None
        if w and not isinstance(w, TV) and w[0] == "Option" and (not d or d.name != "Option"):
            w = prune(w[1])
        found = [(t, c) for t, c in self.ctors.get(name, []) if len(c.args) == len(args) and (d is None or t is d)]
        if len(found) > 1 and w and not isinstance(w, TV):
            found = [(t, c) for t, c in found if t.name == w[0]]
        if len(found) != 1:
            self.err(n, f"enum constructor {name} is {'ambiguous' if found else 'not found'}")
        t, c = found[0]
        ty = (t.name, *(self.check_type(a, n) for a in targs)) if targs else (t.name, *(TV() for _ in t.tparams))
        if w and not isinstance(w, TV) and w[0] == t.name:
            self.unify(ty, w)
        m = dict(zip(t.tparams, ty[1:]))
        codes = []
        for (_, e), p in zip(args, c.args):
            v = self.value(e, subst(self.check_type_in(p, c, t), m))
            codes.append(f"Box::new({v})" if self.boxed(p) else v)
        return f"{ident(t.name)}::{c.rust}" + (f"({', '.join(codes)})" if codes else ""), ty

    # ---- Values
    def value(self, e, want):
        code, ty = self.expr(e, want)
        return self.coerce(code, ty, want, e)

    def copy(self, code, ty):
        t = prune(ty)
        if not isinstance(t, TV) and t[0] in COPY:
            return code
        return f"{code}.clone()"

    def shown(self, code, ty, n):
        t = prune(ty)
        if isinstance(t, TV):
            self.err(n, "the type of a printed value is not known")
        if t == STR:
            return code
        if not self.can_show(t):
            self.err(n, f"{self.show(t)} has no toString()")
        return self.risk("cj::CjShow::", "show", f"(&{code})")

    def can_show(self, t):
        t = prune(t)
        if isinstance(t, TV):
            return True
        if t[0] in CONT:
            return all(self.can_show(a) for a in t[1:])
        if t[0] in PRIM:
            return t[0] != "Range"
        if t[0] in EXC:
            return True
        return any(s[0] == "ToString" for s in self.supers(t))

    def own_member(self, n):
        """`this`, if a bare name is a member of it."""
        f = next((f for f in reversed(self.fns) if f.self_ty), None)
        if not f:
            return None
        d = self.self_decl(f)
        if d and ((d.kind in ("class", "struct") and any(x.name == n.name for x in d.fields)) or
                  n.name in d.methods or n.name in d.props):
            return N("this", n.line)
        t = f.self_ty[0]
        if not d and (n.name in self.exts.get(t, {}) or (t, n.name) in MEMBERS or n.name == "toString"):
            return N("this", n.line)

    def static_owner(self):
        for f in reversed(self.fns):
            if getattr(f, "static_of", None):
                return f.static_of
            if f.self_ty:
                return self.self_decl(f)

    def self_decl(self, f):
        """The type whose members a method sees: where it is declared, not the subclass that has a copy."""
        return f.origin if f.origin and f.origin.kind != "extend" else self.decl_of(f.self_ty)

    def exact_this(self):
        return next(f for f in reversed(self.fns) if f.self_ty).self_ty

    def this(self, n):
        f = next((f for f in reversed(self.fns) if f.self_ty), None)
        if not f:
            self.err(n, "`this` is used outside a type")
        if f.self_kind == "init":
            self.err(n, "using `this` as a value in init is not supported")
        if f is not self.fns[-1]:
            if f.self_kind == "struct" and getattr(f, "mutable_self", False):
                self.err(n, "a closure cannot capture `this` in a mut function")
            sym = Sym("self", "this", "this", f.self_ty)
            for g in self.fns:
                if g.depth > f.depth:
                    g.captures["this"] = sym
            return "this", self.this_type(f)
        return "self", self.this_type(f)

    def this_type(self, f):
        d = self.self_decl(f)
        return f.self_ty if not d or d.name == f.self_ty[0] else (d.name,)

    def init_field(self, name):
        f = self.fns[-1] if self.fns else None
        if f and f.self_kind == "init":
            return f.init_fields.get(name)
        if any(g.self_kind == "init" and name in g.init_fields for g in self.fns):
            raise CjError(0, f"a closure in init uses field {name}, which is not supported")

    def receiver(self, e):
        """An expression to call a method on, without a needless copy."""
        while e.k == "paren":
            e = e.e
        if e.k == "this":
            code, ty = self.this(e)
            return code, ty, True
        p = self.place(e, False)
        if p:
            return p, self.expr(e)[1], True
        code, ty = self.expr(e)
        if re.fullmatch(r"-?[\d.]+(i|u|f)\d+", code):
            code = f"({code})"
        return code, ty, False

    def place(self, e, mut=True):
        """The Rust place of an expression, if it is a plain variable or a field of a struct in one."""
        while e.k == "paren":
            e = e.e
        if e.k == "this":
            f = self.fns[-1]
            return "self" if f.self_ty and f.self_kind in ("struct", "enum", "class", "extend") else None
        if e.k == "name":
            s = self.lookup(e.name)
            if s is None:
                field = self.init_field(e.name)
                if field:
                    return field.rust
                own = self.own_member(e)
                return self.place(N("member", e.line, e=own, name=e.name), mut) if own else None
            if s.kind == "local":
                self.use(s)
                return None if id(s.node) in self.shared or id(s.node) in self.late else s.rust
        if e.k == "member":
            if e.e.k == "this" and self.init_field(e.name):
                return self.init_field(e.name).rust
            p = self.place(e.e, mut)
            if p:
                t = prune(self.this(e)[1] if e.e.k == "this" else self.expr(e.e)[1])
                d = self.decl_of(t)
                if d and d.kind == "struct" and any(x.name == e.name for x in d.fields):
                    return f"{p}.{ident(e.name)}"

    def store(self, target, code, ty):
        """A statement that stores a Rust value, which is already of the target's type."""
        e = target
        while e.k == "paren":
            e = e.e
        if e.k == "name":
            s = self.lookup(e.name)
            if s and s.kind == "local":
                if getattr(s, "unset", False) and len(self.frames()) > s.frames and id(s.node) not in self.late:
                    self.late.add(id(s.node))
                    self.changed = True
                if id(s.node) in self.late:
                    self.use(s)
                    return f"cj::set(&{s.rust}, Some({code}));"
                if not s.mut:
                    if getattr(s.node, "k", "") == "var" and s.node.init is None:
                        self.use(s)
                        return f"{s.rust} = {code};"
                    self.err(e, f"{e.name} cannot be assigned")
                self.use(s)
                return f"cj::set(&{s.rust}, {code});" if id(s.node) in self.shared else f"{s.rust} = {code};"
            if s and s.kind == "global":
                if not s.mut:
                    self.err(e, f"{e.name} cannot be assigned")
                return f"cj::global_set(&{s.rust}, {code});"
            if s:
                self.err(e, f"{e.name} cannot be assigned")
            field = self.init_field(e.name)
            if field:
                return self.store_field(e, field, code)
            own = self.own_member(e)
            if own:
                return self.store(N("member", e.line, e=own, name=e.name), code, ty)
            owner = self.static_owner()
            if owner and self.with_static(owner, "static_syms", e.name):
                return self.store_static(e, owner, e.name, code)
            self.err(e, f"{e.name} is not declared")
        if e.k == "member":
            if e.e.k == "name" and e.e.name in self.types and not self.lookup(e.e.name):
                return self.store_static(e, self.types[e.e.name], e.name, code)
            if e.e.k == "this" and self.init_field(e.name):
                return self.store_field(e, self.init_field(e.name), code)
            recv, t, _ = self.receiver(e.e)
            d = self.decl_of(t)
            if d and e.name in d.props:
                if not d.props[e.name].set and "mut" not in d.props[e.name].mods and d.kind != "interface":
                    self.err(e, f"property {e.name} has no set()")
                if d.kind == "class":
                    return self.may(f"{recv}.set_{e.name}({code})") + ";"
                v = self.fresh("value")
                return f"let {v} = {code}; " + \
                    self.on_place(e.e, recv, t, lambda r: f"{r}.set_{e.name}({v})", UNIT, e) + ";"
            f = d and d.kind in ("class", "struct") and next((x for x in d.fields if x.name == e.name), None)
            if not f:
                self.err(e, f"{self.show(t)} has no field {e.name}")
            if not f.mut:
                self.err(e, f"field {e.name} is a let, and cannot be assigned")
            if d.kind == "class":
                v = self.fresh("value")
                return f"let {v} = {code}; {recv}.set_{e.name}({v});"
            fn = next((x for x in reversed(self.fns) if x.self_ty), None)
            if e.e.k == "this" and not getattr(fn, "mutable_self", False):
                self.err(e, f"only a mut function can assign field {e.name}")
            p = self.place(e.e)
            if p:
                root = e.e
                while root.k in ("member", "paren"):
                    root = root.e
                if root.k == "name":
                    s = self.lookup(root.name)
                    if s and not s.mut:
                        self.err(e, f"{root.name} is a let, so its fields cannot be assigned")
                return f"{p}.{ident(e.name)} = {code};"
            c = self.fresh("changed")
            return f"let mut {c} = {self.expr(e.e)[0]}; {c}.{ident(e.name)} = {code}; {self.store(e.e, c, t)}"
        if e.k == "index":
            recv, t, _ = self.receiver(e.e)
            t = prune(t)
            if t[0] not in ("Array", "ArrayList", "HashMap"):
                self.err(e, f"an element of {self.show(t)} cannot be assigned")
            i = self.value(e.i, t[1] if t[0] == "HashMap" else I64)
            a, b = self.fresh("index"), self.fresh("value")
            put = f"{recv}.put({a}, {b})" if t[0] == "HashMap" else self.risk(f"{recv}.", "put", f"({a}, {b})")
            return f"let {a} = {i}; let {b} = {code}; {put};"
        self.err(e, "this cannot be assigned")

    def store_field(self, e, field, code):
        if self.frames() and field.node.init is None:
            self.err(e, f"field {e.name} gets its value inside a try in init, which is not supported; use a local variable")
        return f"{field.rust} = {code};"

    def store_static(self, e, d, name, code):
        o = self.with_static(d, "static_syms", name)
        s = o and o.static_syms[name]
        if not s or not s.mut:
            self.err(e, f"{d.name}.{name} cannot be assigned")
        return f"cj::global_set(&{s.rust}, {code});"

    def target_type(self, e):
        while e.k == "paren":
            e = e.e
        if e.k == "index":
            t = prune(self.receiver(e.e)[1])
            if t[0] in ("Array", "ArrayList"):
                return t[1]
            if t[0] == "HashMap":
                return t[2]
            self.err(e, f"an element of {self.show(t)} cannot be assigned")
        return self.expr(e)[1]

    def read_symbol(self, s, n):
        self.use(s)
        if s.kind == "local":
            if id(s.node) in self.late:
                return f"cj::unwrapped(cj::get(&{s.rust}))", s.ty
            if id(s.node) in self.shared:
                return f"cj::get(&{s.rust})", s.ty
            return self.copy(s.rust, s.ty), s.ty
        if s.kind == "global":
            return f"cj::global_get(&{s.rust})", s.ty

    def function_value(self, fs, n, want):
        w = prune(want) if want else None
        if len(fs) > 1 and w and not isinstance(w, TV) and w[0] == "fn":
            fs = [f for f in fs if self.fits(("fn", self.ret_of(f), *(self.check_type(p.ty, p) for p in f.params)), w)]
        if len(fs) != 1:
            self.err(n, f"which {n.name}() is meant is ambiguous")
        f = fs[0]
        if f.tparams:
            self.err(n, "a generic function as a value is not supported; use a lambda")
        ty = ("fn", self.ret_of(f), *(self.check_type(p.ty, p) for p in f.params))
        if getattr(f, "closure", False):
            return f"{f.rust}.clone()", ty
        return f"({self.rc}::new({f.rust}) as {self.rust(ty)})", ty

    def expr(self, n, want=None):
        """Generates an expression. The result is an owned value, and its type."""
        return getattr(self, "x_" + n.k, self.x_other)(n, want)

    def x_other(self, n, want):
        self.err(n, f"'{n.k}' is not supported here")

    def x_paren(self, n, want):
        code, ty = self.expr(n.e, want)
        return f"({code})", ty

    def x_unit(self, n, want):
        return "()", UNIT

    def x_bool(self, n, want):
        return n.v, BOOL

    def x_rune(self, n, want):
        return self.rust_char(n.v), ("Rune",)

    def rust_char(self, c):
        return "'" + {"'": "\\'", "\\": "\\\\", "\n": "\\n", "\t": "\\t", "\r": "\\r", "\0": "\\0"}.get(c, c) + "'"

    def rust_str(self, s):
        for a, b in (("\\", "\\\\"), ('"', '\\"'), ("\n", "\\n"), ("\t", "\\t"), ("\r", "\\r"), ("\0", "\\0")):
            s = s.replace(a, b)
        return f'"{s}"'

    def x_num(self, n, want):
        text, suffix, floating = n.v
        w = prune(want) if want else None
        while w and not isinstance(w, TV) and w[0] == "Option":
            w = prune(w[1])
        if suffix:
            if suffix not in SUFFIX:
                self.err(n, f"{suffix} literals are not supported")
            ty = (SUFFIX[suffix],)
        elif floating:
            ty = w if w and not isinstance(w, TV) and w[0] in FLOATS else F64
        else:
            ty = w if w and not isinstance(w, TV) and w[0] in PRIM and (w[0] in INTS or w[0] in FLOATS) else I64
        if ty[0] in FLOATS and not floating:
            if "x" in text or not suffix:
                self.err(n, f"expected {ty[0]}, found the integer {text}")
        return text + PRIM[ty[0]], ty

    def x_str(self, n, want):
        if len(n.v) == 1 and isinstance(n.v[0], str):
            w = prune(want) if want else None
            if w == ("Rune",) and len(n.v[0]) == 1:
                return self.rust_char(n.v[0]), w
            return f"String::from({self.rust_str(n.v[0])})", STR
        text, args = "", []
        for p in n.v:
            if isinstance(p, str):
                text += p.replace("{", "{{").replace("}", "}}")
            else:
                if not p:
                    self.err(n, "an interpolation is empty")
                text += "{}"
                if len(p) == 1 and p[0].k not in ("var", "func"):
                    code, ty = self.expr(p[0])
                else:
                    self.push()
                    code, ty = self.block(p, None, scope=False)
                    self.pop()
                    code = f"{{ {code} }}"
                args.append(self.shown(code, ty, n))
        return f"format!({self.rust_str(text)}, {', '.join(args)})", STR

    def x_tuple(self, n, want):
        w = prune(want) if want else None
        ws = w[1:] if w and not isinstance(w, TV) and w[0] == "tuple" and len(w) == len(n.es) + 1 else [None] * len(n.es)
        cs, ts = [], []
        for e, t in zip(n.es, ws):
            code, ty = self.expr(e, t)
            cs.append(self.coerce(code, ty, t, e))
            ts.append(t if t is not None else ty)
        return f"({', '.join(cs)})", ("tuple", *ts)

    def x_array(self, n, want):
        w = prune(want) if want else None
        while w and not isinstance(w, TV) and w[0] == "Option":
            w = prune(w[1])
        name = w[0] if w and not isinstance(w, TV) and w[0] in ("Array", "ArrayList") else "Array"
        elem = w[1] if w and not isinstance(w, TV) and w[0] == name else TV()
        codes = [self.value(e, elem) for e in n.es]
        return f"{CONT[name]}::<{self.rust(elem)}>::from_vec(vec![{', '.join(codes)}])", (name, elem)

    def x_range(self, n, want):
        if n.b is None:
            self.err(n, "a range without an end is not supported here")
        step = self.value(n.step, I64) if n.step else "1i64"
        ends = f"{self.value(n.a, I64)}, {self.value(n.b, I64)}"
        return self.risk("cj::", "range", f"({ends}, {step}, {str(n.closed).lower()})"), ("Range",)

    def x_this(self, n, want):
        code, ty = self.this(n)
        code = f"{code}.clone()"
        return self.lift(code, self.exact_this(), ty) if ty[0] in self.families else code, ty

    def x_super(self, n, want):
        self.err(n, "super is only for its members")

    def x_name(self, n, want):
        s = self.lookup(n.name)
        if s:
            if s.kind == "func":
                self.use(s)
                return self.function_value(s.fn, n, want)
            return self.read_symbol(s, n)
        f = self.init_field(n.name)
        if f:
            return self.copy(f.rust, f.ty), f.ty
        own = self.own_member(n)
        if own:
            return self.expr(N("member", n.line, e=own, name=n.name, targs=()), want)
        owner = self.static_owner()
        o = self.with_static(owner, "static_syms", n.name)
        if o:
            return self.read_symbol(o.static_syms[n.name], n)
        if n.name == "None":
            w = prune(want) if want else None
            ty = w if w and not isinstance(w, TV) and w[0] == "Option" else ("Option", TV())
            return f"None::<{self.rust(ty[1])}>", ty
        if n.name in self.ctors:
            return self.make_enum(n, None, n.name, [], want, ())
        self.err(n, f"{n.name} is not declared, or is not supported")

    def x_member(self, n, want):
        if n.e.k == "name" and not self.lookup(n.e.name) and self.own_member(n.e) is None:
            d = self.types.get(n.e.name)
            if n.e.name == "Option" and n.name == "None":
                t = ("Option", self.check_type(n.e.targs[0], n) if n.e.targs else TV())
                return f"None::<{self.rust(t[1])}>", t
            if d and d.kind == "enum" and any(c.name == n.name for c in d.ctors):
                return self.make_enum(n, d, n.name, [], want, n.e.targs)
            o = self.with_static(d, "static_syms", n.name)
            if o:
                return self.read_symbol(o.static_syms[n.name], n)
            if n.e.name == "Thread" and n.name == "currentThread" and "Thread" in self.libs:
                return "cj::CjThread::current()", ("Thread",)
            if n.e.name == "Duration" and n.name in TIMES and "Duration" in self.libs:
                return f"cj::CjDuration({TIMES[n.name]})", DURATION
            if n.e.name in INTS and n.name in ("Max", "Min"):
                return f"{PRIM[n.e.name]}::{n.name.upper()}", (n.e.name,)
        if n.e.k == "super":
            base, exact = self.super_class(n)
            if n.name in base.props:
                p = base.props[n.name]
                return self.may(f"{self.this(n)[0]}.{self.super_use(n, base, exact, p)}()"), self.check_type(p.ty, p)
            if not any(f.name == n.name for f in base.fields):
                self.err(n, f"{base.name} has no member {n.name}")
            n = N("member", n.line, e=N("this", n.line), name=n.name, targs=())
        if n.e.k == "this" and self.init_field(n.name):
            f = self.init_field(n.name)
            return self.copy(f.rust, f.ty), f.ty
        recv, ty, _ = self.receiver(n.e)
        t = prune(ty)
        if isinstance(t, TV):
            self.err(n, f"the type of the receiver of {n.name} is not known")
        d = self.decl_of(t)
        if d:
            m = dict(zip(d.tparams, t[1:]))
            if d.kind in ("class", "struct"):
                for f in d.fields:
                    if f.name == n.name:
                        keep = dict(self.tps)
                        self.tps.update({p: [] for p in d.tparams})
                        ft = subst(self.field_type(f), m)
                        self.tps = keep
                        return (f"{recv}.get_{n.name}()" if d.kind == "class" else
                                self.copy(f"{recv}.{ident(n.name)}", ft)), ft
            if n.name in d.props:
                return self.may(f"{recv}.get_{n.name}()"), subst(d.props[n.name].ty, m)
            if n.name in d.methods:
                self.err(n, "a method as a value is not supported; use a lambda")
        for s in self.supers(t):
            o = self.types.get(s[0])
            if o and n.name in o.props:
                return self.may(f"{recv}.get_{n.name}()"), subst(o.props[n.name].ty, dict(zip(o.tparams, s[1:])))
        if n.name == "message" and (t[0] in EXC):
            return self.may(f"{recv}.message()"), STR
        key = (t[0], n.name)
        if key in MEMBERS and MEMBERS[key][0] is None:
            return self.template(([], *MEMBERS[key][1:]), recv, [], t[1:], n)
        self.err(n, f"{self.show(t)} has no supported member {n.name}")

    def x_index(self, n, want):
        recv, ty, _ = self.receiver(n.e)
        t = prune(ty)
        if isinstance(t, TV):
            self.err(n, "the type of an indexed value is not known")
        if n.i.k == "range":
            if n.i.step or t[0] not in ("Array", "String"):
                self.err(n, f"this slice of {self.show(t)} is not supported")
            a = self.value(n.i.a, I64)
            b = self.value(n.i.b, I64) if n.i.b else (f"{recv}.size()" if t[0] == "Array" else f"{recv}.len() as i64")
            b += " + 1" if n.i.closed else ""
            if t[0] == "Array":
                return self.risk(f"{recv}.", "slice", f"({a}, {b})"), t
            return self.risk("cj::", "substring", f"(&{recv}, {a}, {b})"), STR
        if t[0] in ("Array", "ArrayList"):
            return self.risk(f"{recv}.", "at", f"({self.value(n.i, I64)})"), t[1]
        if t[0] == "HashMap":
            return self.risk(f"{recv}.", "at", f"({self.value(n.i, t[1])})"), t[2]
        if t[0] == "String":
            return self.risk("cj::", "byte_at", f"(&{recv}, {self.value(n.i, I64)})"), ("UInt8",)
        if t[0] == "tuple" and n.i.k == "num" and n.i.v[0].isdigit() and int(n.i.v[0]) < len(t) - 1:
            return self.copy(f"{recv}.{n.i.v[0]}", t[1 + int(n.i.v[0])]), t[1 + int(n.i.v[0])]
        if self.methods_of(t, "[]")[0]:
            return self.call_method(N("call", n.line, args=[(None, n.i)], targs=()), n.e, "[]", want)
        self.err(n, f"{self.show(t)} cannot be indexed")

    def x_call(self, n, want):
        return self.call(n, want)

    def x_safe(self, n, want):
        """`a?.b`: a member of an optional value."""
        code, ty = self.expr(n.e)
        t = prune(ty)
        if isinstance(t, TV) or t[0] != "Option":
            self.err(n, "?. needs an Option")
        v = self.fresh("some")
        self.push()
        self.declare(v, Sym("local", v, v, t[1], node=n))
        m = N("member", n.line, e=N("name", n.line, name=v, targs=()), name=n.name, targs=())
        if n.args is not None:
            m = N("call", n.line, f=m, args=n.args, targs=())
        inner, it = self.expr(m)
        self.pop()
        if prune(it)[0] == "Option":
            self.err(n, "?. on an optional member is not supported")
        return f"(match {code} {{ Some({v}) => Some({inner}), None => None }})", ("Option", it)

    def x_un(self, n, want):
        code, ty = self.expr(n.e, want if n.op == "-" else None)
        t = prune(ty)
        if self.methods_of(t, n.op)[0] and t[0] not in PRIM:
            return self.call_method(N("call", n.line, args=[], targs=()), n.e, n.op, want)
        if n.op == "-" and (t[0] in FLOATS or t[0] in INTS and t[0][0] == "I") or n.op == "!" and (t == BOOL or t[0] in INTS):
            if n.op == "-" and t[0] in INTS and self.catches:
                return self.may(f"cj::CjInt::try_neg({code})"), t
            return f"({n.op}{code})", t
        self.err(n, f"{n.op} does not apply to {self.show(t)}")

    def x_bin(self, n, want):
        op = n.op
        if op == "|>":
            return self.expr(N("call", n.line, f=n.b, args=[(None, n.a)], targs=()), want)
        if op == "~>":
            fa, ta = self.expr(n.a)
            fb, tb = self.expr(n.b)
            ta, tb = prune(ta), prune(tb)
            if ta[0] != "fn" or tb[0] != "fn" or len(ta) != 3 or len(tb) != 3 or not self.unify(ta[1], tb[2]):
                self.err(n, "~> composes two functions of one argument, whose types fit")
            ty = ("fn", tb[1], ta[2])
            inner = "first(x)?" if self.catches else "first(x)"
            return (f"{{ let (first, second) = ({fa}, {fb}); "
                    f"{self.rc}::new(move |x: {self.rust(ta[2])}| second({inner})) as {self.rust(ty)} }}"), ty
        if op == "??":
            code, ty = self.expr(n.a)
            t = prune(ty)
            if t[0] != "Option":
                self.err(n, "?? needs an Option")
            return f"(match {code} {{ Some(x) => x, None => {self.value(n.b, t[1])} }})", t[1]
        if op in ("&&", "||"):
            return f"({self.value(n.a, BOOL)} {op} {self.value(n.b, BOOL)})", BOOL
        arith = op in ("+", "-", "*", "/", "%", "&", "|", "^")
        # An operand that is only a literal takes its type from the other.
        if n.a.k == "num" and n.b.k != "num":
            tb = self.try_type(n.b, want if arith else None)
            a, ta = self.expr(n.a, tb if op not in ("**", "<<", ">>") else want)
        else:
            a, ta = self.expr(n.a, want if arith or op in ("**", "<<", ">>") else None)
        t = prune(ta)
        if isinstance(t, TV):
            self.err(n, f"the type of the left side of {op} is not known")
        if "Duration" in self.libs and (t == DURATION or t == I64 and op == "*" and self.try_type(n.b) == DURATION):
            b, tb = self.expr(n.b)
            tb = prune(tb)
            if op == "*" and {t, tb} == {DURATION, I64}:
                return f"{a}.times({b})" if t == DURATION else f"{b}.times({a})", DURATION
            if t == tb and op in ("+", "-"):
                return f"{a}.{'plus' if op == '+' else 'minus'}({b})", DURATION
            if t == tb and op in ("<", "<=", ">", ">=", "==", "!="):
                return f"({a} {op} {b})", BOOL
            self.err(n, f"{op} does not apply to {self.show(t)} and {self.show(tb)}")
        if t[0] not in PRIM and self.methods_of(t, op)[0]:
            return self.call_method(N("call", n.line, args=[(None, n.b)], targs=()), n.a, op, want)
        if op == "**":
            if t in (F64,):
                tb = prune(self.expr(n.b)[1])
                if tb == I64:
                    b = self.value(n.b, I64)
                    return f"({a}).powi({self.risk('cj::', 'int', f'::<i32>({b} as i128)')})", t
                return f"({a}).powf({self.value(n.b, F64)})", t
            if t == I64:
                return self.risk("cj::", "int_pow", f"({a}, {self.value(n.b, ('UInt64',))})"), t
            self.err(n, f"** does not apply to {self.show(t)}")
        if op in ("<<", ">>"):
            b, tb = self.expr(n.b)
            if t[0] not in INTS or prune(tb)[0] not in INTS:
                self.err(n, f"{op} needs integers")
            if self.catches:
                return self.may(f"cj::CjInt::try_{OPNAMES[op]}({a}, {b} as i128)"), t
            return f"({a} {op} {b})", t
        b = self.value(n.b, t)
        number = t[0] in INTS or t[0] in FLOATS
        if arith:
            if op == "+" and t == STR:
                return f"({a} + &{b})", STR
            if not number or op in "&|^" and t[0] not in INTS or op == "%" and t[0] not in INTS:
                if not (op in "&|^" and t == BOOL):
                    self.err(n, f"{op} does not apply to {self.show(t)}")
            if self.catches and t[0] in INTS and op in "+-*/%":
                return self.may(f"cj::CjInt::try_{OPNAMES[op]}({a}, {b})"), t
            return f"({a} {op} {b})", t
        ordered = number or t[0] in ("String", "Rune") or any(s[0] == "Comparable" for s in self.supers(t))
        equal = ordered or t == BOOL or t == UNIT or any(s[0] in ("Equatable", "Hashable") for s in self.supers(t))
        if not (equal if op in ("==", "!=") else ordered):
            self.err(n, f"{op} does not apply to {self.show(t)}")
        return f"({a} {op} {b})", BOOL

    def x_is(self, n, want):
        code, ty = self.expr(n.e)
        v = self.fresh("tested")
        found = self.cast(v, prune(ty), self.check_type(n.ty, n), n)
        if isinstance(found, bool):
            return f"{{ let _ = {code}; {str(found).lower()} }}", BOOL
        return f"{{ let {v} = {code}; {found}.is_some() }}", BOOL

    def x_as(self, n, want):
        code, ty = self.expr(n.e)
        v, w = self.fresh("tested"), self.check_type(n.ty, n)
        return f"{{ let {v} = {code}; {self.casted(v, ty, w, n)} }}", ("Option", w)

    def casted(self, v, ty, w, n):
        found = self.cast(v, prune(ty), w, n)
        if found is True:
            return f"Some({self.coerce(self.copy(v, ty), ty, w, n)})"
        return found or f"None::<{self.rust(w)}>"

    def x_lambda(self, n, want):
        w = prune(want) if want else None
        w = w if w and not isinstance(w, TV) and w[0] == "fn" else None
        if w and len(w) - 2 != len(n.params):
            self.err(n, f"expected a function of {len(w) - 2} parameters")
        ps = []
        for i, p in enumerate(n.params):
            t = self.check_type(p.ty, p) if p.ty else w[i + 2] if w else None
            if t is None:
                self.err(p, f"parameter {p.name} needs a type")
            if w and not self.unify(t, w[i + 2]):
                self.err(p, f"expected {self.show(w[i + 2])}, found {self.show(t)}")
            ps.append(t)
        ret = w[1] if w else None
        return self.closure(n, [(p.name, t, p) for p, t in zip(n.params, ps)], n.body, ret)

    def closure(self, n, params, body, ret):
        labels, self.labels = self.labels, []
        fn = Fn(ret if ret is not None else TV(), self.fns[-1].depth + 1 if self.fns else 1)
        fn.infer = ret is None
        self.fns.append(fn)
        self.push()
        ps = []
        for name, t, p in params:
            r = "_" if name == "_" else self.rust_local(name)
            self.declare(name, Sym("local", name, r, t, node=p))
            ps.append(f"{r}: {self.rust(t)}")
        code, ty = self.block(body, ret if ret is None or not isinstance(prune(ret), TV) else None)
        for r in fn.returns:
            if not self.unify(ty, r):
                self.err(n, f"the lambda returns {self.show(ty)} and {self.show(r)}")
            if prune(ty) == NEVER:
                ty = r
        if ret is None and prune(ty) == NEVER:
            ty = UNIT
        if ret is not None:
            if isinstance(prune(ret), TV):
                self.unify(ret, ty)
            ty = ret
        self.pop()
        self.fns.pop()
        self.labels = labels
        fty = ("fn", ty, *(t for _, t, _ in params))
        held = "".join(f"let {c.rust} = {'self' if c.kind == 'self' and not self.inner_this() else c.rust}.clone(); "
                       for c in fn.captures.values())
        return (f"{{ {held}{self.rc}::new(move |{', '.join(ps)}| -> {self.res(self.rust(ty))} {{\n"
                f"{self.returned(code)}}}) "
                f"as {self.rust(fty)} }}"), fty

    def inner_this(self):
        """Whether `this` is already a captured copy here."""
        return bool(self.fns) and not self.fns[-1].self_ty

    # ---- Control flow
    def x_return(self, n, want):
        if not self.fns:
            self.err(n, "return outside a function")
        f = self.fns[-1]
        if f.self_kind == "init":
            self.err(n, "return in init is not supported")
        known = f.ret is not None and not getattr(f, "infer", False) and not isinstance(prune(f.ret), TV)
        if n.e is None:
            if known and f.ret != UNIT:
                self.err(n, f"expected a {self.show(f.ret)} to return")
            f.returns.append(UNIT)
            return self.leave("()", UNIT), NEVER
        if known:
            code = self.value(n.e, f.ret)
            return self.leave(code, f.ret), NEVER
        code, ty = self.expr(n.e)
        f.returns.append(ty)
        return self.leave(code, ty), NEVER

    def x_throw(self, n, want):
        e = n.e
        if self.catches:
            code, ty = self.expr(e)
            t = prune(ty)
            if isinstance(t, TV) or not self.kinds(t[0]):
                self.err(n, f"{self.show(t)} is not an exception")
            return self.throw_to(self.thrown(code, t)), NEVER
        if e.k == "call" and e.f.k == "name" and e.f.name in EXC:
            msg = self.value(e.args[0][1], STR) if e.args else "String::new()"
            name = "" if e.f.name == "Exception" else e.f.name + ": "
            return f'cj::fail(&format!("{name}{{}}", {msg}))', NEVER
        self.err(n, "only the standard exceptions can be thrown")

    def x_break(self, n, want):
        if not self.labels:
            self.err(n, f"{n.k} outside a loop")
        return self.jump(n.k, self.labels[-1], len(self.labels) - 1), NEVER

    x_continue = x_break

    def conditions(self, cs):
        """Opens the blocks that are entered if all conditions hold. Gives the code and how many it opened."""
        code, count = "", 0
        for c in cs:
            if c.k == "let":
                v = self.fresh("matched")
                value, ty = self.expr(c.e)
                o, k = self.pattern(c.pat, v, ty)
                code += f"{{ let {v} = {value};\n{o}"
                count += k + 1
            else:
                code += f"if {self.value(c, BOOL)} {{\n"
                count += 1
        return code, count

    def x_if(self, n, want, void=False):
        void = void or want == UNIT or n.els is None
        res = UNIT if void else want
        if not any(c.k == "let" for c in n.cond):
            c = " && ".join(self.value(c, BOOL) for c in n.cond)
            a, ta = self.block(n.then, res)
            if n.els is None:
                return f"if {c} {{\n{a}}}", UNIT
            ty = res if res is not None else None if prune(ta) == NEVER else ta
            b, tb = self.block(n.els, ty)
            ty = ty if ty is not None else tb
            return f"if {c} {{\n{a}}} else {{\n{b}}}", NEVER if prune(ta) == prune(tb) == NEVER else ty
        label = self.fresh("if")
        self.push()
        o, k = self.conditions(n.cond)
        a, ta = self.block(n.then, res)
        self.pop()
        ty = res if res is not None else None if prune(ta) == NEVER else ta
        b, tb = self.block(n.els, ty) if n.els is not None else ("", UNIT)
        ty = ty if ty is not None else tb
        both = prune(ta) == NEVER == prune(tb)
        return f"'{label}: {{\n{o}break '{label} {{\n{a}}};\n{'}' * k}\n{b}}}", NEVER if both else ty

    def x_match(self, n, want, void=False):
        label, ty = self.fresh("match"), UNIT if void or want == UNIT else want
        out, every = "", True
        if n.e is not None:
            v = self.fresh("matched")
            value, subject = self.expr(n.e)
            out = f"let {v} = {value};\n"
        for c in n.cases:
            self.push()
            if n.e is not None:
                o, k = self.pattern(c.pat, v, subject)
            elif c.pat.k == "pwild":
                o, k = "", 0
            else:
                o, k = f"if {self.value(c.pat, BOOL)} {{\n", 1
            if c.guard is not None:
                o, k = o + f"if {self.value(c.guard, BOOL)} {{\n", k + 1
            body, t = self.block(c.body, ty)
            self.pop()
            if prune(t) != NEVER:
                every = False
                ty = t if ty is None else ty
            out += f"{{\n{o}break '{label} {{\n{body}}};\n{'}' * k}}}\n"
            if k == 0:
                break
        else:
            out += "unreachable!()\n"
        return f"'{label}: {{\n{out}}}", NEVER if every else ty

    def pattern(self, p, place, ty):
        """Opens blocks that are entered if a place matches. Gives the code and how many blocks it opened."""
        t = prune(ty)
        if p.k == "pwild":
            return "", 0
        if p.k == "pvar":
            if p.name == "None" and t[0] == "Option" or self.enum_ctor(t, p.name, 0):
                return self.pattern(N("pctor", p.line, owner=None, name=p.name, ps=[]), place, ty)
            s = self.declare(p.name, Sym("local", p.name, self.rust_local(p.name), ty, node=p))
            return f"let {s.rust} = {self.copy(place, ty)};\n", 0
        if p.k in ("pconst", "por"):
            return f"if {self.test(p, place, t)} {{\n", 1
        if isinstance(t, TV):
            self.err(p, "the type of a matched value is not known")
        if p.k == "ptype":
            w = self.check_type(p.ty, p)
            if w != t:
                v = self.fresh("cast")
                o, k = self.pattern(N("pvar" if p.name else "pwild", p.line, name=p.name), v, w)
                return f"if let Some({v if p.name else '_'}) = {self.casted(place, ty, w, p)} {{\n{o}", k + 1
            return self.pattern(N("pvar" if p.name else "pwild", p.line, name=p.name), place, ty)
        if p.k == "ptuple":
            if t[0] != "tuple" or len(t) - 1 != len(p.ps):
                self.err(p, f"a tuple pattern does not match {self.show(t)}")
            code, count = "", 0
            for i, q in enumerate(p.ps):
                o, k = self.pattern(q, f"{place}.{i}", t[i + 1])
                code, count = code + o, count + k
            return code, count
        parts = self.parts(p, t)
        names = [self.fresh("part") if q.k != "pwild" else "_" for q, _, _ in parts]
        code = f"if let {self.path(p, t)}{'(' + ', '.join(names) + ')' if names else ''} = &{place} {{\n"
        count = 1
        for name, (q, qt, boxed) in zip(names, parts):
            o, k = self.pattern(q, f"(**{name})" if boxed else f"(*{name})", qt)
            code, count = code + o, count + k
        return code, count

    def enum_ctor(self, t, name, arity):
        d = None if isinstance(t, TV) else self.types.get(t[0])
        return d and d.kind == "enum" and next((c for c in d.ctors if c.name == name and len(c.args) == arity), None)

    def parts(self, p, t):
        if t[0] == "Option":
            if p.name == "Some" and len(p.ps) == 1:
                return [(p.ps[0], t[1], False)]
            if p.name == "None" and not p.ps:
                return []
        c = self.enum_ctor(t, p.name, len(p.ps))
        if not c or p.owner and p.owner != t[0]:
            self.err(p, f"{self.show(t)} has no constructor {p.name} of {len(p.ps)} values")
        d = self.types[t[0]]
        m = dict(zip(d.tparams, t[1:]))
        return [(q, subst(self.check_type_in(a, p, d), m), self.boxed(a)) for q, a in zip(p.ps, c.args)]

    def path(self, p, t):
        return p.name if t[0] == "Option" else f"{ident(t[0])}::{self.enum_ctor(t, p.name, len(p.ps)).rust}"

    def test(self, p, place, t):
        """A condition that holds if a place matches a pattern that binds nothing."""
        if p.k == "por":
            return "(" + " || ".join(self.test(q, place, t) for q in p.alts) + ")"
        if p.k == "pwild":
            return "true"
        if p.k == "pconst":
            if p.e.k == "str" and t == STR:
                if len(p.e.v) != 1 or not isinstance(p.e.v[0], str):
                    self.err(p, "a pattern cannot interpolate")
                return f"{place}.as_str() == {self.rust_str(p.e.v[0])}"
            return f"{place} == {self.value(p.e, t)}"
        if p.k == "ptype" and not p.name:
            return f"{self.casted(place, t, self.check_type(p.ty, p), p)}.is_some()"
        if p.k == "pvar" and (p.name == "None" and t[0] == "Option" or self.enum_ctor(t, p.name, 0)):
            p = N("pctor", p.line, owner=None, name=p.name, ps=[])
        if p.k == "pctor":
            parts = self.parts(p, t)
            if all(q.k == "pwild" for q, _, _ in parts):
                holes = f"({', '.join('_' for _ in parts)})" if parts else ""
                return f"matches!(&{place}, {self.path(p, t)}{holes})"
        self.err(p, "this pattern is not supported as an alternative")

    # ---- Statements
    def block(self, ss, want, scope=True):
        """Generates a block. `want` is the type of its value, None if that is to be inferred."""
        if scope:
            self.push()
        out, ty = [], UNIT
        names = {}
        for i, s in enumerate(ss):
            if s.k == "func":
                names.setdefault(s.name, []).append(s)
        for i, s in enumerate(ss):
            last = i == len(ss) - 1
            if s.k in ("var", "func", "assign", "while", "dowhile", "for"):
                code = self.local_func(s, names[s.name]) if s.k == "func" else getattr(self, "s_" + s.k)(s)
                out.append(code + "\n")
                ty = UNIT
                continue
            if last and want != UNIT:
                code, ty = self.expr(s, want)
                if prune(ty) == NEVER:
                    out.append(code + ("\n" if s.k in ("if", "match") else ";\n"))
                else:
                    out.append(self.coerce(code, ty, want, s) + ("\n" if prune(ty) != UNIT else ";\n"))
                    ty = want if want is not None else ty
                continue
            if s.k in ("if", "match", "try", "synchronized"):
                code, t = getattr(self, "x_" + s.k)(s, UNIT, True)
            else:
                code, t = self.expr(s)
            ty = NEVER if prune(t) == NEVER else UNIT
            out.append(code + ";\n")
            if ty == NEVER and not last:
                self.err(ss[i + 1], "this code is never reached")
        if scope:
            self.pop()
        if want is not None and want != UNIT and prune(ty) == UNIT and not isinstance(prune(want), TV):
            self.err(ss[-1] if ss else None, f"expected a value of {self.show(want)}")
        return "".join(out), ty

    def s_var(self, s):
        ty = self.check_type(s.ty, s) if s.ty else None
        if s.pat.k != "pvar":
            if s.init is None:
                self.err(s, "this declaration needs a value")
            code, got = self.expr(s.init, ty)
            code = self.coerce(code, got, ty, s)
            v = self.fresh("whole")
            return f"let {v} = {code};\n" + self.bind_pattern(s.pat, v, ty or got, s.mut)
        if s.pat.name in self.scopes[-1]:
            self.err(s, f"{s.pat.name} is declared twice")
        mut = "mut " if s.mut else ""
        rust = self.rust_local(s.pat.name)
        if s.init is None:
            if ty is None:
                self.err(s, f"{s.pat.name} needs a type or a value")
            if id(s.pat) in self.shared:
                self.err(s, f"{s.pat.name} needs an initial value, since a closure uses it")
            sym = Sym("local", s.pat.name, rust, ty, s.mut, s.pat)
            if not s.mut:
                sym.node = s
            sym.unset = True
            self.declare(s.pat.name, sym)
            if id(sym.node) in self.late:
                return f"let {rust}: cj::Shared<Option<{self.rust(ty)}>> = cj::shared(None);"
            return f"let {mut}{rust}: {self.rust(ty)};"
        code, got = self.expr(s.init, ty)
        code = self.coerce(code, got, ty, s)
        t = ty if ty is not None else got
        if prune(t) == NEVER:
            self.err(s, "this value never exists")
        self.declare(s.pat.name, Sym("local", s.pat.name, rust, t, s.mut, s.pat))
        if id(s.pat) in self.shared:
            return f"let {rust}: cj::Shared<{self.rust(t)}> = cj::shared({code});"
        return f"let {mut}{rust}: {self.rust(t)} = {code};"

    def bind_pattern(self, p, place, ty, mut):
        """Declares the variables of a pattern that always matches."""
        t = prune(ty)
        if p.k == "pwild":
            return ""
        if p.k == "pvar":
            s = self.declare(p.name, Sym("local", p.name, self.rust_local(p.name), ty, mut, p))
            code = self.copy(place, ty)
            if id(p) in self.shared:
                return f"let {s.rust} = cj::shared({code});\n"
            return f"let {'mut ' if mut else ''}{s.rust} = {code};\n"
        if p.k != "ptuple" or isinstance(t, TV) or t[0] != "tuple" or len(t) - 1 != len(p.ps):
            self.err(p, f"this pattern does not match {self.show(t)}")
        return "".join(self.bind_pattern(q, f"{place}.{i}", t[i + 1], mut) for i, q in enumerate(p.ps))

    def local_func(self, f, group):
        """A nested function: a plain fn if it captures nothing, else a closure."""
        sym = self.scopes[-1].get(f.name)
        if f.tparams:
            self.err(f, "a generic nested function is not supported")
        f.owner, f.nested, f.closure = None, True, False
        k = group.index(f)
        f.rust = self.rust_local(f.name) + (f"_{k + 1}" if k else "")
        if not sym:
            sym = self.declare(f.name, Sym("func", f.name, f.rust, fn=[], node=f))
        sym.fn.append(f)
        ret = self.ret_of(f)
        code = f"fn {f.rust}{self.signature(f)} {{\n{self.body(f, ret)}}}"
        captures = {k: c for k, c in self.last_fn.captures.items()}
        if not captures:
            return code
        if f.ret is not None and self.calls_itself(f.body, f.name):
            self.err(f, f"nested function {f.name}() calls itself and uses variables around it, which is not supported")
        f.closure, sym.cell = True, True
        code, ty = self.closure(f, [(p.name, self.check_type(p.ty, p), p) for p in f.params], f.body, ret)
        return f"let {f.rust}: {self.rust(ty)} = {code};"

    def calls_itself(self, x, name):
        if isinstance(x, N):
            return x.k == "name" and x.name == name or any(self.calls_itself(v, name) for k, v in x.__dict__.items()
                                                           if k != "owner")
        return isinstance(x, (list, tuple)) and any(self.calls_itself(v, name) for v in x)

    def s_assign(self, s):
        t = s.target
        if t.k == "tuple":
            if s.op:
                self.err(s, "a tuple cannot be assigned so")
            vs = [self.fresh("value") for _ in t.es]
            tys = [self.target_type(e) for e in t.es]
            code = self.value(s.value, ("tuple", *tys))
            return f"let ({', '.join(vs)}) = {code};\n" + "\n".join(
                self.store(e, v, ty) for e, v, ty in zip(t.es, vs, tys))
        if t.k == "name" and t.name == "_":
            return f"let _ = {self.expr(s.value)[0]};"
        before = ""
        if s.op and t.k == "index" and not self.pure(t.i):
            # The index runs once, though it is used twice.
            code, ty = self.expr(t.i)
            v = self.fresh("at")
            self.declare(v, Sym("local", v, v, ty, node=t))
            before = f"let {v} = {code};\n"
            t = N("index", t.line, e=t.e, i=N("name", t.line, name=v, targs=()))
        if s.op and not self.pure(t):
            self.err(s, f"the target of {s.op}= must not have effects")
        sym = self.lookup(t.name) if t.k == "name" else None
        if sym and sym.kind == "local" and sym.ty is not None:
            ty = sym.ty
        else:
            ty = self.target_type(t)
        value = N("bin", s.line, op=s.op, a=t, b=s.value) if s.op else s.value
        return before + self.store(t, self.value(value, ty), ty)

    def pure(self, e):
        return e.k in ("name", "num", "this", "str", "bool", "rune") or e.k in ("member", "paren") and self.pure(e.e) or \
            e.k == "index" and self.pure(e.e) and self.pure(e.i) or e.k == "bin" and self.pure(e.a) and self.pure(e.b)

    def loop_body(self, body, label):
        self.labels.append(label)
        code, _ = self.block(body, UNIT)
        self.labels.pop()
        return code

    def s_while(self, s):
        label = self.fresh("loop")
        if not any(c.k == "let" for c in s.cond):
            c = " && ".join(self.value(c, BOOL) for c in s.cond)
            return f"'{label}: while {c} {{\n{self.loop_body(s.body, label)}}}"
        self.push()
        o, k = self.conditions(s.cond)
        body = self.loop_body(s.body, label)
        self.pop()
        return f"'{label}: loop {{\n{o}{body}continue '{label};\n{'}' * k}\nbreak;\n}}"

    def s_dowhile(self, s):
        label = self.fresh("loop")
        if self.has_continue(s.body):
            self.err(s, "continue in a do-while loop is not supported")
        return f"'{label}: loop {{\n{self.loop_body(s.body, label)}if !({self.value(s.cond, BOOL)}) {{ break; }}\n}}"

    def has_continue(self, x):
        if isinstance(x, N):
            return x.k == "continue" or x.k not in ("while", "for", "dowhile", "lambda", "func") and any(
                self.has_continue(v) for k, v in x.__dict__.items() if k not in ("owner", "k"))
        return isinstance(x, (list, tuple)) and any(map(self.has_continue, x))

    def s_for(self, s):
        code, ty = self.expr(s.it)
        t = prune(ty)
        if isinstance(t, TV):
            self.err(s, "the type of what `for` runs over is not known")
        label, v, risky = self.fresh("loop"), self.fresh("item"), False
        if t[0] == "Range":
            it, item = code, I64
        elif t[0] in ("Array", "ArrayList"):
            it, item, risky = f"{code}.iter()", t[1], t[0] == "ArrayList"
        elif t[0] == "HashSet":
            it, item = f"{code}.to_vec()", t[1]
        elif t[0] == "HashMap":
            it, item = f"{code}.to_vec()", ("tuple", *t[1:])
        elif t[0] == "String":
            it, item = f"{code}.into_bytes()", ("UInt8",)
        else:
            fs, m, _ = self.methods_of(t, "iterator")
            r = fs and self.result(fs[0], m)
            n = r and self.methods_of(r, "next")[0]
            if not n:
                self.err(s, f"`for` over {self.show(t)} is not supported")
            o, m2, _ = self.methods_of(r, "next")
            opt = self.result(o[0], m2)
            risky, each = self.catches, "cursor.next().transpose()" if self.catches else "cursor.next()"
            it, item = f"{{ let cursor = {self.may(f'{code}.iterator()')}; std::iter::from_fn(move || {each}) }}", opt[1]
        self.push()
        head = f"let {v} = {self.may(v) if self.catches else f'cj::sure({v})'};\n" if risky else ""
        head += self.bind_pattern(s.pat, v, item, False)
        if s.where is not None:
            head += f"if !({self.value(s.where, BOOL)}) {{ continue; }}\n"
        body = self.loop_body(s.body, label)
        self.pop()
        return f"'{label}: for {v} in {it} {{\n{head}{body}}}"


def ascii_names(code):
    """Spells names in ASCII, as Rattle requires. Strings and characters stay as they are."""
    def spell(m):
        if m.group(1) is None:
            return m.group()
        return "".join(c if c.isascii() else f"_u{ord(c):x}" for c in m.group())
    return re.sub(r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])'|([^\W\d]\w*)''', spell, code, flags=re.S)


def translate_as(src):
    """Translates a Cangjie program. Gives the text of main.rt without its header, and whether it uses threads."""
    g = Gen(src)
    return ascii_names(g.run()), g.threads


def translate(src):
    return translate_as(src)[0]
