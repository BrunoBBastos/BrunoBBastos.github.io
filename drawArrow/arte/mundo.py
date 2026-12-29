"""Cenário com altura: ruínas, cercas vivas, árvores, colunas, fonte, altar e o chão das duas áreas.
Aqui o chão não é achatado (1 px do mapa = 1 px na tela) e a altura sobe na vertical."""
import math, sys
from multiprocessing import Pool
import numpy as np
from scipy import ndimage as ndi
from PIL import Image
from r3d import *
from elenco import save, CYAN, WOOD, GOLD, OUT

T = 20
LIFT = .72
STONE = ramp('20263a', '39435a', '58677a', '848f92', 'b3b7aa', 'dfddc6')
MARBLE = ramp('282c44', '4a5470', '75829a', 'a5afb4', 'd3d5c8', 'f8f3dc')
MOSS = ramp('12303a', '1f5148', '35774a', '5f9f4b', '9cc45a', 'd2e27e')
HEDGE = ramp('0d2436', '143f47', '1f624d', '378a4d', '6bb255', 'b5d86c')
LEAF = [ramp('0f2a3a', '17494c', '276d4c', '4a954b', '86bd55', 'cfe37a'),
        ramp('0d2539', '10444f', '1a6757', '2f8f61', '66b872', 'b4de93'),
        ramp('1b2a38', '35503f', '5d7a3f', '8fa445', 'c6cc5c', 'f0ea8f'),
        ramp('33204a', '6b3264', 'a94c7c', 'dc7a98', 'f6acb8', 'ffe0da')]
BARK = ramp('1a1428', '33232f', '553a37', '7d5743', 'a67b56', 'cda677')
WATER = ramp('0f3d5e', '17607e', '238ba0', '46b5bb', '8bdcd2', 'e6fff6')
PETAL = {'w': ramp('b9c3d6', 'f3f1ff', 'ffffff'), 'p': ramp('b5487e', 'ee86aa', 'ffc4d2'), 'y': ramp('c98a24', 'ffd24d', 'fff2a8')}


def h3(a, b, c, k=0):
    """Número de 0 a 1 sorteado por coordenadas inteiras."""
    n = (a.astype(np.int64) * 73856093) ^ (b.astype(np.int64) * 19349663) ^ (c.astype(np.int64) * 83492791) ^ (k * 2654435761)
    n = (n ^ (n >> 13)) * 1274126177 & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65535


def leaves(P, size, period=None, seed=0):
    """Tufos de folha: distância e sorteio do centro mais próximo numa grade embaralhada."""
    q = P / size
    base = np.floor(q)
    best, val = np.full(len(P), 9.), np.zeros(len(P))
    per = None if period is None else int(round(period / size))
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for k in (-1, 0, 1):
                c = base + (i, j, k)
                a, b = (c[:, 0], c[:, 1]) if per is None else (np.mod(c[:, 0], per), np.mod(c[:, 1], per))
                o = np.stack([h3(a, b, c[:, 2], seed + s) for s in (1, 2, 3)], 1)
                d = np.linalg.norm(q - c - .15 - .7 * o, axis=1)
                m = d < best
                best = np.where(m, d, best)
                val = np.where(m, h3(a, b, c[:, 2], seed + 7), val)
    return best, val


def leafy(d, size, depth, mat, period=None, seed=0, shift=(0, 0, 0)):
    s = V(*shift)

    def dist(P):
        r = d(P)
        near = r < depth * 2.5
        if near.any():
            r = r.copy()
            r[near] = (r[near] + depth * (leaves(P[near] + s, size, period, seed)[0] - .55)) * .72
        return r
    return Part(dist, mat, tint=lambda P: (leaves(P + s, size, period, seed)[1] - .5) * .20, line=False)


def tuft(x, y, rng, n=4, h=7, mat=MOSS):
    ds = []
    for _ in range(n):
        a, l = rng.uniform(-1, 1), h * rng.uniform(.6, 1.1)
        ds.append(cap((x + rng.uniform(-2, 2), y + rng.uniform(-.8, .8), 0), (x + a * 4, y + rng.uniform(0, 1), l), .8, .25))
    return Part(lambda P: np.min([d(P) for d in ds], 0), mat, line=False)


