"""Pedra: paredes, colunas, entulho, lajes, o altar do mago e o pátio (chão de interior, guardado para depois)."""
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


def drum(seed):
    """Pedaço de coluna tombada, de um bloco."""
    r = np.random.default_rng(seed + 30)
    a = np.zeros((T, T, 4), np.uint8)
    lying(a, 2, 4, 15 + seed % 2, 12, r)
    return a


def lying(a, x0, y0, length, thick, r):
    """Coluna deitada na horizontal: caneluras no comprimento e a boca redonda na ponta direita."""
    H_, W_ = a.shape[:2]
    X, Y = np.meshgrid(np.arange(W_), np.arange(H_))
    rad = (thick - 1) / 2
    cy = y0 + rad
    ragged = np.array([r.integers(0, 3) for _ in range(H_)])
    m = (Y >= y0) & (Y < y0 + thick) & (X >= x0 + ragged[Y]) & (X < x0 + length - 3)
    v = (Y - cy) / rad
    tone = np.clip(np.round(4.6 - 2.6 * (v + .35) ** 2 - 1.1 * v), 1, 6).astype(int)
    tone[(Y - y0) % 3 == 2] -= 1
    a[m] = np.array(WALL, np.uint8)[np.clip(tone, 0, 6)][m]
    for x in range(x0 + 13, x0 + length - 8, 14):          # emendas entre os tambores
        a[y0:y0 + thick, x] = WALL[1]
        a[y0 + 1:y0 + thick - 1, x + 1] = WALL[5]
    cap = ((X - (x0 + length - 4)) / 3.4) ** 2 + ((Y - cy) / rad) ** 2 <= 1.05
    a[cap] = WALL[4]
    a[cap & (((X - (x0 + length - 4)) / 1.8) ** 2 + ((Y - cy) / (rad * .5)) ** 2 <= 1)] = WALL[3]
    solid = a[..., 3] > 0
    p = np.pad(solid, 1)
    inner = p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    a[solid & ~inner] = WALL[0]
    for _ in range(int(length * .9)):
        i, j = int(y0 + abs(r.normal(0, 3))), int(r.integers(x0 + 2, x0 + length - 4))
        if a[i, j, 3] and tuple(a[i, j]) != WALL[0]:
            a[i, j] = MOSS[r.integers(1, 4)]


def fallen(seed):
    a = np.zeros((24, 44, 4), np.uint8)
    lying(a, 1, 5, 42, 14, np.random.default_rng(seed + 60))
    return a


def altar(size=284):
    """Tablado redondo de pedra, com anéis de lajes, um círculo gravado e mato nas frestas."""
    r = np.random.default_rng(9)
    c = (size - 1) / 2
    X, Y = np.meshgrid(np.arange(size) - c, np.arange(size) - c)
    d, ang = np.hypot(X, Y), np.arctan2(Y, X)
    wob = gaussian_filter(r.standard_normal((size, size)), 5)
    wob = wob / wob.std()
    fine = r.standard_normal((size, size))
    R = 136
    FLOOR = [rgb(h) for h in ('343b3f', '555d5e', '6a7270', '777f7b', '858c86', '979d94')]
    P = np.array(FLOOR, np.uint8)
    a = np.zeros((size, size, 4), np.uint8)
    out = d + 1.3 * wob < R
    side = (np.hypot(X, Y - 6) + 1.3 * wob < R) & ~out          # degrau visto de frente
    a[side] = FLOOR[1]
    a[side & (np.round(ang * 40) % 4 == 0)] = FLOOR[0]
    rings = [0, 25, 52, 80, 108, R + 9]
    parts = [1, 9, 16, 22, 28]
    tone = np.full((size, size), 3.)
    joint = np.zeros((size, size), bool)
    for k in range(5):
        m = (d >= rings[k]) & (d < rings[k + 1])
        turn_ = r.uniform(0, 6)
        cell = np.floor(((ang + turn_) % (2 * math.pi)) / (2 * math.pi) * parts[k]).astype(int)
        shade = r.uniform(-.75, .75, parts[k] + 1)
        tone[m] += shade[cell][m]
        frac = (((ang + turn_) % (2 * math.pi)) / (2 * math.pi) * parts[k]) % 1
        width = 1.1 / np.maximum(d, 1) * parts[k] / (2 * math.pi)
        if parts[k] > 1:
            joint |= m & (frac < width)
        if k:
            joint |= np.abs(d - rings[k]) < .75
    t = np.clip(np.round(tone + .28 * fine), 2, 5).astype(int)
    a[out] = P[t][out]
    a[out & joint] = FLOOR[1]
    lit = np.roll(np.roll(joint, 1, 0), 1, 1) & ~joint & out
    a[lit] = P[np.clip(t + 1, 2, 5)][lit]
    a[out & (d + 1.3 * wob > R - 1.6)] = FLOOR[0]
    a[out & (d + 1.3 * wob <= R - 1.6) & (d + 1.3 * wob > R - 3.4) & (Y < 40)] = FLOOR[5]
    # círculo gravado, com as runas e uma estrela de oito pontas
    GLOW = [rgb(h) for h in ('4c3f78', '7358b0', 'a184e0')]
    for q, w_ in ((88, .8), (101, .8)):
        a[out & (np.abs(d - q) < w_)] = GLOW[1]
    for s in range(2):
        for k in range(4):
            b = k * math.pi / 2 + s * math.pi / 4
            p1 = np.array([math.cos(b), math.sin(b)]) * 87
            p2 = np.array([math.cos(b + math.pi / 2), math.sin(b + math.pi / 2)]) * 87
            for u in np.linspace(0, 1, 260):
                x, y = p1 + (p2 - p1) * u
                a[int(round(y + c)), int(round(x + c))] = GLOW[s]
    GLYPH = [['101', '111', '010', '010'], ['110', '011', '110', '100'], ['010', '111', '101', '010'], ['100', '111', '001', '011'],
             ['111', '010', '010', '111'], ['011', '110', '011', '001']]
    for k in range(20):
        b = k * 2 * math.pi / 20 + .08
        gx, gy = int(math.cos(b) * 94.5 + c), int(math.sin(b) * 94.5 + c)
        for j, row in enumerate(GLYPH[k % 6]):
            for i, ch in enumerate(row):
                if ch == '1':
                    a[gy - 2 + j, gx - 1 + i] = GLOW[2]
    m = (d < 14) & (d > 12.4)
    a[m] = GLOW[1]
    a[d < 3.2] = GLOW[2]
    # pedaços faltando e mato nas frestas
    for _ in range(9):
        b = r.uniform(0, 6.28)
        x, y, q = math.cos(b) * R, math.sin(b) * R, r.uniform(4, 11)
        gone = np.hypot(X - x, Y - y) + 1.2 * wob < q
        rim = (np.hypot(X - x, Y - y) + 1.2 * wob < q + 1.6) & ~gone & out
        a[rim] = FLOOR[0]
        a[gone] = 0
    grow = (joint | (d > R - 7)) & out & (wob > .85) & (a[..., 3] > 0)
    a[grow] = np.array(MOSS, np.uint8)[np.clip(np.round(1.6 + .8 * fine), 0, 3).astype(int)][grow]
    return a


