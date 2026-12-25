"""fingers of a video clip, fitted inside the finger poses the game's own dance clips use.

Measuring every joint's bend by itself from the hand model's 3D points and turning each bone about guessed axes made
open hands come out as claws. The game's clips bend
the middle and end joints about the bone's local Z only, and a whole hand is a mix of a few shapes (6 = 92% of the
variance over 244 dance/celebration files). So: one hand pose = mean + basis * c, and c is the most likely one given
the measured directions of the 15 finger segments (Gauss-Newton on all frames at once, prior from the game's spread).
finger_prior.json (make_finger_prior.py): per side mean (45), basis (n, 45), sd (n), relaxed (45), fist (45) = rotation
vectors (rad) from each bone's rest.
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PRIOR = os.environ.get('FINGER_PRIOR') or os.path.join(HERE, 'finger_prior.json')
FINGERS = {0: (1, 2, 3, 4), 1: (5, 6, 7, 8), 2: (9, 10, 11, 12), 3: (13, 14, 15, 16), 4: (17, 18, 19, 20)}
_P = None


def prior():
    global _P
    if _P is None:
        if not os.path.isfile(PRIOR):
            raise SystemExit('no finger_prior.json: build it from your own game clips with make_finger_prior.py (or set FINGER_PRIOR)')
        d = json.load(open(PRIOR))
        _P = {s: {a: np.array(v) for a, v in d[s].items()} for s in 'LR'}
    return _P


def exp(v):
    """Rotation vectors (..., 3) -> matrices."""
    th = np.linalg.norm(v, axis=-1)[..., None, None]
    x, y, z = v[..., 0], v[..., 1], v[..., 2]
    o = np.zeros_like(x)
    K = np.stack([np.stack([o, -z, y], -1), np.stack([z, o, -x], -1), np.stack([-y, x, o], -1)], -2)
    a = np.where(th < 1e-6, 1.0, np.sin(th) / np.maximum(th, 1e-9))
    b = np.where(th < 1e-6, 0.5, (1 - np.cos(th)) / np.maximum(th, 1e-9) ** 2)
    return np.eye(3) + a * K + b * (K @ K)


class Hand:
    def __init__(self, rig, side):
        self.side, self.pr = side, prior()[side]
        self.names = ['SKEL_%s_Finger%d%d' % (side, i, j) for i in range(5) for j in range(3)]
        self.idx = [rig.i(n) for n in self.names]
        nh = rig.i('SKEL_%s_Hand' % side)
        self.Rh0 = rig.R0[nh]
        self.Rl = np.array([rig.Rl[i] for i in self.idx])
        self.t = []                                          # direction of each segment in its own bone's frame
        for i in range(5):
            for j in range(3):
                if j < 2:
                    v = rig.t[rig.i('SKEL_%s_Finger%d%d' % (side, i, j + 1))]
                else:
                    v = np.array([1.0, 0, 0])                # no bone after the last joint: along the bone
                self.t.append(v / np.linalg.norm(v))
        P0 = rig.P0
        self.B0 = palm(P0[rig.i('SKEL_%s_Finger20' % side)] - P0[nh],
                       P0[rig.i('SKEL_%s_Finger10' % side)] - P0[rig.i('SKEL_%s_Finger40' % side)])

    def dirs(self, c):
        """c (F, n) -> segment directions (F, 15, 3) in the rest palm frame (ped axes of the bind pose)."""
        V = (self.pr['mean'] + c @ self.pr['basis']).reshape(len(c), 15, 3)
        L = self.Rl @ exp(V)
        out = np.zeros((len(c), 15, 3))
        for i in range(5):
            R = np.broadcast_to(self.Rh0, (len(c), 3, 3))
            for j in range(3):
                n = i * 3 + j
                R = R @ L[:, n]
                out[:, n] = R @ self.t[n]
        return out

    def measured(self, w):
        """Hand model world points (F, 21, 3) -> segment directions (F, 15, 3) in the rest palm frame."""
        out = np.zeros((len(w), 15, 3))
        for f in range(len(w)):
            D = palm(w[f, 9] - w[f, 0], w[f, 5] - w[f, 17]) @ self.B0.T
            for i, ch in FINGERS.items():
                for j in range(3):
                    v = w[f, ch[j + 1]] - w[f, ch[j]]
                    out[f, i * 3 + j] = D.T @ (v / max(np.linalg.norm(v), 1e-9))
        return out

    def solve(self, M, sigma_deg=8.0, iters=8, wt=None):
        """Most likely c (F, n) for measured directions M (F, 15, 3)."""
        F, n = len(M), len(self.pr['sd'])
        c = np.zeros((F, n))
        s = np.radians(sigma_deg)
        wt = np.ones(15) if wt is None else wt
        W = np.repeat(np.sqrt(wt), 3) / s
        ip = 1.0 / self.pr['sd'] ** 2
        for _ in range(iters):
            d0 = self.dirs(c)
            r = (d0 - M).reshape(F, 45) * W
            J = np.zeros((F, 45, n))
            for a in range(n):
                e = np.zeros(n)
                e[a] = 1e-4
                J[:, :, a] = (self.dirs(c + e) - d0).reshape(F, 45) * W / 1e-4
            A = np.einsum('fka,fkb->fab', J, J) + np.diag(ip) + 1e-9 * np.eye(n)
            g = np.einsum('fka,fk->fa', J, r) + ip * c
            c = c - np.linalg.solve(A, g[..., None])[..., 0]
            c = np.clip(c, -4 * self.pr['sd'], 4 * self.pr['sd'])
        return c

    def relaxed(self):
        return (self.pr['relaxed'] - self.pr['mean']) @ self.pr['basis'].T

    def err(self, c, M):
        """Mean angle (deg) between the ped's finger segments and the measured ones, per frame and segment (F, 15)."""
        return np.degrees(np.arccos(np.clip((self.dirs(c) * M).sum(-1), -1, 1)))

    def quats(self, c):
        """{bone name: (F, 4) local quaternions}."""
        import animkit as k
        L = self.Rl @ exp((self.pr['mean'] + c @ self.pr['basis']).reshape(len(c), 15, 3))
        return {nm: k.continuous_quats(np.array([k._mat_to_quat(m) for m in L[:, j]])) for j, nm in enumerate(self.names)}


def palm(a, l):
    """Orthonormal palm frame (columns) from forward (wrist -> middle knuckle) and lateral (index - pinky knuckle)."""
    x = a / np.linalg.norm(a)
    z = np.cross(x, l)
    z = z / np.linalg.norm(z)
    return np.stack([x, np.cross(z, x), z], 1)