def shot(parts, w, h, ox, oy, **k):
    return render(parts, w, h, ox, oy, 0, ground=1., lift=LIFT, far=k.pop('far', 220), steps=k.pop('steps', 60), **k)


# ---------------------------------------------------------------- paredes
WALL_H, UP = 30, 30      # altura no modelo; quanto o desenho sobe acima do bloco


def brick(P, seed, warp=0):
    """Fiadas de pedra na face e lajotas no topo."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    row = np.floor(z / 7.5)
    top = z > WALL_H - 1.2
    # face: junta deitada e junta em pé, deslocada a cada fiada
    u = np.where(np.abs(y) > 8.4, x, y) + (row % 2) * 5
    col = np.floor(u / 10)
    joint = (np.abs(z / 7.5 - np.round(z / 7.5)) * 7.5 < .75) | (np.abs(u / 10 - np.round(u / 10)) * 10 < .7)
    v = -.26 * joint + .20 * (h3(col, row, row * 0, seed) - .5)
    tx, ty = np.floor((x + 10) / 10), np.floor((y + 10 + (tx_ := np.floor((x + 10) / 10)) % 2 * 5) / 10)
    jt = (np.abs(x / 10 - np.round(x / 10)) * 10 < .6) | (np.abs((y + tx_ % 2 * 5) / 10 - np.round((y + tx_ % 2 * 5) / 10)) * 10 < .6)
    vt = -.20 * jt + .14 * (h3(tx, ty, tx * 0, seed + 5) - .5) - .02
    grain = (h3(np.floor(x), np.floor(y), np.floor(z), seed + 9) > .93) * -.1
    return np.where(top, vt, v) + grain


def wall(mask, v):
    n, e, s, w = mask & 1, mask & 2, mask & 4, mask & 8
    rng = np.random.default_rng(mask * 10 + v)
    x0, x1 = -34 if w else -9.6, 34 if e else 9.6
    y0, y1 = -34 if n else -9.6, 34 if s else 9.6
    # O miolo do bloco sempre cheio; cada vizinho puxa um braço da mesma largura
    shape = [box(((x0 + x1) / 2, 0, WALL_H / 2 - 4), ((x1 - x0) / 2, 9.6, WALL_H / 2 + 4), rnd=1), box((0, (y0 + y1) / 2, WALL_H / 2 - 4), (9.6, (y1 - y0) / 2, WALL_H / 2 + 4), rnd=1)]
    body = lambda P: np.minimum(shape[0](P), shape[1](P))
    cuts, extra = [], []
    alone = bool(n) + bool(e) + bool(s) + bool(w)
    if alone <= 1:      # ponta de parede: desmorona em degraus
        dx, dy = (1 if w else -1 if e else 0), (1 if n else -1 if s else 0)
        if alone == 0:
            dx = 1
        for at, top in ((-1.2, 22.5), (4.6, 15)):
            c = (dx * (at + 20), dy * (at + 20), top + 20)
            cuts.append(box(c, (20 if dx else 14, 20 if dy else 14, 20), rnd=.8))
        for _ in range(3):
            a = rng.uniform(-7, 7)
            extra.append(box(((dx * 9.5 or a) + rng.uniform(-1, 1), (dy * 8 or a), 1.6), (rng.uniform(1.8, 3), rng.uniform(1.8, 2.8), 2), (1, rng.uniform(-1, 1), 0), rnd=.8))
    elif v == 1:
        extra.append(box((-4.4, 1 if not s else 0, WALL_H + 2.4), (4.6, 5, 3), (1, .06, 0), rnd=.9))
    elif v == 2:
        cuts.append(box((4, 8 if not s else -4, WALL_H + .5), (5, 6, 4.6), (1, .1, 0), rnd=.8))
    elif v == 3:
        extra.append(box((5, -3, WALL_H + 1.4), (3.4, 3, 2), (1, .5, 0), rnd=.8))
    d = body
    for c in cuts:
        d = cut(d, c)
    p = [Part(d, STONE, tint=lambda P: brick(P, v), line=False)]
    if extra:
        p.append(Part(lambda P: np.min([f(P) for f in extra], 0), STONE, tint=lambda P: .05 + (h3(np.floor(P[:, 0]), np.floor(P[:, 1]), np.floor(P[:, 2]), 3) > .9) * -.12))
    # musgo escorrendo do topo e capim no pé
    if v in (0, 2):
        spots = [ell((rng.uniform(-6, 6), rng.uniform(4, 9), WALL_H - .4), (rng.uniform(3, 6), rng.uniform(2.4, 5), 1.7)) for _ in range(2)]
        if not s:
            x = rng.uniform(-5, 5)
            spots.append(ell((x, 9.6, WALL_H - 4), (2.6, 1.2, rng.uniform(4, 8))))
        moss = lambda P: np.min([f(P) for f in spots], 0)
        p.append(Part(bump(both(moss, lambda P: d(P) - 1.3), lambda P: .5 * np.sin(P[:, 0] * 2.1) * np.sin(P[:, 1] * 1.7 + P[:, 2]), .8), MOSS, tint=lambda P: -.2 + .1 * np.sin(P[:, 0] * 1.3 + P[:, 1]), line=False))
    if not s:
        for x in rng.uniform(-7, 7, 2):
            p.append(tuft(x, 10.2, rng))
    return tile(p, s)


def hedge(mask, v):
    n, e, s, w = mask & 1, mask & 2, mask & 4, mask & 8
    x0, x1 = -34 if w else -9, 34 if e else 9
    y0, y1 = -34 if n else -9, 34 if s else 9
    H = 27
    a, b = box(((x0 + x1) / 2, 0, H / 2 - 4), ((x1 - x0) / 2, 9.2, H / 2 + 4), rnd=4), box((0, (y0 + y1) / 2, H / 2 - 4), (9.2, (y1 - y0) / 2, H / 2 + 4), rnd=4)
    d = blend(2.5, a, b)
    sh = (v % 4 * T, v // 4 * T, 0)
    p = [leafy(d, 5, 2.6, HEDGE, 80, 3, sh)]
    rng = np.random.default_rng(mask * 40 + v)
    if v % 5 == 1 and not s:
        for _ in range(3):
            x, z = rng.uniform(-7, 7), rng.uniform(8, 22)
            p.append(Part(ell((x, 9.6, z), (1.2, 1.2, 1.2)), PETAL['w'], glow=True, line=False))
    if not s:
        p.append(tuft(rng.uniform(-6, 6), 9.6, rng, 3, 5))
    return tile(p, s)


def tile(p, south):
    im = shot(p, 44, UP + T + 6, 22, UP + 10, keep=(-10, 10, -10, 10 if south else 12))
    return im[:UP + T, 12:32]


# ---------------------------------------------------------------- peças soltas: (largura, altura, x e y do centro do bloco)
def tree(v):
    rng = np.random.default_rng(20 + v)
    p = []
    trunk = [cap((0, 0, 0), (1.5 * (-1) ** v, 0, 40), 4.6, 3), cap((0, 0, 20), (9, 2, 38), 2.4, 1.6), cap((0, 0, 24), (-9, 1, 40), 2.2, 1.4)]
    for a in (.3, 2.1, 3.6, 5.2):
        trunk.append(cap((0, 0, 3), (math.cos(a) * 8, math.sin(a) * 6, -1), 3, 1.4))
    p.append(Part(blend(2.4, *trunk), BARK, tint=lambda P: .1 * np.sin(np.arctan2(P[:, 1], P[:, 0]) * 6 + P[:, 2] * .2)))
    blobs = [ell((0, 0, 58), (19, 17, 15))]
    for i in range(6):
        a = i / 6 * 2 * math.pi + rng.uniform(-.3, .3)
        r = rng.uniform(11, 15)
        blobs.append(ell((math.cos(a) * r, math.sin(a) * r * .8, rng.uniform(44, 52)), (rng.uniform(11, 14), rng.uniform(10, 13), rng.uniform(9, 11.5))))
    blobs.append(ell((rng.uniform(-5, 5), 2, 69), (11, 10, 9)))
    p.append(leafy(blend(2.2, *blobs), 6.5, 4.2, LEAF[v], seed=30 + v))
    if v == 3:   # pétalas caídas
        for _ in range(16):
            a, r = rng.uniform(0, 6.28), rng.uniform(9, 30)
            p.append(Part(ell((math.cos(a) * r, math.sin(a) * r * .8 + 6, .2), (1, .9, .5)), PETAL['p'], glow=True, line=False))
    for x in (-8, 7):
        p.append(tuft(x, 5, rng))
    im = shot(p, 84, 112, 42, 82, far=300, steps=80)
    return im


def pillar(v):
    rng = np.random.default_rng(60 + v)
    H = (50, 34, 50, 26)[v]
    flute = lambda P: .5 * np.cos(np.arctan2(P[:, 1], P[:, 0]) * 10)
    p = [Part(box((0, 0, 1.6), (10, 10, 2.4), rnd=.8), MARBLE), Part(cyl((0, 0, 5), 9, 1.8, rnd=1), MARBLE)]
    shaft = bump(cyl((0, 0, H / 2 + 4), 7.4, H / 2 - 2, r2=6.6), flute, .8)
    joints = lambda P: -.2 * (np.abs(P[:, 2] / 13 - np.round(P[:, 2] / 13)) * 13 < .6)
    if v in (1, 3):
        shaft = cut(cut(shaft, box((5, 1, H + 6), (9, 14, 7), (1, .2, .55), rnd=.5)), box((-6, 0, H + 7), (7, 14, 7), (1, -.2, -.35), rnd=.5))
        for _ in range(3):
            a = rng.uniform(.2, 2.9)
            p.append(Part(box((math.cos(a) * 12.5, math.sin(a) * 8 + 2, 1.6), (2.6, 2.1, 2), (1, rng.uniform(-1, 1), 0), rnd=.8), MARBLE))
    else:
        p.append(Part(cyl((0, 0, H + 2.6), 7, 1.8, rnd=.8, r2=9.4), MARBLE))
        p.append(Part(box((0, 0, H + 6), (10.4, 10.4, 2.2), rnd=.9), MARBLE, tint=lambda P: np.where(P[:, 2] > H + 7.6, -.12 - .14 * (np.maximum(np.abs(P[:, 0]), np.abs(P[:, 1])) > 7) * (np.maximum(np.abs(P[:, 0]), np.abs(P[:, 1])) < 8) - .1 * (h3(np.floor(P[:, 0]), np.floor(P[:, 1]), P[:, 0] * 0, v) > .85), 0)))
    p.append(Part(shaft, MARBLE, tint=joints))
    # hera subindo
    if v != 1:
        vine = blend(1.4, *[ell((7 * math.sin(t * .23 + v), 7 * abs(math.cos(t * .23 + v)), t), (2.6, 2.2, 2.4)) for t in range(5, int(H * .62), 4)])
        p.append(leafy(vine, 3.5, 1.5, MOSS, seed=9 + v))
    for x in (-9, 8):
        p.append(tuft(x, 9, rng, 3, 6))
    return shot(p, 48, 76, 24, 58, far=260)


def rubble(v):
    rng = np.random.default_rng(80 + v)
    p = []
    for i in range(6):
        a, r = i * 1.05 + rng.uniform(-.3, .3), (0 if i == 0 else rng.uniform(5, 7.5))
        s = 5.4 if i == 0 else rng.uniform(2.4, 4.2)
        p.append(Part(box((math.cos(a) * r, math.sin(a) * r, s * .55), (s, s * .85, s * rng.uniform(.6, .9)), (1, rng.uniform(-1, 1), rng.uniform(-.3, .3)), rnd=1.1), STONE,
                      tint=lambda P: (h3(np.floor(P[:, 0]), np.floor(P[:, 1]), np.floor(P[:, 2]), v) > .9) * -.12))
    p += [tuft(-7, 7, rng, 4, 6), tuft(6, 8, rng, 3, 5)]
    if v % 2 == 0:
        p.append(leafy(ell((1, 1, 6.6), (5, 4, 2)), 3.5, 1.4, MOSS, seed=v))
    return shot(p, 36, 36, 18, 22)


def bush(v):
    rng = np.random.default_rng(100 + v)
    bl = [ell((0, 0, 6), (9, 8, 8.5))] + [ell((rng.uniform(-6, 6), rng.uniform(-4, 5), rng.uniform(4, 6)), (6, 5.6, 6)) for _ in range(4)]
    p = [leafy(blend(2, *bl), 4.6, 2.4, LEAF[(0, 1, 0, 1)[v]], seed=50 + v)]
    if v != 1:
        for _ in range(6):
            a, z = rng.uniform(.3, 2.8), rng.uniform(6, 13)
            r = 8.6 * math.sqrt(max(1 - ((z - 6) / 9) ** 2, .1))
            p.append(Part(ell((math.cos(a) * r, math.sin(a) * r * .9, z), (1.35, 1.35, 1.35)), PETAL['pwy'[v % 3]], glow=True, line=False))
    return shot(p, 40, 40, 20, 26)


def fallen():
    p = []
    rng = np.random.default_rng(3)
    for x0, x1, dy, tz in ((-19, -5, -.5, 0), (-4, 9, .8, 0), (11, 19, -1.5, .12)):
        c = ((x0 + x1) / 2, dy, 6.8)
        ax = (1, tz, 0)
        d = cyl(c, 7, (x1 - x0) / 2, ax, rnd=.7)
        p.append(Part(bump(d, lambda P, dy=dy: .5 * np.cos(np.arctan2(P[:, 1] - dy, P[:, 2] - 6.8) * 10), .8), MARBLE))
    p.append(leafy(ell((-9, 1, 13), (6, 5, 2)), 4, 1.5, MOSS, seed=2))
    for x in (-15, -3, 10, 17):
        p.append(tuft(x, 7.5, rng, 4, 6))
    return shot(p, 56, 40, 28, 24)


def slab(v):
    rng = np.random.default_rng(120 + v)
    p = []
    for _ in range(3 + v % 2):
        p.append(Part(box((rng.uniform(-7, 7), rng.uniform(-6, 6), 0), (rng.uniform(3, 5.5), rng.uniform(2.6, 4.4), 1.1), (1, rng.uniform(-.4, .4), 0), rnd=.8), STONE, tint=lambda P: -.14 + (h3(np.floor(P[:, 0]), np.floor(P[:, 1]), P[:, 0] * 0, v) > .88) * -.1))
    p.append(tuft(rng.uniform(-7, 7), 4, rng, 3, 4))
    im = shot(p, 30, 30, 15, 15, outline=False)
    return im


def flowers(v):
    rng = np.random.default_rng(140 + v)
    p = [tuft(rng.uniform(-6, 6), rng.uniform(-4, 5), rng, 5, 6) for _ in range(3)]
    for _ in range(5):
        x, y, h = rng.uniform(-8, 8), rng.uniform(-5, 6), rng.uniform(4, 8)
        p.append(Part(cap((x, y, 0), (x, y, h), .45), MOSS, line=False))
        p.append(Part(ell((x, y, h + .6), (1.3, 1.2, 1.1)), PETAL['wpyw'[v]], glow=True, line=False))
    return shot(p, 30, 30, 15, 18, outline=False)


def altar():
    R = 150
    def runes(P):
        x, y = P[:, 0], P[:, 1]
        r, a = np.hypot(x, y), np.arctan2(y, x)
        seg = lambda n, r0: np.abs(np.mod(a / (2 * math.pi) * n + .5, 1) - .5) * 2 * math.pi * r / n < .8
        v = 0 * x
        for r0 in (44, 78, 112):
            v -= .24 * (np.abs(r - r0) < .8)
        v -= .2 * (seg(12, 0) & (r > 44) & (r < 78)) + .2 * (seg(20, 0) & (r > 78) & (r < 112)) + .2 * (seg(28, 0) & (r > 112))
        ring, k = np.searchsorted([44, 78, 112], r), np.array([1, 12, 20, 28])
        v += .08 * (h3(ring, np.floor(np.mod(a / (2 * math.pi) * k[ring] + .5, k[ring])), ring * 0, 5) - .5)
        v -= .12 * (h3(np.floor(x), np.floor(y), x * 0, 8) > .955)
        n = ndi_noise(x, y)
        return v - .13 - .12 * (n > .62)
    d = cyl((0, 0, 0), R, 4, rnd=1.2)
    low = cyl((0, 0, -2), R + 9, 3.6, rnd=1.2)
    p = [Part(low, STONE, tint=lambda P: runes(P) - .06), Part(d, STONE, tint=runes)]
    # símbolo aceso no centro
    def sign(P):
        x, y = P[:, 0], P[:, 1]
        r, a = np.hypot(x, y), np.arctan2(y, x)
        star = np.abs(np.cos(a * 2)) ** .5
        s = np.minimum.reduce([np.abs(r - 34) - .8, np.abs(r - 26) - .5, np.where(r < 26, np.abs(np.minimum(np.abs(x + y), np.abs(x - y)) / 1.41) - .7, 9), np.where((r > 34) & (r < 41), np.abs(np.mod(a * 8 / math.pi + .5, 1) - .5) * r * math.pi / 8 - .8, 9)])
        return np.maximum(s, np.abs(P[:, 2] - 4) - .5)
    p.append(Part(lambda P: np.maximum(sign(P) * .7, -.3), ramp('1c8a97', '2fb9b6', '6fe0d2'), glow=True, line=False))
    return shot(p, 330, 330, 165, 165, far=420, steps=70)


_n = None
def ndi_noise(x, y):
    global _n
    if _n is None:
        r = np.random.default_rng(1)
        g = ndi.gaussian_filter(r.random((400, 400)), 7, mode='wrap')
        _n = (g - g.min()) / (g.max() - g.min())
    return _n[np.clip(y + 200, 0, 399).astype(int), np.clip(x + 200, 0, 399).astype(int)]


def pavement():
    """Calçada em volta da fonte: plana, de pedras em anel."""
    def tint(P):
        x, y = P[:, 0], P[:, 1]
        r, a = np.hypot(x, y), np.arctan2(y, x)
        ring = np.floor((r - 60) / 11)
        k = np.maximum(np.round(2 * math.pi * (66 + ring * 11) / 15), 1)
        u = a / (2 * math.pi) * k + ring * .5
        j = (np.abs((r - 60) / 11 - np.round((r - 60) / 11)) * 11 < .7) | (np.abs(u - np.round(u)) * 2 * math.pi * r / k < .7)
        return -.22 * j + .12 * (h3(ring, np.floor(np.mod(u, k)), ring * 0, 3) - .5) - .14 - .1 * (h3(np.floor(x), np.floor(y), x * 0, 8) > .95) - .14 * (ndi_noise(x, y) > .66)
    return shot([Part(cyl((0, 0, -1), 95, 1.6, rnd=.6), STONE, tint=tint)], 200, 200, 100, 100, far=300, outline=False)


def fountain():
    """Bacia (fica no chão) com a água em 8 quadros, e o miolo de duas taças (entra na ordem de profundidade)."""
    R = 58
    rim = cut(cyl((0, 0, 5), R, 6.4, rnd=1.6), cyl((0, 0, 12), R - 8, 9, rnd=1))
    seg = lambda P: -.24 * (np.abs(np.mod(np.arctan2(P[:, 1], P[:, 0]) / (2 * math.pi) * 24 + .5, 1) - .5) * 2 * math.pi * R / 24 < .8)
    basin = [Part(rim, MARBLE, tint=seg), Part(cyl((0, 0, 2), R - 7, 3.6, rnd=.2), WATER, line=False)]
    info = {}
    b = shot(basin, 140, 140, 70, 74, far=300, info=info)
    pos, wet = info['pos'], info['id'] == 1
    x, y = np.nan_to_num(pos[..., 0]), np.nan_to_num(pos[..., 1])
    r = np.hypot(x, y)
    frames = []
    for f in range(8):
        t = f / 8 * 2 * math.pi
        w = np.sin(r * .42 - t) * .5 + np.sin(x * .23 + 1.7 * np.sin(y * .17 + t) + t) * .35 + np.sin(y * .31 + 1.3 * np.sin(x * .13) - t) * .35
        v = .42 + .13 * w - .16 * ((x + y * .6) < -R * .55) + .25 * (w > 1.02) + .2 * ((np.abs(r - 20 - 5 * np.sin(t / 2) ** 2) < 1.2) & (h3(np.floor(x / 3), np.floor(y / 3), x * 0, f) > .35))
        im = b.copy()
        im[wet, :3] = WATER[np.clip((v[wet] * 6).astype(int), 0, 5)]
        frames.append(im)
    save('fonte', np.concatenate(frames, 1))
    top = [Part(cyl((0, 0, 9), 7, 9, r2=5), MARBLE), Part(cyl((0, 0, 2.6), 11, 2.4, rnd=1), MARBLE)]
    top.append(Part(cut(cyl((0, 0, 21), 15, 4, rnd=1, r2=22), cyl((0, 0, 25), 18, 3.4)), MARBLE))
    top.append(Part(cyl((0, 0, 21.8), 18.6, 1), WATER, line=False))
    top += [Part(cyl((0, 0, 29), 4, 8, r2=3.2), MARBLE), Part(cut(cyl((0, 0, 38), 6.5, 3, rnd=.8, r2=11), cyl((0, 0, 41.4), 8.6, 2.6)), MARBLE), Part(cyl((0, 0, 39), 9, .8), WATER, line=False), Part(cap((0, 0, 40), (0, 0, 46), 2.4, .6), GOLD)]
    frames = []
    for f in range(8):
        falls = []
        for ring, n, z0, z1, out in ((21.4, 14, 23, 5, 3.5), (10.6, 8, 40, 23, 2.5)):
            for i in range(n):
                a = (i + .5) / n * 2 * math.pi
                for s_ in range(3):
                    u = (s_ + f / 8 + h3(np.array([i]), np.array([n]), np.array([1]))[0]) / 3 % 1
                    pt = lambda q: (math.cos(a) * (ring + out * q), math.sin(a) * (ring + out * q), z0 + 1.5 * math.sin(q * 3) - (z0 - z1) * q * q)
                    falls.append(cap(pt(u), pt(min(u + .22, 1)), .75, .6))
        w = Part(lambda P: np.min([q(P) for q in falls], 0), WATER[3:], glow=True, line=False)
        im, solid = (shot(ps, 72, 84, 36, 60, far=260, outline=o) for ps, o in ((top + [w], False), (top, True)))
        im[im[..., 3] == 0] = solid[im[..., 3] == 0]     # contorno só na pedra, não na água
        frames.append(im)
    save('chafariz', np.concatenate(frames, 1))


# ---------------------------------------------------------------- chão: do tamanho do mundo, calmo, com poucas flores
def noise(rng, h, w, s):
    g = ndi.gaussian_filter(rng.standard_normal((h, w)), s, mode='wrap')
    return g / g.std()


def ground(name, seed, cols, petals, density):
    """cols: do mais escuro ao mais claro (4 tons de grama)."""
    H, W = 680, 1040
    rng = np.random.default_rng(seed)
    big, mid, small = noise(rng, H, W, 70), noise(rng, H, W, 18), noise(rng, H, W, 3)
    v = big * .55 + mid * .3 + small * .16
    pal = np.array([rgb(c) for c in cols], float)
    idx = np.digitize(v, (-.95, .05, 1.0))
    img = pal[idx]
    # folhinhas em pé: 3 pontos claros com o pé escuro, só em alguns canteiros
    where = noise(rng, H, W, 26)
    n = int(H * W * density)
    ys, xs = rng.integers(6, H - 3, n), rng.integers(4, W - 4, n)
    for y, x in zip(ys, xs):
        if where[y, x] < .25 and rng.random() > .12:
            continue
        i = idx[y, x]
        hi, lo = pal[min(i + 1, 3)] * 1.05 + 4, pal[max(i - 1, 0)] * (.92 if i else .88)
        lean = rng.integers(-1, 2)
        for k in range(rng.integers(2, 4)):
            bx, hgt = x + k * 2 - 2, rng.integers(2, 5)
            for j in range(hgt):
                img[y - j, np.clip(bx + (lean if j > hgt - 2 else 0), 0, W - 1)] = hi if j else lo
        img[y + 1, max(x - 2, 0):x + 3] = lo
    # flores miúdas em pequenos grupos bem espalhados
    for _ in range(petals[0]):
        cx, cy = rng.integers(20, W - 20), rng.integers(20, H - 20)
        c, d = [np.array(rgb(h), float) for h in petals[1][rng.integers(len(petals[1]))]]
        for _ in range(rng.integers(2, 6)):
            x, y = cx + int(rng.normal(0, 9)), cy + int(rng.normal(0, 6))
            if not (3 < x < W - 3 and 3 < y < H - 4):
                continue
            img[y + 1:y + 3, x] = pal[0]
            img[y, x - 1:x + 2] = d
            img[y - 1, x] = img[y, x] = c
    a = np.dstack([np.clip(img, 0, 255).astype(np.uint8), np.full((H, W), 255, np.uint8)])
    save(name, a)


def job(a):
    f, args = a
    return a, globals()[f](*args)


def strip(f, n):
    with Pool() as pool:
        ims = [r[1] for r in pool.map(job, [(f, (v,)) for v in range(n)])]
    return np.concatenate(ims, 1)


def tiles(f, nv):
    out = np.zeros(((UP + T) * nv, T * 16, 4), np.uint8)
    with Pool() as pool:
        for (_, (m, v)), im in pool.imap_unordered(job, [(f, (m, v)) for m in range(16) for v in range(nv)], 4):
            out[v * (UP + T):(v + 1) * (UP + T), m * T:(m + 1) * T] = im
    return out


ALL = {
    'ruinas': lambda: save('ruinas', tiles('wall', 4)), 'sebe': lambda: save('sebe', tiles('hedge', 16)),
    'arvore': lambda: save('arvore', strip('tree', 4)), 'coluna': lambda: save('coluna', strip('pillar', 4)),
    'entulho': lambda: save('entulho', strip('rubble', 4)), 'moita': lambda: save('moita', strip('bush', 4)),
    'tombada': lambda: save('tombada', fallen()), 'laje': lambda: save('laje', strip('slab', 4)),
    'canteiro': lambda: save('canteiro', strip('flowers', 4)), 'altar': lambda: save('altar', altar()),
    'calcada': lambda: save('calcada', pavement()), 'fonte': fountain,
    'campo': lambda: ground('campo', 4, ('3f7a55', '4b8a58', '5a995a', '6ca860'), (26, [('fff6d0', 'ffffff'), ('ffe071', 'f2b13c'), ('ffd9e2', 'f08fae')]), .0042),
    'jardim': lambda: ground('jardim', 9, ('2f6f5c', '397f62', '458f66', '56a06d'), (34, [('fff6d0', 'ffffff'), ('ffd9e2', 'f08fae'), ('e7dcff', 'b79af0')]), .0050),
}

if __name__ == '__main__':
    for n in sys.argv[1:] or ALL:
        ALL[n]()
