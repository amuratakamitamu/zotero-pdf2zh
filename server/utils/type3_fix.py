"""Un-flip Type3 fonts drawn with a y-flipped FontMatrix *and* a y-flipped Tm (old dvips/Distiller PDFs).

BabelDOC re-emits formula glyphs with a plain `size Tf` and drops the Tm sign, so only
the FontMatrix flip survives and every formula comes out upside down. Removing both
flips (they cancel) leaves the page rendering identically before translation.
"""
import os
import re

import fitz

_TOKEN = re.compile(
    rb"\((?:\\.|[^\\()]|\((?:\\.|[^\\()])*\))*\)"  # literal string (1 level of nesting)
    rb"|<<|>>|<[0-9A-Fa-f\s]*>"
    rb"|/[^\s/<>\[\]()%{}]*"
    rb"|[+-]?(?:\d+\.?\d*|\.\d+)"
    rb"|[A-Za-z'\"*]+|[\[\]{}]|%[^\r\n]*",
    re.S,
)


def _neg(tok):
    return b"%g" % (-float(tok) + 0.0)


_INLINE_IMAGE = re.compile(rb"(\bBI\b.*?\bID\s.*?\sEI\b)", re.S)
_SHOW = (b"Tj", b"TJ", b"'", b'"')


def _rewrite(stream, flipped_names):
    """Return rewritten stream, or None if nothing to do / not safe to touch."""
    out, operands, in_flip, foreign, changed = [], [], False, False, False
    for i, seg in enumerate(_INLINE_IMAGE.split(stream)):
        if i % 2:  # inline image: copy verbatim
            out.append(seg)
            continue
        pos = 0
        for m in _TOKEN.finditer(seg):
            out.append(seg[pos:m.start()])
            pos = m.end()
            tok = m.group()
            if not (tok[:1].isalpha() or tok[:1] in b"'\"*"):
                operands.append(len(out))  # index of this operand in `out`
                out.append(tok)
                continue
            args = [out[j] for j in operands]
            if tok == b"Tm" and len(args) == 6:
                b_, c_, d_ = float(args[1]), float(args[2]), float(args[3])
                in_flip = d_ < 0 and b_ == 0 and c_ == 0
                if in_flip:
                    out[operands[3]] = _neg(args[3])
                    changed = True
            elif tok in (b"TD", b"Td") and in_flip and len(args) == 2:
                out[operands[1]] = _neg(args[1])
                changed = True
            elif tok == b"Tf" and args:
                foreign = args[0][1:] not in flipped_names
            elif in_flip and (tok in (b"TL", b"T*") or (foreign and tok in _SHOW)):
                return None  # state we don't handle: leave the file alone
            elif tok in (b"BT", b"ET"):
                in_flip = False
            operands = []
            out.append(tok)
        out.append(seg[pos:])
    return b"".join(out) if changed else None


def fix_flipped_type3(path):
    """Rewrite the PDF at `path` in place if needed. Returns the number of fonts fixed."""
    doc = fitz.open(path)
    flipped = {}
    for x in range(1, doc.xref_length()):
        if doc.xref_get_key(x, "Subtype")[1] != "/Type3":
            continue
        t, fm = doc.xref_get_key(x, "FontMatrix")
        if t != "array":
            continue
        a, b, c, d, e, f = map(float, fm.strip("[]").split())
        if d < 0 and b == 0 and c == 0:
            flipped[x] = (a, d, e, f)
    if not flipped:
        doc.close()
        return 0

    updates = []
    for page in doc:
        names = {f[4].encode() for f in page.get_fonts() if f[0] in flipped}
        if not names:
            continue
        if len(page.get_contents()) != 1:
            page.clean_contents()
        xref = page.get_contents()[0]
        new = _rewrite(doc.xref_stream(xref), names)
        if new is None:  # fonts are shared across pages: all or nothing
            doc.close()
            return 0
        updates.append((xref, new))

    for xref, new in updates:
        doc.update_stream(xref, new)
    for x, (a, d, e, f) in flipped.items():
        doc.xref_set_key(x, "FontMatrix", f"[{a:g} 0 0 {-d:g} {e:g} {-f:g}]")

    tmp = path + ".type3fix.tmp"
    doc.save(tmp, garbage=1, deflate=True)
    doc.close()
    os.replace(tmp, path)
    return len(flipped)


if __name__ == "__main__":
    import sys
    print("fixed fonts:", fix_flipped_type3(sys.argv[1]))
