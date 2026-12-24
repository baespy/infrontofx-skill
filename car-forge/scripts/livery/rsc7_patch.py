# replace one exact byte pattern inside an RSC7 resource (.yft/.ydr) without rebuilding it.
# CodeWalker Save() re-orders the collision bounds; this keeps every other byte of the decompressed data identical.
#   python rsc7_patch.py <in> <out> <old floats csv> <new floats csv>   (little-endian float32, pattern must occur once)
import struct, sys, zlib

src, dst, old, new = sys.argv[1:5]
raw = open(src, "rb").read()
assert raw[:4] == b"RSC7", "not an RSC7 resource"
head, body = raw[:16], zlib.decompress(raw[16:], -15)
a = struct.pack(f"<{len(old.split(','))}f", *map(float, old.split(",")))
b = struct.pack(f"<{len(new.split(','))}f", *map(float, new.split(",")))
assert len(a) == len(b), "old and new need the same number of floats"
n = body.count(a)
assert n == 1, f"pattern found {n} times, need exactly 1"
out = body.replace(a, b)
c = zlib.compressobj(9, zlib.DEFLATED, -15)
data = head + c.compress(out) + c.flush()
assert zlib.decompress(data[16:], -15) == out  # self-check: round trip gives the patched body
open(dst, "wb").write(data)
print("patched 1 at", body.find(a), "size", len(raw), "->", len(data))
