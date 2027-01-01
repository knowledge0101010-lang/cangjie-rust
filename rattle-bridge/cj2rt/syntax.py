"""Lexer and parser for the supported Cangjie subset."""
import re


class CjError(Exception):
    def __init__(self, line, msg):
        super().__init__(f"line {line}: {msg}")
        self.line, self.msg = line, msg


class N:
    """An AST node: a kind, a line and named children."""
    def __init__(self, k, line, **kw):
        self.k, self.line = k, line
        self.__dict__.update(kw)

    def __repr__(self):
        return f"N({self.__dict__})"


class Tok:
    __slots__ = ("k", "v", "line", "nl", "pos", "end")

    def __init__(self, k, v, line, nl, pos, end):
        self.k, self.v, self.line, self.nl, self.pos, self.end = k, v, line, nl, pos, end


OPS = ["..=", "**=", "<<=", ">>=", "&&=", "||=", "..", "=>", "->", "<-", "<:", "|>", "~>", "??", "**", "++", "--",
       "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "==", "!=", "<=", ">=", "&&", "||", "<<",
       "+", "-", "*", "/", "%", "&", "|", "^", "!", "<", ">", "=", "(", ")", "[", "]", "{", "}",
       ",", ".", ":", ";", "?", "@", "$", "#"]
NUM = re.compile(r"0x[0-9a-fA-F_]+|0b[01_]+|0o[0-7_]+|(\d[\d_]*)(\.\d[\d_]*)?([eE][+-]?\d+)?")
SUFFIX = re.compile(r"(i8|i16|i32|i64|u8|u16|u32|u64|f16|f32|f64)\b")
IDENT = re.compile(r"`?[^\W\d]\w*`?")
ESC = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"', "'": "'", "$": "$", "b": "\b"}


def lex(src, line=1):
    toks, i, n, nl = [], 0, len(src), False

    def escape(i):
        c = src[i + 1]
        if c == "u":
            j = src.index("}", i)
            return chr(int(src[i + 3:j], 16)), j + 1
        if c not in ESC:
            raise CjError(line, f"unknown escape \\{c}")
        return ESC[c], i + 2

    def string(i):
        nonlocal line
        start = line
        q = src[i]
        multi = src.startswith(q * 3, i)
        close = q * 3 if multi else q
        i += len(close)
        if multi:
            m = re.compile(r"[ \t]*\r?\n").match(src, i)
            if not m:
                raise CjError(line, "a multi-line string must start on a new line")
            i = m.end()
            line += 1
        parts, buf = [], ""
        while True:
            if i >= n or (src[i] == "\n" and not multi):
                raise CjError(start, "unterminated string")
            if src.startswith(close, i):
                break
            c = src[i]
            if c == "\\":
                e, i = escape(i)
                buf += e
            elif src.startswith("${", i):
                j, depth = i + 2, 1
                while depth:
                    if j >= n:
                        raise CjError(start, "unterminated interpolation")
                    if src[j] in "\"'":
                        _, j = string(j)
                        continue
                    depth += {"{": 1, "}": -1}.get(src[j], 0)
                    j += 1
                if buf:
                    parts.append(buf)
                    buf = ""
                parts.append(Parser(lex(src[i + 2:j - 1], line)).stmts_to_end())
                i = j
            else:
                if c == "\n":
                    line += 1
                buf += c
                i += 1
        if buf or not parts:
            parts.append(buf)
        return parts, i + len(close)

    while i < n:
        c = src[i]
        if c == "\n":
            line, nl, i = line + 1, True, i + 1
            continue
        if c.isspace():
            i += 1
            continue
        if src.startswith("//", i):
            i = src.find("\n", i)
            i = n if i < 0 else i
            continue
        if src.startswith("/*", i):
            depth, j = 1, i + 2
            while depth:
                if j >= n:
                    raise CjError(line, "unterminated comment")
                if src.startswith("/*", j):
                    depth, j = depth + 1, j + 2
                elif src.startswith("*/", j):
                    depth, j = depth - 1, j + 2
                else:
                    if src[j] == "\n":
                        line, nl = line + 1, True
                    j += 1
            i = j
            continue
        at, start = line, i
        raw = re.compile(r"(#+)(\"|')").match(src, i)
        byte = re.compile(r"b'(\\.|[^\\'])'").match(src, i)
        rune = re.compile(r"r(['\"])").match(src, i)
        if raw:
            end = raw.group(2) + raw.group(1)
            j = src.find(end, raw.end())
            if j < 0:
                raise CjError(line, "unterminated raw string")
            k, v, i = "str", [src[raw.end():j]], j + len(end)
            line += src.count("\n", start, i)
        elif byte:
            text = byte.group(1)
            k, v, i = "num", (str(ord(ESC[text[1]] if text[0] == "\\" else text)), "u8", False), byte.end()
        elif rune:
            parts, i = string(i + 1)
            if len(parts) != 1 or not isinstance(parts[0], str) or len(parts[0]) != 1:
                raise CjError(line, "a rune literal holds one character")
            k, v = "rune", parts[0]
        elif c in "\"'":
            v, i = string(i)
            k = "str"
        elif c.isdigit():
            m = NUM.match(src, i)
            i = m.end()
            s = SUFFIX.match(src, i)
            if s:
                i = s.end()
            k, v = "num", (m.group().replace("_", ""), s and s.group(), bool(m.group(2) or m.group(3)))
        elif (m := IDENT.match(src, i)):
            k, v, i = "id", m.group(), m.end()
            if v in KEYWORDS:
                k = "kw"
            v = v.strip("`")
        else:
            op = next((o for o in OPS if src.startswith(o, i)), None)
            if op is None:
                raise CjError(line, f"unexpected character {c!r}")
            k, v, i = "op", op, i + len(op)
        toks.append(Tok(k, v, at, nl, start, i))
        nl = False
    toks.append(Tok("eof", "", line, True, n, n))
    return toks


