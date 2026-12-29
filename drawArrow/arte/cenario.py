"""Cenário em cor chapada e baixa resolução (1 pixel = 2 unidades do mundo; um bloco do mapa = 10 pixels)."""
import math, sys
import numpy as np
from scipy import ndimage as ndi
from r3d import rgb
from elenco import save

T, UP, WH = 10, 15, 15          # bloco, quanto o desenho sobe acima dele, altura da parede
C = lambda h: np.array([*rgb(h), 255], float)
INK = C('2b3140')
STONE_TOP, STONE_LIP = C('ecdcb0'), C('cdb68c')
STONE = [C(c) for c in ('a88d74', '8a7064', '6a5356', '4a3d49')]
HEDGE_TOP, HEDGE_LIT = C('86b34c'), C('b4d162')
HEDGE = [C(c) for c in ('4f8f48', '377247', '285a48', '1f4644')]
LEAF = [[C(c) for c in p.split()] for p in ('23594a 3f8a4b 76b04d b9d863', '1f5558 34836a 5fb07a a9dd90', '7c3440 bb5434 e8893f f9c062', '7a5a34 b08a38 dcb848 f4e08a')]
BARK, BARK2 = C('5b3a3c'), C('94603f')
RUNE = C('4fd0c0')
WATER = [C(c) for c in ('2a7690', '3c9cac', '74cfc5', 'eafbe6')]
FLOWERS = [(C('fff4d2'), C('ffffff')), (C('ffd05a'), C('fff0a8')), (C('f2869a'), C('ffd0cf'))]


def blank(w, h): return np.zeros((h, w, 4))
def grid(w, h): return np.meshgrid(np.arange(w) + .5, np.arange(h) + .5)


