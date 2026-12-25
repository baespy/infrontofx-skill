"""Build finger_prior.json from your own extracts of the game's ped clips (nothing derived from game files is shipped).

    python -I make_finger_prior.py --skel mp_m_freemode_01.yft.xml <clip.ycd.xml | folder> ... [--out finger_prior.json]

Use a few hundred dance, celebration and gesture dictionaries (GtaAssets.exe extract). Per hand it stores, as rotation
vectors (rad) from each bone's rest, 15 finger bones x 3 = 45 numbers: the mean, the main shapes of the hand (PCA basis,
at most 30) with their spread (sd), a relaxed hand (median key) and a fist (median of the 50 most curled keys).
"""
import argparse
import glob
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animkit as k  # noqa: E402


def files_of(paths):
    out = []
    for p in paths:
        out += sorted(glob.glob(os.path.join(p, '**', '*.ycd.xml'), recursive=True)) if os.path.isdir(p) else [p]
    return out


def keys_of(bones, files):
    """{side: (K, 45)} rotation vectors of the finger bones for every key that animates all of them."""
    by = {b['name']: b for b in bones}
    out = {'L': [], 'R': []}
    for f in files:
        for anim in k.read_ycd_xml(f)['anims'].values():
            for side in 'LR':
                fingers = [by['SKEL_%s_Finger%d%d' % (side, i, j)] for i in range(5) for j in range(3)]
                if not all((b['tag'], 1) in anim['tracks'] for b in fingers):
                    continue
                rv = []
                for b in fingers:
                    rest = np.asarray(b['r'], float) / np.linalg.norm(b['r'])
                    q = np.asarray(anim['tracks'][(b['tag'], 1)], float).reshape(-1, 4)
                    q = q / np.linalg.norm(q, axis=1, keepdims=True)
                    rv.append(np.array([k._rotvec(k.qmul(k._qconj(rest), x)) for x in q]))
                n = max(len(v) for v in rv)                       # a static track has one key
                out[side].append(np.concatenate([np.broadcast_to(v, (n, 3)) for v in rv], 1))
    return {s: np.concatenate(v) if v else np.zeros((0, 45)) for s, v in out.items()}


def prior_of(X, n_basis=30):
    mean = X.mean(0)
    _, S, Vt = np.linalg.svd(X - mean, full_matrices=False)
    n = int(min(n_basis, max(1, (S > 1e-6 * max(S[0], 1e-9)).sum())))
    curl = np.linalg.norm(X.reshape(len(X), 15, 3)[:, 1::3], axis=2).sum(1)     # the middle joint of every finger
    return {'mean': mean, 'basis': Vt[:n], 'sd': S[:n] / math.sqrt(max(1, len(X) - 1)),
            'relaxed': np.median(X, 0), 'fist': np.median(X[np.argsort(curl)[-50:]], 0)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('clips', nargs='+')
    ap.add_argument('--skel', required=True)
    ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'finger_prior.json'))
    a = ap.parse_args()
    keys = keys_of(k.read_skeleton_xml(a.skel), files_of(a.clips))
    for s, X in keys.items():
        if len(X) < 100:
            raise SystemExit('only %d keys animate every %s finger: give more clips' % (len(X), s))
    out = {s: {n: np.round(v, 4).tolist() for n, v in prior_of(X).items()} for s, X in keys.items()}
    json.dump(out, open(a.out, 'w'))
    print('PRIOR %s: L %d keys %d shapes, R %d keys %d shapes' % (a.out, len(keys['L']), len(out['L']['sd']), len(keys['R']), len(out['R']['sd'])))


if __name__ == '__main__':
    main()