def sidewalk(size=236):
    """Calçada redonda em volta da fonte: pedra clara e rente ao chão, só visual."""
    r = np.random.default_rng(21)
    c = (size - 1) / 2
    X, Y = np.meshgrid(np.arange(size) - c, np.arange(size) - c)
    d, ang = np.hypot(X, Y), np.arctan2(Y, X) + math.pi
    wob = gaussian_filter(r.standard_normal((size, size)), 4)
    wob = wob / wob.std()
    fine = r.standard_normal((size, size))
    P = np.array([rgb(h) for h in ('6f7a66', '8f9380', 'a3a48f', 'b1b19b', 'bfbea8')], np.uint8)
    a = np.zeros((size, size, 4), np.uint8)
    rings, parts = [54, 72, 90, 109], [22, 28, 34]
    tone, joint = np.full((size, size), 2.6), np.zeros((size, size), bool)
    for k in range(3):
        m = (d >= rings[k]) & (d < rings[k + 1] + (4 if k == 2 else 0))
        f = (ang + k * .13) % (2 * math.pi) / (2 * math.pi) * parts[k]
        tone[m] += r.uniform(-.8, .8, parts[k] + 1)[np.floor(f).astype(int)][m]
        joint |= m & (f % 1 < 1.1 / np.maximum(d, 1) * parts[k] / (2 * math.pi))
        if k:
            joint |= np.abs(d - rings[k]) < .7
    m = (d >= rings[0]) & (d + 1.2 * wob < rings[3])
    a[m] = P[np.clip(np.round(tone + .22 * fine), 1, 4).astype(int)][m]
    a[m & joint] = P[0]
    a[m & (d + 1.2 * wob > rings[3] - 1.4)] = P[0]
    grow = m & (joint | (d > rings[3] - 5)) & (wob > .7)
    a[grow] = np.array(MOSS, np.uint8)[np.clip(np.round(1.8 + .7 * fine), 0, 3).astype(int)][grow]
    return a


def strip(name, frames, layer=None):
    Image.fromarray(np.concatenate(frames, 1), 'RGBA').save(os.path.join(OUT, name + '.png'), optimize=True)
    save(os.path.join(HERE, name + '.aseprite'), [(layer or name, frames)], [100] * len(frames))


def tiles(name, draw):
    """16 combinações de vizinhos (colunas) x 4 variações (linhas)."""
    atlas = np.zeros((T * 4, T * 16, 4), np.uint8)
    for v in range(4):
        for mask in range(16):
            atlas[v * T:(v + 1) * T, mask * T:(mask + 1) * T] = draw(mask, v)
    Image.fromarray(atlas, 'RGBA').save(os.path.join(OUT, name + '.png'), optimize=True)
    save(os.path.join(HERE, name + '.aseprite'), [('blocos', [atlas])], [100])


if __name__ == '__main__':
    tiles('ruinas', wall)
    strip('entulho', [rubble(0), drum(0), rubble(2), drum(1)])
    strip('laje', [slab(v) for v in range(4)])
    strip('coluna', [round_stone(32, 11.5, 6, s, 6) for s in (0, 1, 2, 3)])
    strip('tombada', [fallen(0)])
    strip('altar', [altar()])
    strip('calcada', [sidewalk()])
    layers = patio()
    out = Image.fromarray(layers[0][1], 'RGBA')
    for _, l in layers[1:]:
        out.alpha_composite(Image.fromarray(l, 'RGBA'))
    out.convert('RGB').quantize(64, dither=Image.Dither.NONE).save(os.path.join(OUT, 'patio.png'), optimize=True)
    save(os.path.join(HERE, 'patio.aseprite'), [(n, [l]) for n, l in layers], [100])
