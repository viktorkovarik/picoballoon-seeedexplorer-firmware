"""Helpers for writing KiCad 10 schematics/symbol libraries as s-expressions (used by generator scripts).

    import sys; sys.path.insert(0, '<skill>/scripts')
    from schgen import uid, font, pin, prop, rename_lib_symbol
    from sexp import Str, dump, load_symbol, symbol_pins

See examples/gen_adapter_sch.py for a complete minimal generator (symbols from the stock libraries, one net
label per connected pin, no-connect flags on the rest, PWR_FLAGs, project + lib tables).
"""
import uuid

from sexp import Str


def uid():
    return Str(str(uuid.uuid4()))


def font(size=1.27, hide=False):
    eff = ['effects', ['font', ['size', size, size]]]
    if hide:
        eff.append(['hide', 'yes'])
    return eff


def pin(typ, x, y, rot, name, num, hidden_name=False):
    p = ['pin', typ, 'line', ['at', x, y, rot], ['length', 2.54],
         ['name', Str(name), font()], ['number', Str(str(num)), font()]]
    if hidden_name:
        p.insert(3, ['hide', 'yes'])
    return p


def prop(name, value, x, y, hide=False):
    return ['property', Str(name), Str(value), ['at', x, y, 0], font(hide=hide)]


def rename_lib_symbol(sym, newname):
    """Return a copy of a symbol node named `newname` (sub-units keep the bare name)."""
    old = str(sym[1])
    bare = newname.split(':', 1)[-1]
    out = ['symbol', Str(newname)]
    for c in sym[2:]:
        if isinstance(c, list) and c[0] == 'symbol':
            c = list(c)
            c[1] = Str(str(c[1]).replace(old, bare, 1))
        out.append(c)
    return out
