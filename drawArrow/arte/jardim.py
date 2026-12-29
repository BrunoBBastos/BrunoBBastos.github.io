"""Plantas: gramado aparado do Jardim, cerca viva, árvores, moitas e florezinhas."""
import math, os
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from aseprite import save
from ruinas import rgb, strip, tiles, WALL, MOSS, OUT, HERE, T

LEAF = [rgb(c) for c in ('12302a', '1d4a36', '2a6340', '3d7f47', '5a9d50', '86bf60', 'b4dc7e')]
PINK = [rgb(c) for c in ('4a2038', '86405f', 'bb6286', 'df8cab', 'f3b5c8', 'fcdde2', 'fff5f2')]
LAWN = [rgb(c) for c in ('2f7350', '357c54', '3c8558', '44905c', '54a064')]
FLOWERS = [('f284b0', 'fff1a0'), ('fbf8ec', 'ffd44f'), ('b79bf0', 'fff1a0'), ('ffdf58', 'e8973a')]


def dot(a, x, y, color):
    if 0 <= y < a.shape[0] and 0 <= x < a.shape[1]:
        a[y, x] = color


def flower(a, x, y, kind):
    p, c = (rgb(h) for h in FLOWERS[kind])
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        dot(a, x + dx, y + dy, p)
    dot(a, x, y, c)


def hedge(mask, seed):
    """Cerca viva aparada. mask: bits N=1 L=2 S=4 O=8 ligados quando ela continua daquele lado."""
    r = np.random.default_rng(seed * 100 + 7)           # mesma folhagem para as 16 combinações
    n, e, s, w = (bool(mask & b) for b in (1, 2, 4, 8))
    a = np.zeros((T, T, 4), np.uint8)
    tone = np.full((T, T), 3)
    for _ in range(46):                                 # folhas, dando a volta na borda do bloco
        x, y, k = r.integers(0, T), r.integers(0, T), r.choice([-1, 1, 1, 2])
        for dx, dy, q in ((0, 0, k), (1, 0, k), (0, 1, k - 1), (1, 1, -1)):
            tone[(y + dy) % T, (x + dx) % T] = 3 + q
    top = T if s else T - 7
    Y, X = np.mgrid[0:T, 0:T]
    if not n:
        tone[0:3] += 1
    if not w:
        tone[:, 0:3] += 1
    if not e:
        tone[:, -3:] -= 1
    a[:] = np.array(LEAF, np.uint8)[np.clip(tone, 2, 6)]
    if not s:
        f = np.clip(tone - 2, 1, 2)
        a[top:] = np.array(LEAF, np.uint8)[f][top:]
        a[top] = LEAF[1]
        a[T - 1] = LEAF[0]
    if not n:
        a[0] = LEAF[0]
    if not w:
        a[:, 0] = LEAF[0]
    if not e:
        a[:, -1] = LEAF[0]
    for on, cx, cy in ((not n and not w, 0, 0), (not n and not e, 1, 0), (not s and not w, 0, 1), (not s and not e, 1, 1)):
        if on:                                          # cantos arredondados
            q = 5
            dx = np.where(cx, X - (T - 1 - q), q - X)
            dy = np.where(cy, Y - (T - 1 - q), q - Y)
            d = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0))
            corner = (dx > 0) & (dy > 0)
            a[corner & (d > q - .9)] = LEAF[0]
            a[corner & (d > q + .5)] = 0
    r2 = np.random.default_rng(seed * 100 + mask)
    if not s:                                           # recorte da folhagem na base
        for x in range(T):
            if a[T - 1, x, 3] and r2.random() < .35:
                a[T - 1, x] = 0
                if a[T - 2, x, 3]:
                    a[T - 2, x] = LEAF[0]
    if seed in (1, 3):
        for _ in range(2):
            flower(a, int(r2.integers(4, 16)), int(r2.integers(4, 11)), 1 if seed == 1 else 0)
    return a


