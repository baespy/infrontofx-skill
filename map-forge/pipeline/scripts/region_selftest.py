"""ref: World._in_region keeps exactly the triangles the plain per-box loop keeps (NaN rows included).
    python -I region_selftest.py"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapkit  # noqa: E402


def plain(boxes, t):
    lo, hi = t.min(1), t.max(1)
    keep = np.zeros(len(t), bool)
    for x0, y0, x1, y1 in boxes:
        keep |= (hi[:, 0] >= x0) & (lo[:, 0] <= x1) & (hi[:, 1] >= y0) & (lo[:, 1] <= y1)
    return keep


w = mapkit.World.__new__(mapkit.World)
w.boxes = np.array([[0, 0, 10, 10], [100, 100, 110, 110]], float)
good = [[1, 1, 0], [2, 1, 0], [1, 2, 0]]
far = [[500, 500, 0], [501, 500, 0], [500, 501, 0]]
nan = [[np.nan, 0, 0], [0, 0, 1], [1, 0, 0]]
cases = {'good+far': [good, far], 'far only': [far], 'good+nan': [good, nan], 'nan only': [nan], 'second box': [[[105, 105, 0], [106, 105, 0], [105, 106, 0]], far]}
bad = []
for name, tris in cases.items():
    t = np.array(tris, float)
    got, want = w._in_region(t), plain(w.boxes, t)
    if not np.array_equal(got, want):
        bad.append('%s: got %s want %s' % (name, got.tolist(), want.tolist()))
print('\n'.join(bad) or 'region_selftest ok (%d cases)' % len(cases))
sys.exit(1 if bad else 0)
