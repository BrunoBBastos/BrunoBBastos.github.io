"""Personagens vistos de cima, olhando para a direita. Gera ../*.png (tiras de quadros) e os .aseprite."""
import math, os
import numpy as np
from PIL import Image
from aseprite import save

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
HERE = os.path.dirname(os.path.abspath(__file__))


def ramp(*hexes):
    return [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,) for h in hexes]


# Do contorno (escuro) ao brilho (claro)
RED = ramp('3b0d1c', '7d1a2b', 'b52a32', 'dc4a3c', 'f5805a')
GOLD = ramp('4a2a10', '9c5f1c', 'd99a2b', 'f7cf55', 'fff2a8')
SKIN = ramp('4a2418', '9a5a3c', 'cf8a5e', 'eeb488', 'ffd9b0')
WOOD = ramp('2b160d', '5c3218', '8a5226', 'b87a3c', 'dba860')
LEATHER = ramp('24140f', '4a2c1e', '6e4630', '916244', 'b38562')
BONE = ramp('2a2433', '8a7f86', 'c4b9ac', 'e9e2cd', 'fffdf0')
STEEL = ramp('1d2233', '4a566e', '7e8da3', 'b4c3d0', 'eef6fa')
RUST = ramp('2a1512', '5e2c22', '8f4630', 'b86a42', 'd99a62')
VIOLET = ramp('1a1030', '35205c', '53348a', '7650b5', 'a27fda')
NIGHT = ramp('0c0a1a', '1e1838', '322a58', '4a3f7c', '6b5da3')
CYAN = ramp('0b3a4a', '1590a0', '38d6cf', '9cf7e4', 'f2fffb')