def tree(seed, size=46, ramp=LEAF, spots=None, radius=18.5):
    """Copa redonda vista de cima: uma porção de tufos, com luz vindo de cima e da esquerda."""
    r = np.random.default_rng(seed + 400)
    c = (size - 1) / 2
    X, Y = np.meshgrid(np.arange(size) - c, np.arange(size) - c)
    a = np.zeros((size, size, 4), np.uint8)
    puffs = [(math.cos(b) * (radius - 6), math.sin(b) * (radius - 6), r.uniform(5.6, 7)) for b in np.linspace(0, 2 * math.pi, 11)[:-1] + r.uniform(0, 1)]
    puffs += [(math.cos(b) * radius * .36, math.sin(b) * radius * .36, r.uniform(6, 7.5)) for b in np.linspace(0, 2 * math.pi, 6)[:-1] + r.uniform(0, 1)]
    puffs += [(-1.5, -2, 7)]
    fine = r.standard_normal((size, size))
    for x, y, q in sorted(puffs[:10], key=lambda p: -(p[0] + p[1])) + sorted(puffs[10:], key=lambda p: -(p[0] + p[1])):
        d = np.hypot(X - x, Y - y) / q
        m = d < 1
        light = -((X - x) + (Y - y) * 1.2) / q * .95 - (x + y * 1.2) / radius * .85
        t = np.clip(np.round(3 + light + .38 * fine), 1, 6).astype(int)
        a[m] = np.array(ramp, np.uint8)[t][m]
        a[m & (d > .86) & ((X - x) + (Y - y) > 0)] = ramp[1]
    solid = a[..., 3] > 0
    p = np.pad(solid, 1)
    inner = p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    a[solid & ~inner] = ramp[0]
    for _ in range(9 if spots else 0):
        b, q = r.uniform(0, 6.28), radius * .8 * math.sqrt(r.random())
        x, y = int(c + math.cos(b) * q), int(c + math.sin(b) * q)
        for dx, dy, k in ((0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 0)):
            dot(a, x + dx, y + dy, spots[k])
    return a


def shrub(seed, size=26):
    """Moita baixa e florida: cabe num bloco e a flecha passa por cima."""
    a = tree(seed + 20, size, radius=11, spots=None)
    r = np.random.default_rng(seed + 900)
    for _ in range(5):
        b, q = r.uniform(0, 6.28), r.uniform(0, 7)
        flower(a, int(size / 2 + math.cos(b) * q), int(size / 2 + math.sin(b) * q), seed)
    return a


def fountain(k, size=132):
    """Fonte redonda com dois tanques; k é o quadro da água."""
    r = np.random.default_rng(12)
    c = (size - 1) / 2
    X, Y = np.meshgrid(np.arange(size) - c, np.arange(size) - c)
    a = np.zeros((size, size, 4), np.uint8)
    WATER = np.array([rgb(h) for h in ('1f5f86', '2b7ba4', '3b99bf', '62b9d3', '9adbe6', 'e6fbfb')], np.uint8)
    stone = np.array(WALL, np.uint8)
    fine = r.standard_normal((size, size))
    ang = np.arctan2(Y, X)

    def ring(r0, r1, lift, blocks):
        """Mureta de pedra entre os raios r1 e r0, com a face da frente aparecendo embaixo."""
        d, front = np.hypot(X, Y + lift), np.hypot(X, Y - lift)
        face = ((front < r0) | (np.hypot(X, Y) < r0)) & ~(d < r0)
        a[face] = stone[2]
        a[face & (np.round(ang * blocks) % 3 == 0)] = stone[1]
        a[face & (front > r0 - 1.3)] = stone[0]
        top = (d < r0) & (d >= r1)
        light = -(X + Y * 1.2) / (r0 * 1.5)
        frac = (ang + math.pi) / (2 * math.pi) * blocks % 1
        t = np.clip(np.round(4.3 + 1.1 * light + .3 * fine), 3, 6).astype(int)
        a[top] = stone[t][top]
        a[top & (frac < blocks / (2 * math.pi * r0) * 1.4)] = stone[2]
        a[top & ((d > r0 - 1.2) | (d < r1 + 1.1))] = stone[0]
        return d < r1, d

    def water(m, d, r1, base, waves):
        t = np.full((size, size), float(base))
        t += .8 * (np.cos((d - k * waves / 4) * 2 * math.pi / waves) > .82)      # ondas saindo do centro
        t += .28 * fine
        t -= 1.1 * ((d > r1 - 5) & (Y < 0))                                      # sombra da mureta
        a[m] = WATER[np.clip(np.round(t), 0, 4).astype(int)][m]

    m, d = ring(62, 53, 3, 26)
    water(m, d, 53, 1.7, 13)
    for i in range(16):                          # respingos onde a água do tanque de cima cai
        b = i * math.pi / 8 + (k % 2) * .2
        x, y = int(round(math.cos(b) * 30 + c)), int(round(math.sin(b) * 30 + c + 2))
        a[y, x] = WATER[5]
        a[y, x + 1] = WATER[4]
    m, d = ring(25, 19, 5, 12)
    water(m, d, 19, 2.4, 9)
    m, d = ring(8, 4.5, 6, 6)
    a[m] = WATER[4]
    for i in range(8):                           # jato
        b = i * math.pi / 4 + k * .2
        q = 6 + (i * 3 + k * 2) % 6
        a[int(round(math.sin(b) * q + c - 6)), int(round(math.cos(b) * q + c))] = WATER[5]
    a[int(c) - 8:int(c) - 4, int(c) - 1:int(c) + 3] = WATER[5]
    d = np.hypot(X, Y + 3)
    wob = gaussian_filter(r.standard_normal((size, size)), 3)
    moss = (d > 53) & (d < 61) & (wob / wob.std() > 1.35) & (a[..., 3] > 0)
    a[moss] = np.array(MOSS, np.uint8)[np.clip(np.round(1.6 + .8 * fine), 0, 3).astype(int)][moss]
    return a


