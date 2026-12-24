"""4x super-resolution for concept art before it becomes a texture (ref round 3: jagged, unsharp texture).

Concept turnarounds from Gemini/ChatGPT are ~390 px wide per view, so a 2 m prop got about 400 px/m and soft,
stair-stepped light strips once magnified. Real-ESRGAN x4plus_anime_6B (BSD-3, xinntao) restores clean edges on
illustration-style art; plain bicubic only makes the blur bigger.

    python -I upscale.py <in.png> <out.png> [--model PATH] [--tile 256]

Library use: `upscale4(bgr_uint8) -> bgr_uint8` (alpha is not handled; pass RGB). CPU torch, ~10-40 s per view.
Model weights: <WORK_DIR>/_models/RealESRGAN_x4plus_anime_6B.pth (sha256 f872d837...99da,
github.com/xinntao/Real-ESRGAN/releases v0.2.2.4) or env PROPKIT_ESRGAN.
"""
import argparse
import os

import numpy as np

MODEL = os.environ.get('PROPKIT_ESRGAN', os.path.expanduser('~/map-kit-data/models/RealESRGAN_x4plus_anime_6B.pth'))
_net = None


def _build():
    import torch
    from torch import nn
    import torch.nn.functional as F

    class RDB(nn.Module):
        def __init__(s, nf=64, gc=32):
            super().__init__()
            s.conv1 = nn.Conv2d(nf, gc, 3, 1, 1)
            s.conv2 = nn.Conv2d(nf + gc, gc, 3, 1, 1)
            s.conv3 = nn.Conv2d(nf + 2 * gc, gc, 3, 1, 1)
            s.conv4 = nn.Conv2d(nf + 3 * gc, gc, 3, 1, 1)
            s.conv5 = nn.Conv2d(nf + 4 * gc, nf, 3, 1, 1)
            s.lrelu = nn.LeakyReLU(0.2, inplace=True)

        def forward(s, x):
            x1 = s.lrelu(s.conv1(x))
            x2 = s.lrelu(s.conv2(torch.cat((x, x1), 1)))
            x3 = s.lrelu(s.conv3(torch.cat((x, x1, x2), 1)))
            x4 = s.lrelu(s.conv4(torch.cat((x, x1, x2, x3), 1)))
            return s.conv5(torch.cat((x, x1, x2, x3, x4), 1)) * 0.2 + x

    class RRDB(nn.Module):
        def __init__(s, nf=64, gc=32):
            super().__init__()
            s.rdb1, s.rdb2, s.rdb3 = RDB(nf, gc), RDB(nf, gc), RDB(nf, gc)

        def forward(s, x):
            return s.rdb3(s.rdb2(s.rdb1(x))) * 0.2 + x

    class RRDBNet(nn.Module):
        def __init__(s, nb=6, nf=64, gc=32):
            super().__init__()
            s.conv_first = nn.Conv2d(3, nf, 3, 1, 1)
            s.body = nn.Sequential(*[RRDB(nf, gc) for _ in range(nb)])
            s.conv_body = nn.Conv2d(nf, nf, 3, 1, 1)
            s.conv_up1 = nn.Conv2d(nf, nf, 3, 1, 1)
            s.conv_up2 = nn.Conv2d(nf, nf, 3, 1, 1)
            s.conv_hr = nn.Conv2d(nf, nf, 3, 1, 1)
            s.conv_last = nn.Conv2d(nf, 3, 3, 1, 1)
            s.lrelu = nn.LeakyReLU(0.2, inplace=True)

        def forward(s, x):
            feat = s.conv_first(x)
            feat = feat + s.conv_body(s.body(feat))
            feat = s.lrelu(s.conv_up1(F.interpolate(feat, scale_factor=2, mode='nearest')))
            feat = s.lrelu(s.conv_up2(F.interpolate(feat, scale_factor=2, mode='nearest')))
            return s.conv_last(s.lrelu(s.conv_hr(feat)))

    net = RRDBNet()
    sd = torch.load(MODEL, map_location='cpu', weights_only=True)
    net.load_state_dict(sd.get('params_ema', sd.get('params', sd)), strict=True)
    net.eval()
    return net


def available():
    return os.path.exists(MODEL)


def upscale4(bgr, tile=256, pad=12):
    """BGR uint8 HxWx3 -> BGR uint8 4Hx4Wx3, tiled so RAM stays small."""
    global _net
    import torch
    if _net is None:
        _net = _build()
    img = bgr[..., ::-1].astype(np.float32) / 255.0
    h, w = img.shape[:2]
    out = np.zeros((h * 4, w * 4, 3), np.float32)
    with torch.no_grad():
        for y in range(0, h, tile):
            for x in range(0, w, tile):
                y0, x0 = max(0, y - pad), max(0, x - pad)
                y1, x1 = min(h, y + tile + pad), min(w, x + tile + pad)
                t = torch.from_numpy(np.ascontiguousarray(img[y0:y1, x0:x1].transpose(2, 0, 1)))[None]
                o = _net(t)[0].clamp(0, 1).numpy().transpose(1, 2, 0)
                ty, tx = (y - y0) * 4, (x - x0) * 4
                th, tw = (min(h, y + tile) - y) * 4, (min(w, x + tile) - x) * 4
                out[y * 4:y * 4 + th, x * 4:x * 4 + tw] = o[ty:ty + th, tx:tx + tw]
    return (out[..., ::-1] * 255.0 + 0.5).astype(np.uint8)


def main():
    import cv2
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('dst')
    ap.add_argument('--tile', type=int, default=256)
    a = ap.parse_args()
    img = cv2.imread(a.src, cv2.IMREAD_COLOR)
    assert img is not None, a.src
    out = upscale4(img, a.tile)
    cv2.imwrite(a.dst, out)
    print('UPSCALE', img.shape[1], 'x', img.shape[0], '->', out.shape[1], 'x', out.shape[0])


if __name__ == '__main__':
    main()
