"""Entities of a .ymap read from the raw file (no CodeWalker): every entry of CMapData.entities must point at its own CEntityDef / CMloInstanceDef inside a block of that type.
A split file (another block between the entity blocks; 0 of 603 base-game files are) is complete on disk, but CodeWalker's reader, and so MapKit dump and every gate on it, stops at the split.
fix(src, dst) puts the entities with extensions last, which makes the blocks one run; only for ymaps whose entities have no children (their order has no meaning).
python -I ymap_entities.py <file.ymap ...>   -> declared entries, entries that resolve, distinct targets, entities stored in the file"""
import struct, sys, zlib
MAP, DEF, MLO = 3545841574, 3461354627, 164374718      # CMapData, CEntityDef, CMloInstanceDef (joaat)


def read(path):
    b = open(path, 'rb').read(); magic, ver, sysf, gfx = struct.unpack_from('<4I', b, 0); assert magic == 0x37435352, 'not an RSC7 file'
    d = zlib.decompress(b[16:], -15); at = lambda p: p & 0x0fffffff; u = struct.unpack_from
    structs, enums, blocks = u('<Q', d, 0x20)[0], u('<Q', d, 0x28)[0], u('<Q', d, 0x30)[0]; root = u('<i', d, 0x1c)[0]
    n = u('<h', d, 0x4c)[0]; B = []
    for i in range(n): name, ln, ptr = u('<IIQ', d, at(blocks) + 16 * i); B.append((name, ln, at(ptr)))
    return d, B, root


def entities(path):
    d, B, root = read(path); name, ln, o = B[root - 1]; assert name == MAP, 'root block is not CMapData'
    ptr, cnt = struct.unpack_from('<QH', d, o + 96); good, seen = 0, set(); bi, off = (ptr & 0xfff) - 1, ptr >> 12 & 0xfffff
    for i in range(cnt):
        q = struct.unpack_from('<Q', d, B[bi][2] + off + 8 * i)[0]; b, f = (q & 0xfff) - 1, q >> 12 & 0xfffff
        if 0 <= b < len(B) and B[b][0] in (DEF, MLO) and f + (128 if B[b][0] == DEF else 160) <= B[b][1] and f % 16 == 0: good += 1; seen.add((b, f))
    ix = [i for i, q in enumerate([q for q in B if q[1]]) if q[0] in (DEF, MLO)]
    return {'split': bool(ix) and ix != list(range(ix[0], ix[-1] + 1)), 'declared': cnt, 'resolved': good, 'distinct': len(seen), 'stored': sum(l // (128 if t == DEF else 160) for t, l, _ in B if t in (DEF, MLO)), 'blocks': [(('DEF' if t == DEF else 'MLO' if t == MLO else 'ptr' if t == 7 else '%08X' % t), l) for t, l, _ in B]}


def fault(r): return not r['declared'] == r['resolved'] == r['distinct'] == r['stored'] or r['split']


def fix(src, dst, work):
    import os, mapkit as K, xml.etree.ElementTree as ET
    x = work + '/' + os.path.basename(src) + '.xml'; K.bin2xml(src, x); t = ET.parse(x); E = t.getroot().find('entities'); L = list(E)
    assert all(int(e.find('numChildren').get('value')) == 0 for e in L), 'entities with children: the order matters, not fixed'
    for e in [e for e in L if len(e.find('extensions'))]: E.remove(e); E.append(e)
    t.write(x, encoding='utf-8', xml_declaration=True); K.xml2bin(x, dst); K.bin2xml(dst, x + '.back')
    whole = lambda f: (lambda r: (sorted(ET.canonicalize(ET.tostring(e), strip_text=True) for e in r.find('entities')), [ET.canonicalize(ET.tostring(c), strip_text=True) for c in r if c.tag != 'entities']))(ET.parse(f).getroot())
    K.bin2xml(src, x); assert whole(x) == whole(x + '.back'), 'content changed'; assert not fault(entities(dst)), 'still split'; return entities(dst)


if __name__ == '__main__':
    bad = 0
    for f in sys.argv[1:]: r = entities(f); ok = not fault(r); bad += not ok; print('OK ' if ok else 'BAD', f.replace('\\', '/').split('/')[-1], {k: v for k, v in r.items() if k != 'blocks'})
    sys.exit(bool(bad))