def patch(seed):
    """Tufinho de flores no gramado: só enfeite."""
    r = np.random.default_rng(seed + 70)
    a = np.zeros((T, T, 4), np.uint8)
    for _ in range(5):
        x, y = r.integers(3, 17), r.integers(5, 17)
        for dx, dy in ((-1, -1), (0, 0), (1, -1), (0, -1)):
            dot(a, x + dx, y + dy, LAWN[4] if dy else LAWN[0])
    for _ in range(3):
        flower(a, int(r.integers(4, 16)), int(r.integers(4, 15)), seed)
    return a


def lawn():
    """Gramado aparado em faixas, com pétalas caídas. Emenda com ele mesmo nos quatro lados."""
    W, H = 800, 600
    r = np.random.default_rng(33)
    noise = lambda s: (lambda n: (n - n.mean()) / n.std())(gaussian_filter(r.standard_normal((H, W)), s, mode='wrap'))
    Y, X = np.mgrid[0:H, 0:W]
    stripe = ((X // 40) % 2).astype(float)
    tone = np.clip(np.round(1 + 1.0 * stripe + .28 * noise(40) + .2 * noise(.9)), 0, 3).astype(int)
    base = np.array(LAWN, np.uint8)[tone]
    blades = np.zeros((H, W, 4), np.uint8)
    for _ in range(1500):
        x, y = r.integers(2, W - 2), r.integers(3, H - 1)
        c = LAWN[min(tone[y, x] + 1, 4)]
        up = -1 if (x // 40) % 2 else 1                 # a grama deita para um lado em cada faixa
        blades[y, x] = blades[y + up, x] = c
    petals = np.zeros((H, W, 4), np.uint8)
    for _ in range(60):
        x, y = r.integers(4, W - 4), r.integers(4, H - 4)
        c = rgb(('f7b9cd', 'fbf3ee', 'f7b9cd')[r.integers(0, 3)])
        petals[y, x] = c
        if r.random() < .5:
            petals[y, x + 1] = c
    return [('faixas', base), ('grama', blades), ('petalas', petals)]


if __name__ == '__main__':
    layers = lawn()
    out = Image.fromarray(layers[0][1], 'RGBA')
    for _, l in layers[1:]:
        out.alpha_composite(Image.fromarray(l, 'RGBA'))
    out.convert('RGB').quantize(32, dither=Image.Dither.NONE).save(os.path.join(OUT, 'jardim.png'), optimize=True)
    save(os.path.join(HERE, 'jardim.aseprite'), [(n, [l]) for n, l in layers], [100])
    tiles('sebe', hedge)
    strip('arvore', [tree(0), tree(1, spots=[rgb('a82432'), rgb('ef4b45')]), tree(2, ramp=PINK), tree(3)])
    strip('moita', [shrub(i) for i in range(4)])
    strip('fonte', [fountain(k) for k in range(4)])
    strip('canteiro', [patch(i) for i in range(4)])