KEYWORDS = set("""as break case catch class const continue do else enum extend false finally for foreign func if import in
init inout interface is let macro main match mut open operator override package private prop protected public quote
redef return sealed spawn static struct super synchronized This this throw true try type unsafe var where while
internal abstract""".split())
SOFT = {"open", "override", "redef", "sealed", "abstract", "internal", "public", "private", "protected", "main"}
MODS = {"public", "private", "protected", "internal", "open", "override", "redef", "sealed", "abstract", "static",
        "mut", "const", "unsafe", "operator", "foreign"}
BIN = [["|>", "~>"], ["??"], ["||"], ["&&"], ["|"], ["^"], ["&"], ["==", "!="], ["<", "<=", ">", ">=", "is", "as"],
       ["<<", ">>"], ["+", "-"], ["*", "/", "%"]]
ASSIGN = {"=", "+=", "-=", "*=", "/=", "%=", "**=", "&=", "|=", "^=", "<<=", ">>=", "&&=", "||="}


class Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    # Tokens
    @property
    def c(self):
        return self.t[self.i]

    def err(self, msg, tok=None):
        raise CjError((tok or self.c).line, msg)

    def at(self, *vs):
        return self.c.k in ("op", "kw") and self.c.v in vs

    def opt(self, *vs):
        if self.at(*vs):
            self.i += 1
            return self.t[self.i - 1]

    def eat(self, v):
        return self.opt(v) or self.err(f"expected {v!r}, found {self.c.v or 'end of file'!r}")

    def ident(self):
        if self.c.k == "id" or (self.c.k == "kw" and self.c.v in SOFT):
            self.i += 1
            return self.t[self.i - 1].v
        self.err(f"expected a name, found {self.c.v!r}")

    def attempt(self, f):
        i = self.i
        try:
            r = f()
            if r is not None:
                return r
        except CjError:
            pass
        self.i = i

    # Types: ("Name", args..), ("fn", ret, params..), ("tuple", ..)
    def type(self):
        if self.opt("?"):
            return ("Option", self.type())
        if self.opt("("):
            ts = []
            while not self.at(")"):
                if self.c.k == "id" and self.t[self.i + 1].v == ":":
                    self.i += 2
                ts.append(self.type())
                if not self.opt(","):
                    break
            self.eat(")")
            if self.opt("->"):
                return ("fn", self.type(), *ts)
            return ts[0] if len(ts) == 1 else ("tuple", *ts)
        name = self.ident()
        while self.opt("."):
            name = self.ident()
        if name == "VArray":
            self.err("VArray is not supported")
        return (name, *self.type_args())

    def type_args(self):
        args = []
        if self.opt("<"):
            while True:
                args.append(self.type())
                if not self.opt(","):
                    break
            self.eat(">")
        return tuple(args)

    def tparams(self):
        ps = []
        if self.opt("<"):
            while True:
                ps.append(self.ident())
                if not self.opt(","):
                    break
            self.eat(">")
        return ps

    def bounds(self):
        out = {}
        if self.opt("where"):
            while True:
                name = self.ident()
                self.eat("<:")
                bs = [self.type()]
                while self.opt("&"):
                    bs.append(self.type())
                out.setdefault(name, []).extend(bs)
                if not self.opt(","):
                    break
        return out

    # Declarations
    def program(self):
        ds = []
        while self.c.k != "eof":
            if self.opt(";"):
                continue
            if self.opt("package", "import"):
                while not self.c.nl:
                    self.i += 1
                continue
            ds.append(self.decl())
        return ds

    def decl(self, owner=None):
        line = self.c.line
        if self.at("@"):
            self.err("macros and annotations are not supported")
        mods = set()
        while self.c.k == "kw" and self.c.v in MODS and self.t[self.i + 1].v not in ("(", ":", "=", "."):
            mods.add(self.c.v)
            self.i += 1
        for m in ("foreign", "unsafe"):
            if m in mods:
                self.err(f"'{m}' is not supported")
        if self.at("main") and not owner:
            self.i += 1
            return self.func_rest("main", mods, line)
        if self.opt("func"):
            if "operator" in mods:
                name = ""
                while not self.at("(") or name == "":
                    name += self.c.v
                    self.i += 1
                    if name == "(":
                        self.err("'operator func ()' is not supported")
            else:
                name = self.ident()
            return self.func_rest(name, mods, line)
        if self.at("let", "var"):
            return self.var(mods)
        if self.at("class", "struct", "interface", "enum", "extend"):
            return self.type_decl(mods)
        if owner and self.opt("init"):
            return self.func_rest("init", mods, line)
        if owner and self.opt("prop"):
            name = self.ident()
            self.eat(":")
            ty, get, set_ = self.type(), None, None
            if self.opt("{"):
                while not self.opt("}"):
                    which = self.ident()
                    self.eat("(")
                    p = None if self.at(")") else self.ident()
                    self.eat(")")
                    if which == "get":
                        get = self.block()
                    elif which == "set":
                        set_ = (p, self.block())
                    else:
                        self.err("a property holds get() and set()")
            return N("prop", line, name=name, ty=ty, get=get, set=set_, mods=mods)
        if owner and self.c.k == "id" and self.c.v == owner:
            self.i += 1
            f = self.func_rest("init", mods, line)
            f.primary = True
            return f
        if self.at("type", "macro"):
            self.err(f"'{self.c.v}' declarations are not supported")
        self.err(f"expected a declaration, found {self.c.v!r}")

    def func_rest(self, name, mods, line):
        tps = self.tparams()
        ps = self.params()
        ret = self.type() if self.opt(":") else None
        bounds = self.bounds()
        body = self.block() if self.at("{") else None
        return N("func", line, name=name, tparams=tps, params=ps, ret=ret, bounds=bounds, body=body, mods=mods,
                 primary=False)

    def params(self):
        self.eat("(")
        ps = []
        while not self.at(")"):
            line, field, mods = self.c.line, None, set()
            while self.c.k == "kw" and self.c.v in ("public", "private", "protected", "internal"):
                mods.add(self.c.v)
                self.i += 1
            if self.at("let", "var"):
                field = self.c.v
                self.i += 1
            name = self.ident()
            named = bool(self.opt("!"))
            self.eat(":")
            ty = self.type()
            default = self.expr() if self.opt("=") else None
            ps.append(N("param", line, name=name, named=named, ty=ty, default=default, field=field))
            if not self.opt(","):
                break
        self.eat(")")
        return ps

    def var(self, mods=()):
        line = self.c.line
        kw = self.c.v
        self.i += 1
        pat = self.pattern(binding=True)
        ty = self.type() if self.opt(":") else None
        init = self.expr() if self.opt("=") else None
        return N("var", line, mut=kw == "var", pat=pat, ty=ty, init=init, mods=mods)

    def type_decl(self, mods):
        line, kind = self.c.line, self.c.v
        self.i += 1
        target = None
        if kind == "extend":
            target = self.type()
            name, tps = target[0], []
        else:
            name, tps = self.ident(), self.tparams()
        supers = []
        if self.opt("<:"):
            while True:
                supers.append(self.type())
                if not self.opt("&"):
                    break
        bounds = self.bounds()
        self.eat("{")
        ctors, members = [], []
        if kind == "enum":
            self.opt("|")
            while True:
                cl, cn, args = self.c.line, self.ident(), []
                if self.opt("("):
                    while not self.at(")"):
                        args.append(self.type())
                        if not self.opt(","):
                            break
                    self.eat(")")
                ctors.append(N("ctor", cl, name=cn, args=args))
                if not self.opt("|"):
                    break
        while not self.opt("}"):
            if not self.opt(";"):
                members.append(self.decl(owner=name))
        return N("type", line, kind=kind, name=name, tparams=tps, supers=supers, bounds=bounds, ctors=ctors,
                 members=members, mods=mods, target=target)

    # Statements
    def block(self):
        self.eat("{")
        ss = []
        while not self.opt("}"):
            if self.c.k == "eof":
                self.err("expected '}'")
            if not self.opt(";"):
                ss.append(self.stmt())
        return ss

    def stmts_to_end(self):
        ss = []
        while self.c.k != "eof":
            if not self.opt(";"):
                ss.append(self.stmt())
        return ss

    def stmt(self):
        line = self.c.line
        if self.at("let", "var"):
            return self.var()
        if self.at("func"):
            return self.decl()
        if self.at("class", "struct", "interface", "enum", "extend"):
            self.err("types can be declared only at the top level")
        if self.opt("while"):
            self.eat("(")
            c = self.cond()
            self.eat(")")
            return N("while", line, cond=c, body=self.block())
        if self.opt("do"):
            b = self.block()
            self.eat("while")
            self.eat("(")
            c = self.expr()
            self.eat(")")
            return N("dowhile", line, cond=c, body=b)
        if self.opt("for"):
            self.eat("(")
            p = self.pattern(binding=True)
            self.eat("in")
            it = self.expr()
            w = self.expr() if self.opt("where") else None
            self.eat(")")
            return N("for", line, pat=p, it=it, where=w, body=self.block())
        e = self.expr()
        if self.c.k == "op" and self.c.v in ASSIGN and not self.c.nl:
            op = self.c.v
            self.i += 1
            return N("assign", line, op=op[:-1], target=e, value=self.expr())
        if self.at("++", "--") and not self.c.nl:
            op = self.c.v[0]
            self.i += 1
            return N("assign", line, op=op, target=e, value=N("num", line, v=("1", None, False)))
        if not (self.c.nl or self.at("}", ";", ")", "case") or self.c.k == "eof"):
            self.err(f"unexpected {self.c.v!r}")
        return e

    # Patterns
    def pattern(self, binding=False):
        first = self.pattern1(binding)
        if binding or not self.at("|"):
            return first
        alts = [first]
        while self.opt("|"):
            alts.append(self.pattern1(binding))
        return N("por", first.line, alts=alts)

    def pattern1(self, binding):
        line = self.c.line
        if self.opt("("):
            ps = [self.pattern(binding)]
            while self.opt(","):
                ps.append(self.pattern(binding))
            self.eat(")")
            return ps[0] if len(ps) == 1 else N("ptuple", line, ps=ps)
        if self.c.k in ("num", "str", "rune") or self.at("-", "true", "false"):
            return N("pconst", line, e=self.unary())
        name = self.ident()
        if name == "_":
            if not binding and self.opt(":"):
                return N("ptype", line, name=None, ty=self.type())
            return N("pwild", line)
        if binding:
            return N("pvar", line, name=name, node=None)
        owner = None
        self.attempt(lambda: self.type_args() if self.at("<") else None)
        while self.opt("."):
            owner, name = name, self.ident()
        if self.opt("("):
            ps = []
            while not self.at(")"):
                ps.append(self.pattern())
                if not self.opt(","):
                    break
            self.eat(")")
            return N("pctor", line, owner=owner, name=name, ps=ps)
        if owner:
            return N("pctor", line, owner=owner, name=name, ps=[])
        if self.opt(":"):
            return N("ptype", line, name=name, ty=self.type())
        return N("pvar", line, name=name)

    # Expressions
    def cond(self):
        """A condition, whose conjuncts may be `let P <- e`."""
        line, cs = self.c.line, []
        while True:
            if self.opt("let"):
                p = self.pattern()
                self.eat("<-")
                cs.append(N("let", line, pat=p, e=self.binary(4)))
            else:
                cs.append(self.binary(4) if cs or self.has_let() else self.expr())
            if not self.opt("&&"):
                break
        return cs

    def has_let(self):
        depth, j = 0, self.i
        while depth >= 0 and self.t[j].k != "eof":
            v = self.t[j].v if self.t[j].k in ("op", "kw") else ""
            depth += (v in ("(", "{", "[")) - (v in (")", "}", "]"))
            if v == "let" and depth == 0:
                return True
            j += 1
        return False

    def expr(self):
        line = self.c.line
        a = self.binary(0)
        if self.at("..", "..="):
            closed = self.c.v == "..="
            self.i += 1
            b = None if self.at("]") else self.binary(0)
            step = None
            if self.at(":") and not self.c.nl:
                self.i += 1
                step = self.binary(0)
            return N("range", line, a=a, b=b, step=step, closed=closed)
        return a

    def binop(self, level):
        t = self.c
        if t.k not in ("op", "kw") or (t.nl and t.v in ("-", "*", "&", "<", "|", "^")):
            return None
        if ">>" in BIN[level] and t.v == ">" and self.t[self.i + 1].v == ">" and self.t[self.i + 1].pos == t.end:
            self.i += 2
            return ">>"
        if t.v == ">" and self.t[self.i + 1].v in (">", ">=") and self.t[self.i + 1].pos == t.end:
            return None
        if t.v in BIN[level]:
            self.i += 1
            return t.v

    def binary(self, level):
        if level == len(BIN):
            return self.power()
        right = level == 1
        a = self.binary(level + 1)
        while (op := self.binop(level)):
            line = self.t[self.i - 1].line
            if op in ("is", "as"):
                a = N(op, line, e=a, ty=self.type())
            else:
                a = N("bin", line, op=op, a=a, b=self.binary(level if right else level + 1))
        return a

    def power(self):
        a = self.unary()
        if self.at("**"):
            line = self.c.line
            self.i += 1
            return N("bin", line, op="**", a=a, b=self.power())
        return a

    def unary(self):
        line = self.c.line
        t = self.opt("-", "!")
        if t:
            e = self.unary()
            if t.v == "-" and e.k == "num" and not e.v[0].startswith("-"):
                return N("num", line, v=("-" + e.v[0], *e.v[1:]))
            return N("un", line, op=t.v, e=e)
        return self.postfix()

    def args(self):
        self.eat("(")
        out = []
        while not self.at(")"):
            name = None
            if self.c.k == "id" and self.t[self.i + 1].v == ":":
                name = self.ident()
                self.i += 1
            out.append((name, self.expr()))
            if not self.opt(","):
                break
        self.eat(")")
        return out

    def postfix(self):
        e = self.primary()
        while True:
            line = self.c.line
            if self.at("(") and not self.c.nl:
                e = N("call", line, f=e, args=self.args(), targs=())
                self.trailing(e)
            elif self.at("{") and not self.c.nl and e.k in ("name", "member"):
                call = N("call", line, f=e, args=[], targs=())
                if not self.trailing(call):
                    return e
                e = call
            elif self.at("[") and not self.c.nl:
                self.i += 1
                i = self.expr()
                self.eat("]")
                e = N("index", line, e=e, i=i)
            elif self.at("?") and self.t[self.i + 1].v == ".":
                self.i += 2
                e = N("safe", line, e=e, name=self.ident(), args=self.args() if self.at("(") else None)
            elif self.at("."):
                self.i += 1
                e = N("member", line, e=e, name=self.ident(), targs=())
                self.generic(e)
            else:
                return e

    def trailing(self, call):
        if self.at("{") and not self.c.nl:
            lam = self.attempt(self.lambda_)
            if lam:
                call.args.append((None, lam))
            return lam

    def generic(self, e):
        def go():
            ts = self.type_args()
            return ts if self.at("(", ".", ")", ",") else None
        if self.at("<") and not self.c.nl:
            e.targs = self.attempt(go) or ()

    def lambda_(self):
        line = self.c.line
        self.eat("{")
        ps = []
        while not self.at("=>"):
            pl, name = self.c.line, self.ident()
            ps.append(N("param", pl, name=name, ty=self.type() if self.opt(":") else None))
            if not self.opt(","):
                break
        self.eat("=>")
        ss = []
        while not self.opt("}"):
            if self.c.k == "eof":
                self.err("expected '}'")
            if not self.opt(";"):
                ss.append(self.stmt())
        return N("lambda", line, params=ps, body=ss)

    def primary(self):
        t = self.c
        line = t.line
        if t.k in ("num", "str", "rune"):
            self.i += 1
            return N(t.k, line, v=t.v)
        if self.opt("true", "false"):
            return N("bool", line, v=t.v)
        if self.opt("this", "super"):
            return N(t.v, line)
        if self.opt("("):
            if self.opt(")"):
                return N("unit", line)
            es = [self.expr()]
            while self.opt(","):
                es.append(self.expr())
            self.eat(")")
            return N("paren", line, e=es[0]) if len(es) == 1 else N("tuple", line, es=es)
        if self.opt("["):
            es = []
            while not self.at("]"):
                es.append(self.expr())
                if not self.opt(","):
                    break
            self.eat("]")
            return N("array", line, es=es)
        if self.at("{"):
            return self.lambda_()
        if self.opt("if"):
            self.eat("(")
            c = self.cond()
            self.eat(")")
            then, els = self.block(), None
            if self.opt("else"):
                els = [self.primary()] if self.at("if") else self.block()
            return N("if", line, cond=c, then=then, els=els)
        if self.opt("match"):
            subj = None
            if self.opt("("):
                subj = self.expr()
                self.eat(")")
            self.eat("{")
            cases = []
            while not self.opt("}"):
                cl = self.eat("case").line
                p = self.pattern() if subj is not None else self.expr_or_wild()
                g = self.expr() if self.opt("where") else None
                self.eat("=>")
                body = []
                while not self.at("case", "}"):
                    if not self.opt(";"):
                        body.append(self.stmt())
                cases.append(N("case", cl, pat=p, guard=g, body=body))
            return N("match", line, e=subj, cases=cases)
        if self.opt("return"):
            e = None if self.c.nl or self.at("}", ";") else self.expr()
            return N("return", line, e=e)
        if self.opt("break", "continue"):
            return N(t.v, line)
        if self.opt("throw"):
            return N("throw", line, e=self.expr())
        if self.opt("try"):
            return self.try_(line)
        if t.k == "id" and t.v in ("perform", "resume") and self.t[self.i + 1].k == "id" and not self.t[self.i + 1].nl:
            self.err("effect handlers are not supported")
        if self.opt("spawn"):
            if not self.at("{"):
                self.err("spawn with a thread context is not supported")
            lam = self.attempt(self.lambda_)
            if lam and lam.params:
                self.err("the lambda of spawn takes no parameters")
            return N("spawn", line, body=lam.body if lam else self.block())
        if self.opt("synchronized"):
            self.eat("(")
            e = self.expr()
            self.eat(")")
            return N("synchronized", line, e=e, body=self.block())
        if t.k == "kw" and t.v in ( "quote", "unsafe"):
            self.err(f"'{t.v}' is not supported yet")
        if t.k == "id" or t.v in SOFT:
            e = N("name", line, name=self.ident(), targs=())
            self.generic(e)
            return e
        self.err(f"unexpected {t.v or 'end of file'!r}")

    def try_(self, line):
        held = []
        if self.opt("("):
            while not self.at(")"):
                rl, name = self.c.line, self.ident()
                ty = self.type() if self.opt(":") else None
                self.eat("=")
                held.append(N("var", rl, mut=False, pat=N("pvar", rl, name=name, node=None), ty=ty, init=self.expr(),
                              mods=()))
                if not self.opt(","):
                    break
            self.eat(")")
        body, catches, fin = self.block(), [], None
        while self.at("catch"):
            cl = self.eat("catch").line
            self.eat("(")
            name, types = self.ident(), None
            if self.opt(":"):
                types = [self.type()]
                while self.opt("|"):
                    types.append(self.type())
            elif name != "_":
                self.err("expected ':' and a type")
            self.eat(")")
            catches.append(N("catch", cl, name=name, types=types, body=self.block()))
        if self.c.k == "id" and self.c.v == "handle":
            self.err("effect handlers are not supported")
        if self.opt("finally"):
            fin = self.block()
        void = bool(held)
        # Each resource is closed as if by a `finally` of its own, before any `catch` of this `try`.
        for v in reversed(held):
            use = lambda m: N("call", v.line, f=N("member", v.line, e=N("name", v.line, name=v.pat.name, targs=()),
                                                  name=m, targs=()), args=[], targs=())
            close = N("if", v.line, cond=[N("un", v.line, op="!", e=use("isClosed"))], then=[use("close")], els=None)
            body = [v, N("try", v.line, body=body, catches=[], fin=[close], void=True, held=v.pat.name)]
        if not (catches or fin is not None or held):
            self.err("a try needs a catch or a finally")
        if held and not catches and fin is None:
            fin = []
        return N("try", line, body=body, catches=catches, fin=fin, void=void, held=None)

    def expr_or_wild(self):
        if self.c.k == "id" and self.c.v == "_":
            self.i += 1
            return N("pwild", self.c.line)
        return self.expr()


def parse(src):
    return Parser(lex(src)).program()
