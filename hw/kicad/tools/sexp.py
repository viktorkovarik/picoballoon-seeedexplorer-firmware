"""Minimal KiCad s-expression reader + helpers for symbols and footprints."""
import re

TOK = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')


def parse(text):
    stack = [[]]
    for m in TOK.finditer(text):
        t = m.group(0)
        if t == '(':
            stack.append([])
        elif t == ')':
            x = stack.pop()
            stack[-1].append(x)
        elif t[0] == '"':
            stack[-1].append(Str(t[1:-1].replace('\\"', '"').replace('\\\\', '\\')))
        else:
            stack[-1].append(t)
    return stack[0][0]


class Str(str):
    """Quoted string atom (kept distinct from bare atoms when re-serialising)."""


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def first(node, key):
    r = find(node, key)
    return r[0] if r else None


def dump(node, indent=0):
    if isinstance(node, Str):
        return '"' + node.replace('\\', '\\\\').replace('"', '\\"') + '"'
    if not isinstance(node, list):
        return str(node)
    simple = all(not isinstance(c, list) for c in node)
    if simple:
        return '(' + ' '.join(dump(c) for c in node) + ')'
    pad = '\t' * (indent + 1)
    parts = []
    for c in node:
        parts.append(dump(c, indent + 1) if isinstance(c, list) else dump(c))
    head = []
    rest = []
    for c, p in zip(node, parts):
        (rest if isinstance(c, list) or rest else head).append(p)
    return '(' + ' '.join(head) + ''.join('\n' + pad + p for p in rest) + '\n' + '\t' * indent + ')'


def load_symbol(lib_path, name):
    """Return the symbol node, with `extends` resolved into a standalone symbol."""
    lib = parse(open(lib_path).read())
    syms = {s[1]: s for s in find(lib, 'symbol')}
    s = syms[name]
    ext = first(s, 'extends')
    if ext:
        base = syms[ext[1]]
        props = {p[1]: p for p in find(s, 'property')}
        new = ['symbol', Str(name)]
        for c in base[2:]:
            if isinstance(c, list) and c[0] == 'property' and c[1] in props:
                new.append(props.pop(c[1]))
            elif isinstance(c, list) and c[0] == 'symbol':
                sub = list(c)
                sub[1] = Str(str(c[1]).replace(str(base[1]), name, 1))
                new.append(sub)
            else:
                new.append(c)
        for p in props.values():
            new.append(p)
        s = new
    return s


def symbol_pins(sym):
    """[(number, name, x, y)] in symbol coordinates (y up)."""
    out = []

    def walk(n):
        for c in n:
            if isinstance(c, list):
                if c[0] == 'pin':
                    at = first(c, 'at')
                    out.append((str(first(c, 'number')[1]), str(first(c, 'name')[1]), float(at[1]), float(at[2])))
                else:
                    walk(c)
    walk(sym)
    return out


def footprint_pads(path):
    fp = parse(open(path).read())
    pads = []
    for p in find(fp, 'pad'):
        at = first(p, 'at')
        size = first(p, 'size')
        pads.append({'n': str(p[1]), 'type': p[2], 'shape': p[3], 'x': float(at[1]), 'y': float(at[2]),
                     'w': float(size[1]), 'h': float(size[2])})
    return pads