def wall(mask, v):
    """mask: vizinhos N1 L2 S4 O8. Topo claro, face em quatro faixas."""
    n, e, s, w = mask & 1, mask & 2, mask & 4, mask & 8
    im = blank(T, UP + T)
    for x in range(T):
        cut = 0
        if not (n or s) and not e: cut = 9 if x > 6 else 4 if x > 3 else 0
        elif not (n or s) and not w: cut = 9 if x < 3 else 4 if x < 6 else 0
        elif n and not s and not (e or w): cut = 4
        y0 = UP - WH + cut
        im[y0:y0 + T, x] = STONE_TOP
        if n and cut: im[y0 - cut:y0, x] = STONE[0]     # degrau: aparece o fim do bloco de trás
        if s: continue
        for j in range(WH - cut): im[y0 + T + j, x] = STONE[min((j + cut) * 4 // WH, 3)]
        im[y0 + T - 1, x] = STONE_LIP
    if not s:       # poucas juntas, um tom abaixo da faixa
        for x, y, l in ((1, 13, 3), (6, 17, 3), (2, 20, 2)) if v % 2 == 0 else ((5, 13, 3), (1, 16, 2), (6, 20, 3)):
            for i in range(l):
                if im[y, x + i, 3] and y > UP - WH + T: im[y, x + i] = STONE[min((y - T) * 4 // WH + 1, 3)]
    if v == 1 and im[4, 4, 3]: im[UP - WH + 3, 3:6] = STONE_LIP
    if v == 3 and im[4, 6, 3]: im[UP - WH + 5, 6:9] = STONE_LIP
    if v == 2 and not s:    # um pouco de verde
        g = C('6f9a48'); im[UP + T - 1, 1:4] = g; im[UP + T - 2, 2] = g; im[UP + T - 1, 7] = g
    return im


def hedge(mask, v):
    n, e, s, w = mask & 1, mask & 2, mask & 4, mask & 8
    im = blank(T, UP + T); r = np.random.default_rng(v * 16 + 5)
    y0 = UP - WH + 1
    for x in range(T):
        up = 0 if n else [1, 0, 0, 1, 1, 2, 1, 0, 0, 1][x]
        im[y0 - 1 + up:UP + T, x] = HEDGE_TOP
        if s: continue
        edge = [0, 1, 1, 0, 0, 1, 2, 1, 0, 0][x]
        for j in range(WH - 1):
            y = y0 + T + j; k = (j + edge) * 4 // WH
            im[y, x] = HEDGE[min(k, 3)]
        if not n: im[y0 - 1 + up, x] = HEDGE_LIT
    for _ in range(3):      # folhas claras no topo, escuras na face
        x, y = r.integers(1, T - 2), r.integers(y0 + 2, y0 + T - 1); im[y, x:x + 2] = HEDGE_LIT
    if not s:
        for _ in range(2):
            x, y = r.integers(0, T - 2), r.integers(y0 + T + 2, UP + T - 4); im[y, x:x + 2] = HEDGE[0]; im[y - 1, x + 1] = HEDGE[0]
        if v == 1: im[y0 + T + 4, 6] = im[y0 + T + 2, 3] = FLOWERS[0][1]
    if not w: im[y0 - 1:y0 + 1, 0] = 0; im[UP + T - 1, 0] = 0 if not s else im[UP + T - 1, 0]
    if not e: im[y0 - 1:y0 + 1, T - 1] = 0; im[UP + T - 1, T - 1] = 0 if not s else im[UP + T - 1, T - 1]
    return im


def balls(im, X, Y, spots, pal, steps=((0, 0, 1.), (-1.2, -1.8, .82), (-2.4, -3.6, .55), (-3, -4.8, .25)), sq=1.18):
    for (dx, dy, k), c in zip(steps, pal):
        for bx, by, br in spots: im[np.hypot(X - bx - dx * br / 9, (Y - by - dy * br / 9) * sq) < br * k] = c


def tree(v):
    w, h, ox, oy = 48, 56, 24, 46
    im = blank(w, h); X, Y = grid(w, h); X -= ox; Y -= oy
    im[(np.abs(X) < 2) & (Y > -20) & (Y < 1)] = BARK; im[(X > -2) & (X < -1) & (Y > -20) & (Y < 1)] = BARK2
    im[(np.abs(X) < 3) & (Y > -1) & (Y < 1)] = BARK
    r = np.random.default_rng(40 + v); j = lambda: r.uniform(-1, 1)
    balls(im, X, Y, [(j(), -25, 12.5), (-9 + j(), -21, 8.6), (9 + j(), -21 + j(), 8.8), (-5 + j(), -31, 8), (6, -31 + j(), 7.6)], LEAF[v])
    return im


def pillar(v):
    w, h, ox, oy = 20, 38, 10, 32
    im = blank(w, h); H = (24, 15, 27, 12)[v]; broken = v in (1, 3)
    for x in range(-5, 5):
        q = H - (max(0, (x + 5 if v == 1 else 4 - x)) * 7 // 9 if broken else 0)
        for j in range(q + 6):
            y = oy + 2 - j
            if y < 0: continue
            top = j >= q
            c = STONE_TOP if top else STONE[min((q - j) * 4 // q, 3)] if x > -3 else STONE_TOP if j > q * .45 else STONE_LIP
            im[y, ox + x] = c
    if not broken:
        y = oy + 2 - H + 3; im[y:y + 9, ox + 1] = RUNE; im[y + 3, ox - 1:ox + 4] = RUNE; im[y + 8, ox:ox + 3] = RUNE
    else: im[oy + 1:oy + 3, ox + 5:ox + 8] = STONE_LIP; im[oy + 3, ox + 5:ox + 8] = STONE[1]
    return im


def rock(im, x, y, w, d, h, k=1):
    im[y - h - d:y - h, x:x + w] = STONE_TOP; im[y - h:y, x:x + w] = STONE[k]; im[y - 1, x:x + w] = STONE[k + 1]


def rubble(v):
    im = blank(18, 18)
    for a in (((3, 8, 5, 3, 3), (9, 10, 6, 4, 4), (4, 14, 6, 3, 3)), ((4, 10, 8, 4, 4), (11, 14, 4, 2, 2), (2, 14, 4, 2, 2)),
              ((7, 8, 6, 3, 3), (3, 12, 6, 4, 3), (10, 14, 5, 3, 3)), ((3, 11, 6, 4, 4), (10, 9, 5, 3, 3), (9, 14, 5, 2, 2)))[v]: rock(im, *a)
    return im


def bush(v):
    im = blank(22, 20); X, Y = grid(22, 20); X -= 11; Y -= 13
    balls(im, X, Y, [(0, -3.2, 6.6), (-4, -1.4, 4.4), (4, -1.4, 4.4)], LEAF[(0, 1, 2, 1)[v]], ((0, 0, 1), (-1.4, -2, .74), (-2.6, -3.6, .38)))
    if v == 3: im[8, 8] = im[11, 12] = im[9, 14] = FLOWERS[2][1]
    return im


def fallen():
    im = blank(26, 18)
    for x0, x1, dy in ((3, 9, 0), (10, 17, 1), (18, 23, 0)):
        for j in range(8): im[4 + dy + j, x0:x1] = STONE_TOP if j < 3 else STONE[min((j - 3) * 4 // 5, 3)]
        im[4 + dy:12 + dy, x0] = STONE_LIP
    return im


def slab(v):
    im = blank(14, 14)
    for x, y, w, h in (((2, 3, 5, 3), (8, 6, 4, 3)), ((4, 5, 6, 3),), ((1, 7, 5, 3), (7, 3, 5, 3)), ((3, 3, 4, 3), (6, 8, 6, 3)))[v]:
        im[y:y + h, x:x + w] = C('b7ad84'); im[y + h, x:x + w] = C('5c7244')
    return im


def flowers(v):
    im = blank(14, 14); r = np.random.default_rng(v + 3); c, d = FLOWERS[(0, 2, 1, 0)[v]]
    for _ in range(4):
        x, y = r.integers(2, 12), r.integers(4, 11); im[y:y + 3, x] = C('3c6b40'); im[y, x - 1:x + 2] = c; im[y - 1, x] = im[y, x] = d
    return im


def disc(R, rings, seg, cols, edge):
    n = R * 2 + 8; im = blank(n, n); X, Y = grid(n, n); X -= n / 2; Y -= n / 2; r, a = np.hypot(X, Y), np.arctan2(Y, X)
    im[np.hypot(X, Y - edge) < R] = STONE[1]; im[np.hypot(X, Y - edge) < R - 0] = np.where((Y > R * .5)[..., None], STONE[2], STONE[1])[np.hypot(X, Y - edge) < R]
    top = r < R; k = np.minimum(np.searchsorted(rings, r), len(seg) - 1); s = np.array(seg)[k]
    u = a / (2 * math.pi) * s + k * .5; t = (np.sin(np.floor(np.mod(u, s)) * 12.99 + k * 78.2) * 43758.5) % 1
    im[top] = np.array(cols)[(t > .74).astype(int) + (t > .9)][top]
    j = top & ((np.abs(u - np.round(u)) * 2 * math.pi * r / np.maximum(s, 1) < .55) & (s > 1))
    for q in rings[:-1]: j |= np.abs(r - q) < .55
    im[j] = C('a3946f')
    return im, X, Y, r, a, top


def altar():
    im, X, Y, r, a, top = disc(80, [21, 39, 57, 90], [1, 12, 20, 28], [C('d3c69a'), C('c4b58a'), C('dfd3a8')], 3)
    s = (np.abs(r - 17) < .7) | (np.abs(r - 13) < .55) | ((r < 13) & ((np.abs(X + Y) < .8) | (np.abs(X - Y) < .8))) | ((r > 17) & (r < 20.5) & (np.abs(np.mod(a * 8 / math.pi + .5, 1) - .5) * r * math.pi / 8 < .6))
    im[s] = RUNE
    return im


def pavement(): return disc(48, [31, 37, 42.5, 60], [1, 34, 40, 46], [C('cabc92'), C('bbac82'), C('d8cba0')], 1)[0]


def fountain():
    n, cx, cy = 70, 35, 37
    X, Y = grid(n, n); X -= cx; Y -= cy; R = 29.4
    fr = []
    for f in range(8):
        t = f / 8 * 2 * math.pi; im = blank(n, n)
        im[np.hypot(X, Y) < R] = STONE[1]; im[(np.hypot(X, Y) < R) & (Y > R * .55)] = STONE[2]
        im[np.hypot(X, Y + 4) < R] = STONE_TOP; q = np.hypot(X, Y + 4)
        im[(q < R) & (np.abs(np.mod(np.arctan2(Y + 4, X) / (2 * math.pi) * 20 + .5, 1) - .5) * 2 * math.pi * R / 20 < .5)] = STONE_LIP
        im[q < R - 4] = STONE[2]; wet = np.hypot(X, Y + 2.4) < R - 4.4; wet &= q < R - 4
        r = np.hypot(X, Y + 2)
        w = np.sin(r * .85 - t) + .8 * np.sin(X * .4 + t + np.sin(Y * .35)) * np.sin(Y * .5 - t)
        im[wet] = np.array(WATER)[np.digitize(w, (.25, 1.25, 1.66))][wet]
        fr.append(im)
    save('fonte', np.concatenate(fr, 1))
    fr = []; X, Y = grid(36, 42); X -= 18; Y -= 30
    for f in range(8):
        im = blank(36, 42)
        e = lambda y, rx, ry: (X / rx) ** 2 + ((Y - y) / ry) ** 2 < 1
        im[(np.abs(X) < 4) & (Y > -14) & (Y < 1)] = STONE[1]; im[(X > -4) & (X < -2) & (Y > -14) & (Y < 1)] = STONE_LIP; im[e(0, 6, 3)] = STONE[1]
        im[e(-13, 11, 8)] = STONE[2]; im[e(-15, 11, 7.4)] = STONE_TOP; im[e(-15, 8.8, 5.6)] = WATER[1]; im[e(-14.4, 5.4, 3.2)] = WATER[2]
        im[(np.abs(X) < 2) & (Y > -25) & (Y < -14)] = STONE[1]; im[(X > -2) & (X < -1) & (Y > -25) & (Y < -14)] = STONE_LIP
        im[e(-24.4, 5.6, 4)] = STONE[2]; im[e(-25.6, 5.6, 3.6)] = STONE_TOP; im[e(-25.6, 3.8, 2.3)] = WATER[2]; im[(np.abs(X) < 1) & (Y > -30) & (Y < -25)] = C('ffd65a')
        for x0, n_, ytop, ybot in ((11, 9, -14, 2), (5.4, 5, -25, -15)):
            for i in range(n_):
                a = math.pi * (i + .5) / n_; x = 18 + int(round(math.cos(a) * (x0 + .6))); y1 = 30 + ytop + int(math.sin(a) * x0 * .55); y2 = y1 + (ybot - ytop) - int((1 - math.sin(a)) * 4)
                for y in range(y1, y2):
                    if (y - f * 1 + i * 5) % 8 < 5 and 0 <= x < 36: im[y, x] = WATER[3] if (y - f + i * 5) % 8 < 2 else WATER[2]
        fr.append(im)
    save('chafariz', np.concatenate(fr, 1))


def noise(rng, s, h=340, w=520):
    g = ndi.gaussian_filter(rng.standard_normal((h, w)), s, mode='wrap'); return g / g.std()


def ground(name, seed, cols, petals):
    """Quatro verdes em manchas largas, faixas de sol inclinadas, poucas folhinhas e quase nenhuma flor."""
    H, W = 340, 520; rng = np.random.default_rng(seed); Y, X = np.mgrid[0:H, 0:W]
    v = noise(rng, 34) * .72 + noise(rng, 9) * .3; idx = np.digitize(v, (-1.05, .25, 9))
    u = X + Y * .75
    for a, b in ((92, 58), (166, 9), (330, 84), (428, 12), (560, 66), (640, 9)): idx += (u > a) & (u < a + b)
    pal = np.array([C(c)[:3] for c in cols]); im = pal[np.minimum(idx, 3)]
    for _ in range(360):
        x, y = rng.integers(3, W - 6), rng.integers(6, H - 4)
        if v[y, x] < 0 and rng.random() < .75: continue
        c = pal[min(idx[y, x] + 1, 3)] if idx[y, x] < 3 else pal[2]
        for dx, h in ((0, 2), (2, 3), (4, 1)): im[y - h:y + 1, x + dx] = c
    for _ in range(15):
        cx, cy = rng.integers(14, W - 14), rng.integers(14, H - 14); c, d = FLOWERS[petals[rng.integers(len(petals))]]
        for _ in range(rng.integers(2, 5)):
            x, y = int(cx + rng.normal(0, 7)), int(cy + rng.normal(0, 5))
            if 3 < x < W - 4 and 3 < y < H - 5: im[y + 1:y + 3, x] = pal[0]; im[y, x - 1:x + 2] = c[:3]; im[y - 1, x] = im[y, x] = d[:3]
    save(name, np.dstack([im, np.full((H, W), 255.)]))


def floor():
    """Piso de pedra da área interna, guardado para os próximos níveis."""
    H, W = 340, 520; rng = np.random.default_rng(2); im = np.zeros((H, W, 3)); pal = [C(c)[:3] for c in ('8d8578', '9b9282', 'aaa08c')]
    for y in range(0, H, 20):
        for x in range(-10 if y // 20 % 2 else 0, W, 20):
            a, b = max(x, 0), min(x + 20, W); im[y:y + 20, a:b] = pal[rng.choice(3, p=(.2, .6, .2))]; im[y:y + 20, a] = C('756d66')[:3]
        im[y] = C('756d66')[:3]
    save('patio', np.dstack([im, np.full((H, W), 255.)]))


def art(rows, pal):
    look = {k: C(c) for k, c in pal.items()}
    return np.array([[look.get(ch, np.zeros(4)) for ch in r] for r in rows])


def icons():
    """Desenhados pixel a pixel: 11 x 11."""
    p = {'w': 'fbf1d6', 'c': '4fd0c0', 'v': 'aa7fe6', 'o': 'd2914f', 'r': 'e84a3c', 'b': '5b76a8', 'l': 'a9cfe0', 'y': 'ffd65a', 'n': '33406e'}
    a = ['...........', '.....vv....', '....v..v...', '....v..v...', 'r...v..v.c.', 'rooovoovowc', 'r...v..v.c.', '....v..v...', '....v..v...', '.....vv....', '...........']
    b = ['........ww.', '.......oww.', '.....oo....', '...oo......', '.ro......w.', '.rooooooowc', '.ro......w.', '...oo......', '.....oo....', '.......oww.', '........ww.']
    c = ['...........', '.nnnnnnnnn.', '.nllllbbbn.', '.nlllybbbn.', '.nlyyyyybn.', '.nlllybbbn.', '.nlllybbbn.', '..nllybbn..', '...nlbbn...', '....nnn....', '...........']
    d = ['.......www.', '.....wwwww.', '...wwwwwww.', '..wwlwwww..', '.wwlwwwww..', '.wlwwlww...', 'wwlwlwww...', 'wllwwll....', '.wllww.....', '..bll......', '...bb......']
    ic = [art(q, p) for q in (a, b, d, c)]      # mesma ordem de SKILLS, em Player.js
    save('icons', np.concatenate(ic, 1))
    X, Y = grid(17, 17); r = np.abs(X - 8.5) + np.abs(Y - 8.5); q = np.maximum(np.abs(X - 8.5), np.abs(Y - 8.5)); m = np.maximum(q, r * .72); out = []
    for i in ic:
        im = blank(17, 17); im[m < 8.6] = C('8a5a34'); im[m < 7.8] = C('ffd65a'); im[m < 6.6] = C('2b3a48')
        s = i[..., 3] > 0; im[3:14, 3:14][s] = i[s]; out.append(im)
    save('drop', np.concatenate(out, 1))
    tri = ['......r......', '.....rrr.....', '.....rrr.....', '....rrwrr....', '....rrwrr....', '...rrrwrrr...', '...rrrwrrr...', '..rrrrwrrrr..', '..rrrrrrrrr..', '.rrrrrwrrrrr.', '.rrrrrrrrrrr.', 'ddddddddddddd', '.............']
    sk = ['.............', '...wwwwwww...', '..wwwwwwwww..', '..wwwwwwwww..', '..wrrwwwrrw..', '..wrrwwwrrw..', '..wwwwdwwww..', '...wwwwwww...', '....wwwww....', '....w.w.w....', '....w.w.w....', '.............', '.............']
    q = {'r': 'ff3a2c', 'd': '9c2038', 'w': 'fff4e0'}
    save('alert', np.concatenate([art(tri, q), art(sk, {**q})], 1))


def strip(f, n): return np.concatenate([f(v) for v in range(n)], 1)
def tiles(f, n): return np.concatenate([np.concatenate([f(m, v) for m in range(16)], 1) for v in range(n)], 0)


ALL = {
    'ruinas': lambda: save('ruinas', tiles(wall, 4)), 'sebe': lambda: save('sebe', tiles(hedge, 4)), 'arvore': lambda: save('arvore', strip(tree, 4)),
    'coluna': lambda: save('coluna', strip(pillar, 4)), 'entulho': lambda: save('entulho', strip(rubble, 4)), 'moita': lambda: save('moita', strip(bush, 4)),
    'tombada': lambda: save('tombada', fallen()), 'laje': lambda: save('laje', strip(slab, 4)), 'canteiro': lambda: save('canteiro', strip(flowers, 4)),
    'altar': lambda: save('altar', altar()), 'calcada': lambda: save('calcada', pavement()), 'fonte': fountain, 'icones': icons, 'patio': floor,
    'campo': lambda: ground('campo', 4, ('5b7a3f', '71903f', '88a549', 'a4bb58'), (0, 1, 1)), 'jardim': lambda: ground('jardim', 9, ('3c6a48', '4c7f4d', '609453', '7dab5e'), (0, 2, 2)),
}
if __name__ == '__main__':
    for n in sys.argv[1:] or ALL: ALL[n]()
