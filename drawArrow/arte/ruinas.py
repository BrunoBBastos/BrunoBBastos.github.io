"""Ruínas: gera ../patio.png (chão da área 2) e ../ruinas.png (blocos de 20x20) com os .aseprite."""
import math, os
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from aseprite import save

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..')
W, H, T = 800, 600, 20


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


WALL = [rgb(c) for c in ('262833', '444853', '646972', '858a8e', 'a6aaa6', 'c6c8bc', 'e2e2d2')]
MOSS = [rgb(c) for c in ('2c5a3c', '3f7b45', '5a994c', '7fb95c')]
SAND = [rgb(c) for c in ('857659', '94856a', '9f9074', 'a99a7d', 'b3a588')]


# ---------------------------------------------------------------- blocos de parede
def wall(mask, seed):
    """mask: bits N=1 L=2 S=4 O=8 ligados quando há parede vizinha daquele lado."""
    r = np.random.default_rng(seed * 100 + mask)
    n, e, s, w = (bool(mask & b) for b in (1, 2, 4, 8))
    a = np.zeros((T, T, 4), np.uint8)
    top = T if s else T - 7
    for y in range(T):                          # pedras do topo, em fiadas desencontradas
        row = y // 10
        for x in range(T):
            xx = (x + (row * 5)) % T
            shade = 4 + ((xx // 10 + row + seed) % 3 == 0) - (r.random() < .10)
            if y % 10 == 9 or xx % 10 == 9:
                shade = 2
            elif y % 10 == 0 or xx % 10 == 0:
                shade += 1
            a[y, x] = WALL[min(shade, 6)]
    if not s:                                   # face da frente, mais escura
        for y in range(top, T):
            for x in range(T):
                k = 2 if (x + 4 + seed * 3) % 9 else 1
                a[y, x] = WALL[k if y > top + 1 else 3 if y == top + 1 else 1]
        a[T - 1] = WALL[0]
    for x in range(T):                          # beiradas: luz em cima e à esquerda, contorno em volta
        if not n:
            a[0, x], a[1, x] = WALL[0], WALL[6]
    for y in range(T):
        if not w:
            a[y, 0] = WALL[0]
            if y < top:
                a[y, 1] = WALL[6] if y else WALL[0]
        if not e:
            a[y, T - 1] = WALL[0]
            if y < top:
                a[y, T - 2] = WALL[3]
    # lascas: quinas e beiradas comidas pelo tempo
    def bite(cx, cy, rad):
        for y in range(T):
            for x in range(T):
                d = math.hypot(x - cx, y - cy)
                if d < rad:
                    a[y, x] = 0
                elif d < rad + 1.1 and a[y, x, 3]:
                    a[y, x] = WALL[0]
    if not n and not w:
        bite(-1, -1, r.uniform(2.5, 5.5))
    if not n and not e:
        bite(T, -1, r.uniform(2.5, 5.5))
    if not s and not w:
        bite(-1, T, r.uniform(2, 4))
    if not s and not e:
        bite(T, T, r.uniform(2, 4))
    if not n and r.random() < .6:
        bite(r.uniform(5, 15), -1.6, r.uniform(2.5, 4))
    for _ in range(2):                          # rachaduras
        x, y = r.integers(4, 15), r.integers(3, 9)
        for _ in range(r.integers(3, 7)):
            if a[y, x, 3] and y < top - 1:
                a[y, x] = WALL[1]
            x, y = np.clip(x + r.integers(-1, 2), 2, 17), min(y + 1, T - 1)
    if seed % 4 in (1, 3):                      # musgo e hera
        cx, cy = r.uniform(3, 17), r.uniform(1, 9)
        for _ in range(46):
            x, y = int(cx + r.normal(0, 3.6)), int(cy + abs(r.normal(0, 4.5)))
            if 0 <= x < T and 0 <= y < T - 1 and a[y, x, 3]:
                a[y, x] = MOSS[int(np.clip(2.4 - y / 9 + r.uniform(-1, 1), 0, 3))]
    return a


def round_stone(size, r0, r1, seed, face=0):
    """Coluna vista de cima: tambor redondo com caneluras e uma face para a frente."""
    r = np.random.default_rng(seed)
    a = np.zeros((size, size, 4), np.uint8)
    c = (size - 1) / 2
    X, Y = np.meshgrid(np.arange(size) - c, np.arange(size) - c)
    d = np.hypot(X, Y + face / 2)
    body = (np.hypot(X, Y - face / 2) < r0) | ((np.abs(X) < r0) & (np.abs(Y) < face / 2))
    a[body] = WALL[2]
    a[body & (np.round(X) % 4 == 0)] = WALL[1]
    a[body & (np.abs(X) > r0 - 1.2)] = WALL[0]
    edge = body & ~(np.roll(body, -1, 0))
    a[edge] = WALL[0]
    m = d < r0
    lit = np.clip(4.4 - (X + Y) / r0 * .9 + r.uniform(-.3, .3, X.shape), 2, 6).astype(int)
    a[m] = np.array(WALL, np.uint8)[lit][m]
    ang = np.arctan2(Y + face / 2, X)
    a[m & (d > r0 - 2.2) & (np.cos(ang * 12) > .2)] = WALL[3]
    a[m & (np.abs(d - r1) < .6)] = WALL[2]
    a[m & (d > r0 - 1)] = WALL[0]
    if seed % 2:                                # quebrada
        x, y = 0., -face / 2.
        for _ in range(int(r0)):
            a[int(y + c), int(x + c)] = WALL[1]
            x, y = x + r.uniform(.2, 1), y + r.uniform(-.9, .9)
        for _ in range(26):
            i, j = int(c - face / 2 + r.normal(-3, 3)), int(c + r.normal(-4, 3))
            if m[np.clip(i, 0, size - 1), np.clip(j, 0, size - 1)]:
                a[i, j] = MOSS[r.integers(1, 4)]
    return a


def rubble(seed):
    r = np.random.default_rng(seed + 50)
    a = np.zeros((T, T, 4), np.uint8)
    X, Y = np.meshgrid(np.arange(T), np.arange(T))
    stones = [(6, 7, 4.6), (14, 6, 4), (10, 13.5, 5), (4, 15, 3), (16.5, 14.5, 2.9)]
    for x, y, q in sorted(stones, key=lambda t: t[1]):
        x, y, q = x + r.uniform(-1, 1), y + r.uniform(-1, 1), q + r.uniform(-.5, .4)
        ang = np.arctan2(Y - y, X - x)
        d = np.hypot(X - x, (Y - y) * 1.15) / (q * (1 + .14 * np.sign(np.sin(ang * 4 + r.uniform(0, 6)))))
        m = d < 1
        lit = np.clip(3.9 - ((X - x) * .6 + (Y - y)) / q * 1.5, 1, 6).astype(int)
        a[m] = np.array(WALL, np.uint8)[lit][m]
        a[m & (d > .78)] = WALL[0]
    for _ in range(10):
        i, j = r.integers(3, 17, 2)
        if a[i, j, 3]:
            a[i, j] = MOSS[r.integers(1, 4)]
    return a


def slab(seed):
    """Laje solta no chão: só enfeite."""
    r = np.random.default_rng(seed + 80)
    a = np.zeros((T, T, 4), np.uint8)
    x0, y0, x1, y1 = r.integers(1, 4), r.integers(1, 4), r.integers(15, 19), r.integers(13, 18)
    a[y0:y1, x0:x1] = WALL[3]
    a[y0:y1, x0:x1][r.random((y1 - y0, x1 - x0)) < .12] = WALL[2]
    a[y0, x0:x1] = a[y0:y1, x0] = WALL[4]
    a[y1 - 1, x0:x1] = a[y0:y1, x1 - 1] = WALL[1]
    for cx, cy in ((x0, y0), (x1 - 1, y0), (x0, y1 - 1), (x1 - 1, y1 - 1)):
        k = r.uniform(0, 5)
        X, Y = np.meshgrid(np.arange(T), np.arange(T))
        a[np.abs(X - cx) + np.abs(Y - cy) < k] = 0
    x, y = r.integers(6, 13), y0
    while y < y1:
        a[y, np.clip(x, 0, T - 1)] = WALL[1] if a[y, np.clip(x, 0, T - 1), 3] else 0
        x, y = x + r.integers(-1, 2), y + 1
    return a


# ---------------------------------------------------------------- chão do pátio: lajes gastas, pouco contraste
def patio():
    rng = np.random.default_rng(77)
    noise = lambda s: (lambda n: (n - n.mean()) / n.std())(gaussian_filter(rng.standard_normal((H, W)), s, mode='wrap'))
    large, fine, moss = noise(55), noise(1), noise(38) + .22 * noise(3)
    tone = 2 + .45 * large + .22 * fine
    joints = np.zeros((H, W), bool)
    y = 0
    while y < H:
        h = int(rng.integers(26, 40))
        x = -int(rng.integers(0, 40))
        while x < W:
            w = int(rng.integers(34, 62))
            tone[y:y + h, max(x, 0):x + w] += rng.uniform(-.38, .38)
            joints[y:y + h, max(x, 0)] = True
            x += w
        joints[y] = True
        y += h
    joints &= noise(3) > -.75
    base = np.array(SAND, np.uint8)[np.clip(np.round(tone), 1, 4).astype(int)]
    base[joints] = SAND[0]
    green = np.zeros((H, W, 4), np.uint8)
    G = [rgb(c) for c in ('5d7a48', '6a8a50', '7a9a5a')]
    m = ((moss > 1.35) & (noise(5) > 1.7)) | (joints & (moss > .8))
    green[m] = np.array(G, np.uint8)[np.clip(np.round(1 + .6 * fine), 0, 2).astype(int)][m]
    tufts = np.zeros((H, W, 4), np.uint8)
    ys, xs = np.nonzero(joints & (moss > .8))
    for k in rng.choice(len(ys), 60, replace=False):
        for dy, dx in ((0, 0), (-1, -1), (-1, 1), (-2, 2), (-2, -2)):
            i, j = ys[k] + dy, xs[k] + dx
            if 0 <= i < H and 0 <= j < W:
                tufts[i, j] = rgb('8fb066')
    return [('lajes', base), ('musgo', green), ('tufos', tufts)]


if __name__ == '__main__':
    # ruinas.png: linhas 0 a 3 = paredes (16 combinações de vizinhos), linha 4 = entulho (4), laje (4)
    atlas = np.zeros((T * 5, T * 16, 4), np.uint8)
    for v in range(4):
        for mask in range(16):
            atlas[v * T:(v + 1) * T, mask * T:(mask + 1) * T] = wall(mask, v)
        atlas[4 * T:, v * T:(v + 1) * T] = rubble(v)
        atlas[4 * T:, (v + 4) * T:(v + 5) * T] = slab(v)
    Image.fromarray(atlas, 'RGBA').save(os.path.join(OUT, 'ruinas.png'), optimize=True)
    save(os.path.join(HERE, 'ruinas.aseprite'), [('blocos', [atlas])], [100])
    cols = [round_stone(32, 11.5, 6, s, 6) for s in (0, 1, 2, 3)]
    Image.fromarray(np.concatenate(cols, 1), 'RGBA').save(os.path.join(OUT, 'coluna.png'), optimize=True)
    save(os.path.join(HERE, 'coluna.aseprite'), [('coluna', cols)], [100] * 4)
    layers = patio()
    out = Image.fromarray(layers[0][1], 'RGBA')
    for _, l in layers[1:]:
        out.alpha_composite(Image.fromarray(l, 'RGBA'))
    out.convert('RGB').quantize(64, dither=Image.Dither.NONE).save(os.path.join(OUT, 'patio.png'), optimize=True)
    save(os.path.join(HERE, 'patio.aseprite'), [(n, [l]) for n, l in layers], [100])