class Layer:
    def __init__(self, w, h=None):
        h = h or w
        self.a = np.zeros((h, w, 4), np.uint8)
        self.c = (w - 1) / 2, (h - 1) / 2
        self.X, self.Y = np.meshgrid(np.arange(w) - self.c[0], np.arange(h) - self.c[1])

    def paint(self, mask, tone, colors, outline=True):
        """tone: 0..1 por pixel; o contorno usa a cor mais escura da própria peça."""
        if outline:
            p = np.pad(mask, 1)
            inner = p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
            edge = mask & ~inner
        else:
            edge = np.zeros_like(mask)
        n = len(colors) - 1
        idx = 1 + np.clip((tone * n).astype(int), 0, n - 1)
        pal = np.array(colors, np.uint8)
        self.a[mask] = pal[idx][mask]
        self.a[edge] = pal[0]
        return self

    def dome(self, x, y, rx, ry, colors, rot=0, gain=1.0, off=(0, 0), outline=True):
        """Elipse abaulada iluminada de cima (assim a luz continua certa quando o jogo gira o sprite)."""
        c, s = math.cos(rot), math.sin(rot)
        dx, dy = self.X - x, self.Y - y
        u, v = (dx * c + dy * s) / rx, (-dx * s + dy * c) / ry
        mask = u * u + v * v <= 1
        uu, vv = u - off[0], v - off[1]
        z = np.sqrt(np.clip(1 - (uu * uu + vv * vv), 0, 1))
        return self.paint(mask, np.clip(z ** 1.6 * gain, 0, .999), colors, outline)

    def limb(self, x1, y1, x2, y2, r, colors, outline=True, gain=1.0):
        dx, dy = x2 - x1, y2 - y1
        L = dx * dx + dy * dy or 1
        t = np.clip(((self.X - x1) * dx + (self.Y - y1) * dy) / L, 0, 1)
        d = np.hypot(self.X - x1 - t * dx, self.Y - y1 - t * dy) / r
        return self.paint(d <= 1, np.clip((1 - d * d) * gain, 0, .999), colors, outline)

    def poly(self, pts, colors, tone=.5, outline=True):
        inside = np.zeros(self.X.shape, bool)
        n = len(pts)
        for i in range(n):
            (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
            if y1 == y2:
                continue
            cross = ((y1 > self.Y) != (y2 > self.Y)) & (self.X < (x2 - x1) * (self.Y - y1) / (y2 - y1) + x1)
            inside ^= cross
        t = tone(self.X, self.Y) if callable(tone) else np.full(self.X.shape, tone)
        return self.paint(inside, np.clip(t, 0, .999), colors, outline)

    def dot(self, pts, color):
        for x, y in pts:
            i, j = int(round(y + self.c[1])), int(round(x + self.c[0]))
            if 0 <= i < self.a.shape[0] and 0 <= j < self.a.shape[1]:
                self.a[i, j] = color
        return self

    def line(self, x1, y1, x2, y2, color):
        n = int(max(abs(x2 - x1), abs(y2 - y1))) + 1
        return self.dot([(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n) for i in range(n + 1)], color)


def flat(layers):
    out = Image.fromarray(layers[0].a, 'RGBA')
    for l in layers[1:]:
        out.alpha_composite(Image.fromarray(l.a, 'RGBA'))
    return np.array(out)


def bow(l, x, h, bend, colors, pull=0.0, arrow=None, tip=STEEL):
    """Arco em pé na frente do corpo; pull recua a corda."""
    ys = np.linspace(-h, h, 40)
    pts = [(x + bend * (1 - (y / h) ** 2), y) for y in ys]
    string = ramp('f3ead2')[0]
    hand = x - 1 - pull
    l.line(x - .5, -h, hand, 0, string).line(x - .5, h, hand, 0, string)
    for (px, py) in pts:
        l.dot([(px, py), (px + 1, py)], colors[0])
    for (px, py) in pts[1:-1]:
        l.dot([(px, py)], colors[3] if abs(py) < h * .6 else colors[2])
    if arrow:
        l.line(hand, 0, x + bend + 3, 0, WOOD[4])
        l.dot([(hand, -1), (hand, 1), (hand + 1, -1), (hand + 1, 1)], arrow)
        l.dot([(x + bend + 3, 0), (x + bend + 4, 0), (x + bend + 3, -1), (x + bend + 3, 1)], tip[3])
        l.dot([(x + bend + 5, 0)], tip[4])
    return hand


def feet(size, colors, step, y=4.2, reach=5):
    l = Layer(size)
    l.dome(step * reach, -y, 3.6, 2.5, colors)
    l.dome(-step * reach, y, 3.6, 2.5, colors)
    return l


def player(step, pull=None):
    S = 36
    sway = step * .8
    cape = Layer(S)
    cape.poly([(1, -8), (-6, -8.5), (-13, -6 + sway * 2), (-11.5, -2 + sway), (-14.5, 1 + sway * 1.5), (-11.5, 4 + sway),
               (-13, 7 + sway * 2), (-6, 8.5), (1, 8)], RED,
              lambda X, Y: .30 + .16 * np.sin(Y * 1.15 + sway) + .02 * X)
    body = Layer(S)
    body.dome(-1, 0, 5.4, 9, LEATHER)
    body.dome(-1, -7, 3.6, 3.2, GOLD, gain=.8).dome(-1, 7, 3.6, 3.2, GOLD, gain=.8)
    arms = Layer(S)
    weapon = Layer(S)
    if pull is None:
        bow(weapon, 9, 11, 3, WOOD)
        arms.limb(1, -7, 10, -2, 2, LEATHER).dome(11, -1, 2.3, 2.3, SKIN)
        arms.limb(1, 7, 6, 6, 2, LEATHER).dome(7, 5.5, 2.2, 2.2, SKIN)
    else:
        hand = bow(weapon, 9 - pull * .15, 11 - pull * .25, 3 + pull * .2, WOOD, pull, RED[3])
        arms.limb(1, -7, 10, -2, 2, LEATHER).dome(11.5, -1.5, 2.2, 2.2, SKIN)
        arms.limb(0, 7, hand, 2.5, 2, LEATHER).dome(hand, 1.5, 2.2, 2.2, SKIN)
    head = Layer(S)
    head.poly([(-1, -5), (-9, -2.5), (-11.5, 0), (-9, 2.5), (-1, 5)], RED, .42)
    head.dome(1.2, 0, 6, 6, RED, gain=1.05, off=(-.1, 0))
    head.dome(4.6, 0, 2.3, 3.6, SKIN, gain=.9)
    head.dot([(6, -2), (6, 2)], RED[0])
    head.line(1, -4, 1, 4, RED[4]).line(-6, 0, 0, 0, RED[2])
    q = Layer(S)
    q.limb(-8, -7.5, -2, -4.5, 1.9, WOOD)
    q.dot([(-9, -8), (-10, -7), (-9, -9), (-10, -9)], BONE[4])
    return [('pes', feet(S, LEATHER, step)), ('capa', cape), ('corpo', body), ('aljava', q), ('arco', weapon),
            ('bracos', arms), ('cabeca', head)]


def skull(l, x=1.5, r=5.6):
    l.dome(x, 0, r, r * .95, BONE, gain=1.1)
    l.dome(x + r - 1.2, 0, 2.2, 3.1, BONE, gain=.95)
    l.dot([(x + 3, -2), (x + 4, -2), (x + 3, -3), (x + 3, 2), (x + 4, 2), (x + 3, 3)], BONE[0])
    l.dot([(x + 4, -2), (x + 4, 2)], (255, 84, 60, 255))
    l.dot([(x + 6, -1), (x + 6, 1)], BONE[1])
    return l


def ribs(S, colors=BONE):
    b = Layer(S)
    b.dome(-1.5, 0, 4.6, 8.2, NIGHT, gain=.7)
    for y in (-6, -3.5, 3.5, 6):
        b.limb(-4.5, y, 1.5, y, .9, colors, outline=False, gain=.8)
    b.limb(-1.5, -7, -1.5, 7, 1.0, colors, outline=False, gain=.75)
    return b


def soldier(step):
    S = 36
    body = ribs(S)
    body.dome(-1, -8, 3, 2.8, STEEL).dome(-1, 8, 3, 2.8, STEEL)
    a = step * 1.6
    sword = Layer(S)
    sx, sy = 8 + a, 7.5
    sword.poly([(sx, sy - 2.2), (sx + 6, sy - 3.6), (sx + 10.5, sy - 3.4), (sx + 7.5, sy + .6), (sx, sy + 2)], STEEL,
               lambda X, Y: np.where(Y < sy - .8, .95, .55))
    sword.limb(sx, sy - 3, sx, sy + 3, 1.1, GOLD)
    arms = Layer(S)
    arms.limb(0, 8, sx - 2, sy, 1.5, BONE).dome(sx - 1.5, sy, 1.9, 1.9, BONE)
    arms.limb(0, -8, 5 - a, -7.5, 1.5, BONE)
    shield = Layer(S)
    shield.dome(7 - a, -6.5, 3, 5.6, RUST, rot=-.25, gain=.95)
    shield.dome(7.4 - a, -6.5, 1.5, 1.9, STEEL)
    head = skull(Layer(S))
    helm = Layer(S)
    helm.poly([(-5.5, -4), (-3, -6.3), (1.5, -6), (2.2, -2), (2.2, 2), (1.5, 6), (-3, 6.3), (-5.5, 4)], STEEL,
              lambda X, Y: .92 - .085 * np.abs(Y) - .05 * np.abs(X + 1))
    helm.limb(-7, 0, 2.5, 0, 2, RED, gain=1)
    return [('pes', feet(S, BONE, step)), ('corpo', body), ('espada', sword), ('bracos', arms), ('escudo', shield),
            ('cabeca', head), ('elmo', helm)]


def archer(step, pull=None):
    S = 36
    sway = step * .8
    cape = Layer(S)
    cape.poly([(0, -7.5), (-6, -8), (-12, -5 + sway * 2), (-10.5, -1 + sway), (-13, 3 + sway), (-10, 6 + sway * 2), (-6, 8), (0, 7.5)],
              VIOLET, lambda X, Y: .32 + .15 * np.sin(Y * 1.2 + sway))
    body = ribs(S)
    weapon, arms = Layer(S), Layer(S)
    if pull is None:
        bow(weapon, 8, 11, 3, RUST)
        arms.limb(0, -7, 9, -2, 1.5, BONE).dome(10, -1, 1.9, 1.9, BONE)
        arms.limb(0, 7, 6, 6, 1.5, BONE).dome(6.5, 5.5, 1.8, 1.8, BONE)
    else:
        hand = bow(weapon, 8 - pull * .15, 11 - pull * .25, 3 + pull * .2, RUST, pull, VIOLET[4], tip=RED)
        arms.limb(0, -7, 9, -2, 1.5, BONE).dome(10.5, -1.5, 1.9, 1.9, BONE)
        arms.limb(0, 7, hand, 2.5, 1.5, BONE).dome(hand, 1.5, 1.9, 1.9, BONE)
    head = skull(Layer(S))
    hood = Layer(S)
    hood.poly([(-10, 0), (-6, -4.5), (-1, -6.6), (3, -6), (2, -3), (1.4, 0), (2, 3), (3, 6), (-1, 6.6), (-6, 4.5)], VIOLET,
              lambda X, Y: .86 - .10 * np.abs(Y) - .045 * np.abs(X + 1))
    return [('pes', feet(S, BONE, step)), ('capa', cape), ('corpo', body), ('arco', weapon), ('bracos', arms),
            ('cabeca', head), ('capuz', hood)]


def mage(step, glow=None):
    S = 48
    sway = step * 1.0
    robe = Layer(S)
    pts = []
    for i in range(22):
        a = math.pi * (.42 + 1.16 * i / 21)
        r = 17.5 + (1.8 if i % 2 else -1.2) + sway * math.sin(i * .9)
        pts.append((math.cos(a) * r - 1, math.sin(a) * r * .86))
    robe.poly([(5, 11)] + pts + [(5, -11)], NIGHT,
              lambda X, Y: .40 + .22 * np.sin(np.arctan2(Y, X) * 11 + sway) - .012 * np.hypot(X, Y))
    body = Layer(S)
    body.dome(-1, 0, 8, 12.5, VIOLET, gain=.95)
    body.dome(-1, -10.5, 5, 4.4, NIGHT, gain=1).dome(-1, 10.5, 5, 4.4, NIGHT, gain=1)
    for y in (-10.5, 10.5):
        s = 1 if y > 0 else -1
        body.poly([(-3, y), (-2, y + s * 7), (1, y)], BONE, .6)
    body.limb(-8, -6, 4, -9, .9, GOLD, outline=False).limb(-8, 6, 4, 9, .9, GOLD, outline=False)
    arms = Layer(S)
    k = 0 if glow is None else 2
    arms.limb(0, -10, 11 + k, -6 + k, 2.8, VIOLET).dome(13 + k, -5 + k, 2.4, 2.4, BONE)
    arms.limb(0, 10, 11 + k, 6 - k, 2.8, VIOLET).dome(13 + k, 5 - k, 2.4, 2.4, BONE)
    head = Layer(S)
    for s in (-1, 1):
        head.poly([(-1, s * 5), (1, s * 9), (6, s * 11.5), (11, s * 10), (6.5, s * 9), (4, s * 6.5), (4, s * 4)], BONE,
                  lambda X, Y: .95 - .05 * np.abs(X - 3))
    head.dome(2, 0, 7.4, 7, NIGHT, gain=1.05)
    head.dome(5.5, 0, 4.6, 4.8, BONE, gain=1.0)
    head.dome(9.2, 0, 2.4, 2.8, BONE, gain=.9)
    head.dot([(6, -2), (7, -2), (7, -3), (6, 2), (7, 2), (7, 3), (6, -3), (6, 3)], CYAN[0])
    head.dot([(7, -2), (7, 2)], CYAN[3])
    head.poly([(-4, -2), (0, -3.5), (1.5, 0), (0, 3.5), (-4, 2)], GOLD, .6)
    orb = Layer(S)
    if glow:
        r = glow
        aura = np.hypot(orb.X - 18, orb.Y)
        orb.a[aura <= r + 2] = CYAN[2][:3] + (90,)
        orb.dome(18, 0, r, r, CYAN, gain=1.15, outline=False)
    return [('manto', robe), ('corpo', body), ('bracos', arms), ('cabeca', head), ('magia', orb)]


TEAL = ramp('0d2a33', '17505a', '23808a', '3fb3ae', '8fe3d0')
HORSE = ramp('140f16', '2c222b', '46363f', '644e52', '8a6f6b')
BLUE = ramp('123055', '2563b0', '4a9be8', '9ad4ff', 'f0fbff')


def lancer(step, thrust=None):
    """thrust: None andando, -1 recuando a lança, 1 estocando."""
    W, H = 96, 36
    sway = step * .8
    f = Layer(W, H)
    f.dome(step * 5, -4.2, 3.6, 2.5, BONE).dome(-step * 5, 4.2, 3.6, 2.5, BONE)
    cape = Layer(W, H)
    cape.poly([(1, -7), (-6, -7.5), (-11, -4 + sway * 2), (-9.5, sway), (-11, 4 + sway * 2), (-6, 7.5), (1, 7)], TEAL,
              lambda X, Y: .34 + .15 * np.sin(Y * 1.3 + sway))
    body = Layer(W, H)
    body.dome(-1, 0, 4.8, 8.4, TEAL, gain=.95)
    body.dome(-1, -7.6, 3, 2.8, RUST).dome(-1, 7.6, 3, 2.8, RUST)
    k = {None: 0, -1: -8, 1: 15}[thrust]
    spear = Layer(W, H)
    y = 5.5 if thrust is None else 3.5
    spear.limb(-17 + k, y, 21 + k, y, 1.3, WOOD)
    spear.line(-16 + k, y - .5, 20 + k, y - .5, WOOD[4])
    spear.poly([(20 + k, y - 3), (29.5 + k, y), (20 + k, y + 3), (22 + k, y)], STEEL, lambda X, Y: np.where(Y < y, .95, .5))
    spear.limb(19 + k, y - 2, 19 + k, y + 2, 1, RED, outline=False)
    arms = Layer(W, H)
    a = max(min(k, 6), -6)
    arms.limb(0, 7.5, 3 + a, y + .5, 1.6, BONE).dome(3 + a, y, 1.9, 1.9, BONE)
    arms.limb(0, -7.5, 10 + a, y - 1, 1.6, BONE).dome(10 + a, y, 1.9, 1.9, BONE)
    head = skull(Layer(W, H), 2.2, 5)
    hat = Layer(W, H)
    hat.dome(-.5, 0, 6.6, 7.4, STEEL, gain=.72)
    hat.dome(-.8, 0, 3.6, 4, STEEL, gain=1.15)
    hat.limb(-6, 0, -3.5, 0, 1.4, TEAL, gain=1.2)
    return [('pes', f), ('capa', cape), ('corpo', body), ('lanca', spear), ('bracos', arms), ('cabeca', head), ('chapeu', hat)]


def knight(step, mode='andar'):
    """Cavaleiro montado. mode: andar, preparar, investir, tonto ou leque (a lança é desenhada à parte)."""
    W, H = 92, 52
    f = Layer(W, H)
    reach = 7 if mode == 'investir' else 4
    for x, y, s in ((13, -6.5, 1), (13, 6.5, -1), (-14, -6.5, -1), (-14, 6.5, 1)):
        f.dome(x + s * step * reach, y, 4.2, 2.6, HORSE)
    tail = Layer(W, H)
    t = step * 2.5
    tail.limb(-20, 0, -28, t, 2.6, HORSE).limb(-27, t, -34, t * 2, 1.8, HORSE)
    horse = Layer(W, H)
    horse.dome(0, 0, 22, 9.4, HORSE)
    horse.limb(15, 0, 27, 0, 5.2, HORSE)
    horse.dome(31, 0, 7.5, 4.2, HORSE)
    horse.dot([(27, -4), (28, -5), (27, 4), (28, 5)], HORSE[3])
    cloth = Layer(W, H)
    cloth.poly([(12, -9.5), (4, -11), (-8, -11.5), (-18, -10), (-21, -5), (-20, 0), (-21, 5), (-18, 10), (-8, 11.5), (4, 11), (12, 9.5),
                (15, 4), (15, -4)], RED, lambda X, Y: .52 - .035 * np.abs(Y) + .10 * np.sin(X * .7))
    for s in (-1, 1):
        for a, b in (((11, 8), (4, 9.4)), ((4, 9.4), (-8, 9.9)), ((-8, 9.9), (-17, 8.6))):
            cloth.line(a[0], s * a[1], b[0], s * b[1], GOLD[3])
    face = Layer(W, H)
    face.dome(29, 0, 5.2, 3.4, STEEL, gain=.95)
    face.dot([(32, -2), (32, 2)], (255, 84, 60, 255) if mode in ('preparar', 'investir', 'leque') else STEEL[0])
    face.limb(16, 0, 25, 0, 1.5, ramp('3b0d1c', '7d1a2b', 'b52a32', 'dc4a3c', 'f5805a'))
    lance = Layer(W, H)
    x0, x1, y0, y1 = {'andar': (-16, 27, 12, 9), 'preparar': (-22, 21, 9.5, 8), 'investir': (-8, 37, 9, 6), 'tonto': (-12, 22, 9, 19), 'leque': (4, 4, 6, 6)}[mode]
    if mode != 'leque':
        lance.limb(x0, y0, x1, y1, 1.9, BONE, gain=.8)
    d = math.atan2(y1 - y0, x1 - x0)
    c, sn = math.cos(d), math.sin(d)
    p = lambda u, v: (x1 + u * c - v * sn, y1 + u * sn + v * c)
    if mode != 'leque':
        lance.poly([p(-1, -2.6), p(8, 0), p(-1, 2.6)], STEEL, .8)
    gx, gy = x0 + (x1 - x0) * .48, y0 + (y1 - y0) * .48
    if mode != 'leque':
        lance.dome(gx, gy, 2.6, 4.4, GOLD, rot=d)
    rider = Layer(W, H)
    rider.dome(-3, 0, 6.4, 10.4, STEEL, gain=.95)
    rider.dome(-3, -9, 4.2, 3.9, STEEL).dome(-3, 9, 4.2, 3.9, STEEL)
    rider.limb(-2, 9, gx - 2, gy, 2.2, STEEL).dome(gx - 1.5, gy, 2.2, 2.2, STEEL)
    rider.limb(-2, -9, 8, -3, 2.2, STEEL).dome(9, -2, 2.1, 2.1, STEEL)
    head = Layer(W, H)
    hx = {'investir': 2, 'tonto': -3}.get(mode, 0)
    head.limb(hx - 13, step * 1.5, hx - 3, 0, 2.6, RED, gain=1.1)
    head.dome(hx, 0, 6.2, 5.8, STEEL, gain=1.1)
    head.limb(hx + 3.6, -3.2, hx + 3.6, 3.2, 1.1, NIGHT, outline=False, gain=.2)
    head.line(hx - 4, 0, hx + 5, 0, GOLD[3])
    if mode in ('preparar', 'investir', 'leque'):
        head.dot([(hx + 4, -2), (hx + 4, 2)], (255, 84, 60, 255))
    return [('patas', f), ('rabo', tail), ('cavalo', horse), ('manto', cloth), ('mascara', face), ('lanca', lance),
            ('cavaleiro', rider), ('elmo', head)]


def lance_alone():
    """A lança do cavaleiro sozinha, para o golpe em leque. A ponta fica na borda direita."""
    l = Layer(80, 13)
    l.limb(-37, 0, 30, 0, 2.1, BONE, gain=.85)
    l.poly([(28, -3.6), (39.5, 0), (28, 3.6)], STEEL, lambda X, Y: np.where(Y < 0, .95, .55))
    l.dome(-22, 0, 3, 5.6, GOLD)
    l.limb(26, -2.4, 26, 2.4, 1, RED, outline=False)
    return l


def shield_ring(k):
    l = Layer(48)
    d, a = np.hypot(l.X, l.Y), np.arctan2(l.Y, l.X)
    l.a[d < 21] = BLUE[2][:3] + (38,)
    ring = (d >= 19.2) & (d < 21.6)
    l.a[ring] = BLUE[2][:3] + (200,)
    shine = ring & (np.cos(a * 3 - k * math.pi / 6 * 3 * .5) > .55)
    l.a[shine] = BLUE[3]
    l.a[ring & (np.cos(a * 3 - k * math.pi / 6 * 3 * .5) > .93)] = BLUE[4]
    return l


def alert(boss):
    l = Layer(26)
    red = ramp('3d0008', '8f0010', 'c80a14', 'f01a1a', 'ff5040')
    if boss:
        l.dome(0, -1, 10, 9, BONE, gain=1.1).poly([(-5, 5), (5, 5), (4, 11), (-4, 11)], BONE, .6)
        for x in (-4, 4):
            l.dome(x, 0, 2.6, 2.9, red, gain=.9)
        l.dot([(-2, 9), (-2, 10), (0, 9), (0, 10), (2, 9), (2, 10), (0, 4), (0, 5)], BONE[0])
    else:
        l.poly([(0, -11.5), (12, 10), (-12, 10)], red, .55)
        l.a[(np.abs(l.X) < 1.6) & (l.Y > -5) & (l.Y < 4)] = (255, 250, 235, 255)
        l.a[(np.abs(l.X) < 1.6) & (l.Y > 5.2) & (l.Y < 8.2)] = (255, 250, 235, 255)
    return l


def icons():
    a, b, c = Layer(22), Layer(22), Layer(22)
    def mini(l, x, y, rot, shaft, tip, fl):
        cs, sn = math.cos(rot), math.sin(rot)
        q = lambda u, v: (x + u * cs - v * sn, y + u * sn + v * cs)
        l.limb(*q(-8, 0), *q(6, 0), 1.4, shaft)
        l.poly([q(4, -3.4), q(10, 0), q(4, 3.4)], tip, .8)
        l.poly([q(-9.5, -3), q(-6, -3), q(-4, 0), q(-6, 3), q(-9.5, 3), q(-7.5, 0)], fl, .7)
    a.dome(1, 0, 3, 8.5, BONE, gain=.6)
    mini(a, 0, 0, 0, NIGHT, CYAN, VIOLET)
    for r, y in ((-.42, -5.5), (.42, 5.5), (0, 0)):
        mini(b, 0, y, r, WOOD, STEEL, RED)
    c.poly([(-8, -8), (0, -10), (8, -8), (7.5, 1), (4, 7), (0, 10), (-4, 7), (-7.5, 1)], BLUE,
           lambda X, Y: np.where(X < 0, .75, .5) - .02 * Y)
    c.limb(0, -6, 0, 6, 1, GOLD, outline=False).limb(-5, -2, 5, -2, 1, GOLD, outline=False)
    return [a, b, c]


WALK = [0, 1, 0, -1]


def sheet(name, frames, tags, ms):
    names = [n for n, _ in frames[0]]
    flats = [flat([l for _, l in f]) for f in frames]
    Image.fromarray(np.concatenate(flats, 1), 'RGBA').save(os.path.join(OUT, name + '.png'), optimize=True)
    save(os.path.join(HERE, name + '.aseprite'), [(n, [f[i][1].a for f in frames]) for i, n in enumerate(names)], ms, tags)


def simple(name, frames, ms=100):
    flats = [f.a for f in frames]
    Image.fromarray(np.concatenate(flats, 1), 'RGBA').save(os.path.join(OUT, name + '.png'), optimize=True)
    save(os.path.join(HERE, name + '.aseprite'), [(name, flats)], [ms] * len(flats))


def drop(icon):
    """Medalhão que aparece no chão com o desenho da skill."""
    l = Layer(30)
    l.dome(0, 0, 14, 14, GOLD, gain=1.05)
    l.dome(0, 0, 11.6, 11.6, NIGHT, gain=.75)
    big = l.a[4:26, 4:26]
    m = icon.a[..., 3] > 0
    big[m] = icon.a[m]
    return l


def arrow(colors, shaft, glow=None):
    l = Layer(34, 11)
    if glow:
        d = np.hypot((l.X - 11) / 1.6, l.Y)
        l.a[d < 4.6] = glow[2][:3] + (80,)
        l.a[(np.abs(l.Y) < 2) & (l.X < 12) & (l.X > -12)] = glow[2][:3] + (70,)
    l.limb(-14, 0, 10, 0, 1.4, shaft)
    l.line(-13, 0, 10, 0, shaft[4])
    for s in (-1, 1):
        l.poly([(-16.5, s * 3.6), (-12, s * 3.6), (-8.5, s * .8), (-14, s * .8)], colors, .75)
    l.poly([(9, -3.6), (16.5, 0), (9, 3.6), (10.5, 0)], glow or STEEL, lambda X, Y: np.where(Y < 0, .95, .5))
    return l


if __name__ == '__main__':
    sheet('player', [player(s) for s in WALK] + [player(0, p) for p in (3, 6, 9)],
          [('andar', 0, 3), ('puxar', 4, 6)], [110] * 7)
    sheet('soldier', [soldier(s) for s in WALK], [('andar', 0, 3)], [130] * 4)
    sheet('archer', [archer(s) for s in WALK] + [archer(0, p) for p in (3, 8)],
          [('andar', 0, 3), ('mirar', 4, 5)], [130] * 6)
    sheet('boss', [mage(s) for s in WALK] + [mage(0, g) for g in (2.2, 4)],
          [('andar', 0, 3), ('magia', 4, 5)], [150] * 6)
    simple('arrow', [arrow(RED, WOOD)])
    simple('arrowMagic', [arrow(VIOLET, NIGHT, CYAN)])
    simple('arrowEnemy', [arrow(VIOLET, RUST)])
    sheet('lancer', [lancer(s) for s in WALK] + [lancer(0, -1), lancer(0, 1)],
          [('andar', 0, 3), ('estocada', 4, 5)], [130] * 6)
    sheet('knight', [knight(s) for s in WALK] + [knight(0, 'preparar'), knight(1, 'investir'), knight(-1, 'investir'), knight(0, 'tonto'), knight(0, 'leque')],
          [('andar', 0, 3), ('preparar', 4, 4), ('investir', 5, 6), ('tonto', 7, 7), ('leque', 8, 8)], [130] * 9)
    simple('lance', [lance_alone()])
    simple('shield', [shield_ring(k) for k in range(4)])
    simple('alert', [alert(False), alert(True)])
    simple('icons', icons())
    simple('drop', [drop(i) for i in icons()])
