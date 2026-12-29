"""Personagens do jogo, em 16 direções. Cada linha da imagem é uma direção; cada coluna, um quadro."""
import math, os, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image
from r3d import *

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
DIRS = 16

# rampas: sombras puxadas para o azul-violeta, luz puxada para o quente
CRIMSON = ramp('2a0f2b', '561636', '8f1f3a', 'c8323c', 'ea5a44', 'ff9566')
CLOTH = ramp('17162c', '27264a', '3b3c63', '55587d', '777c98', 'a3a7b4')
LEATHER = ramp('1e1424', '3b2230', '61383a', '8a5644', 'b17d57', 'd9ab78')
GOLD = ramp('3a1f2c', '7a4526', 'bd7a2c', 'eab03f', 'ffd975', 'fff4c2')
SKIN = ramp('4a2338', '8a4a48', 'c07a5c', 'e9a67c', 'fccba0', 'ffe6c8')
WOOD = ramp('24142a', '4a2832', '7c4838', 'ad7247', 'd8a466', 'f4d199')
STEEL = ramp('1a1d38', '34405f', '566a86', '8397ab', 'b7c7cf', 'eef7f4')
BONE = ramp('2b2540', '5c5468', '958a8c', 'c9bda8', 'ece3c9', 'fffbea')
RUST = ramp('24142a', '4c2430', '7f4034', 'b3663f', 'd9935a', 'f3c389')
VIOLET = ramp('160f33', '2c1d57', '4a3184', '6f4cb0', '9a78d6', 'c9b0f2')
NIGHT = ramp('0c0b1f', '191735', '29264f', '3d3a6b', '5a578d', '8482b0')
TEAL = ramp('0c1c38', '123a52', '1b6273', '2c9191', '57bfae', 'a4e8cd')
HORSE = ramp('120d1e', '231a2e', '3a2b3d', '56414c', '7a605f', 'a58c80')
CYAN = ramp('1590a0', '2cc9c9', '62ece0', 'd4fff4')
EMBER = ramp('e23a2c', 'ff6a3a', 'ffb35c', 'fff0b8')
STRING = ramp('b9b3a6', 'e6dfcb', 'fffaea')


def arc_bow(c, h, bend, mat, up=(0, 0, 1), fwd=(1, 0, 0), pull=0., r=.95):
    """Arco recurvo em volta de c; devolve as peças e o ponto da corda puxada."""
    c, up, fwd = V(*c), V(*up), V(*fwd)
    ys = np.linspace(-1, 1, 11)
    curve = [c + up * h * y * (1 - .06 * pull) + fwd * (bend * (1 - y * y) - bend + (.9 if abs(y) > .85 else 0) - pull * .22 * y * y) for y in ys]
    parts = [Part(blend(.8, *[cap(curve[i], curve[i + 1], r * (.75 + .5 * (1 - abs(ys[i])))) for i in range(10)]), mat),
             Part(cap(c - up * 2.6, c + up * 2.6, r * 1.5), LEATHER)]
    nock = c - fwd * (bend + pull)
    for tip in (curve[0], curve[-1]):
        parts.append(Part(cap(tip, nock, .42), STRING, line=False))
    return parts, nock


def arrow_parts(tail, d, length, mat, tip, feather):
    tail, d = V(*tail), V(*d)
    head = tail + d * length
    return [Part(cap(tail, head, .55), mat, line=False), Part(cap(head, head + d * 3.4, 1.35, .2), tip),
            Part(cap(tail, tail + d * 3.4, 1.15, .6), feather)]


def legs(phase, mat, boot, run=1., hip=15.5, spread=3.7, stride=5.4, r=2.5):
    out = []
    for s in (-1, 1):
        a = phase + (math.pi if s > 0 else 0)
        fwd = math.sin(a) * stride * run
        up = max(math.cos(a), 0) * 4.2 * run
        foot = V(fwd, s * spread, 1.9 + up)
        out.append(Part(limb((0, s * spread * .8, hip), foot + V(-.4, 0, 2.5), (1.6 * run, 0, .6), r + .5, r, r - .3), mat))
        out.append(Part(blend(1.2, ell(foot + V(1.3, 0, -.1), (3.7, 2.2, 1.9)), cap(foot + V(-.4, 0, 0), foot + V(-.5, 0, 5), 2.35, 2.6)), boot))
    return out


# ---------------------------------------------------------------- player: pernas e tronco separados
def player_legs(k):
    if k == 0:
        return legs(0, CLOTH, LEATHER, run=.18, spread=4)
    return legs((k - 1) / 6 * 2 * math.pi, CLOTH, LEATHER)


def player_body(k):
    """k 0: arco baixo. 1 a 4: puxando a corda."""
    p = []
    lean = .10
    chest = V(.5, 0, 22.5)
    p.append(Part(blend(2, ell(chest, (4.9, 6.6, 7.2), lean), ell((0, 0, 16.4), (4.6, 5.6, 3.6))), LEATHER))
    p.append(Part(cyl((0, 0, 16.6), 5.6, 1.1), GOLD))
    # capa: larga nos ombros, abrindo para trás
    cloak = blend(3.2, ell((-1.6, 0, 26.2), (6.2, 9.2, 4.6), .15), ell((-5.2, 0, 17.5), (3.5, 8.6, 11), .34), ell((-7.4, 0, 9.5), (2.7, 8.8, 7), .5))
    cloak = bump(cloak, lambda P: .75 * np.sin(P[:, 1] * 1.05) * np.clip((24 - P[:, 2]) / 14, 0, 1))
    p.append(Part(cut(cloak, box((6.4, 0, 14), (6, 6.4, 12))), CRIMSON))
    p.append(Part(cap((2.6, -5.6, 27.2), (3.2, 5.6, 27.2), 1.15), GOLD))
    # capuz com o rosto na sombra
    hood = blend(2.2, ell((0, 0, 34.6), (7.3, 7, 7.6)), ell((-5.6, 0, 33.2), (4.4, 4, 4.4)), ell((-8.6, 0, 31), (2.6, 2.3, 2.6)))
    p.append(Part(cut(hood, ell((6.8, 0, 33.4), (4.6, 4.7, 5.3))), CRIMSON))
    p.append(Part(ell((2.6, 0, 33), (4.1, 4.3, 4.8)), SKIN, tint=lambda P: -.16 - .30 * np.clip((P[:, 2] - 33.4) / 3, 0, 1)))
    for s in (-1, 1):
        p.append(Part(ell((6.4, s * 1.9, 33), (.7, .8, 1.15)), NIGHT, line=False))
    # aljava
    p.append(Part(cap((-6.4, -4.4, 20), (-9.2, 4.2, 33), 2.1, 2.5), WOOD))
    for dx, dy in ((0, 0), (1.3, 1.2), (-1.2, 1)):
        p.append(Part(cap((-9.4 + dx, 4.4 + dy, 33.5), (-10.4 + dx, 6 + dy, 37.4), .9), STEEL if dx else GOLD))
    if k == 0:
        bow, _ = arc_bow((9.2, -7.4, 19.5), 13.5, 4.6, WOOD, up=(.42, -.12, .9), fwd=(.9, -.05, -.42))
        p += bow
        p.append(Part(limb((.6, -7, 26.4), (8.4, -7.4, 19.6), (-1.4, -2, -1), 2.4, 2, 1.8), CLOTH))
        p.append(Part(ell((9, -7.4, 19.6), (2, 1.9, 2)), LEATHER))
        p.append(Part(limb((.6, 7, 26.4), (4.6, 8.2, 17), (-1.6, 1.6, 0), 2.4, 2, 1.8), CLOTH))
        p.append(Part(ell((5, 8.2, 16.2), (1.9, 1.8, 1.9)), SKIN))
    else:
        pull = (2.5, 5.5, 8.5, 10.5)[k - 1]
        bow, nock = arc_bow((14, -1.6, 27), 15, 4.8, WOOD, up=(0, -.16, .98), pull=pull)
        p += bow + arrow_parts(nock, (1, 0, 0), 20.5, WOOD, STEEL, CRIMSON)
        p.append(Part(limb((1, -7, 27), (13, -1.8, 27), (0, -1.6, -1), 2.4, 2, 1.8), CLOTH))
        p.append(Part(ell((13.6, -1.7, 27), (1.9, 1.9, 2.1)), LEATHER))
        hand = nock + V(-.6, .6, 0)
        p.append(Part(limb((-.4, 7, 27), hand, (-3, 3.6, .6), 2.4, 2, 1.8), CLOTH))
        p.append(Part(ell(hand, (1.9, 1.8, 1.9)), SKIN))
    return p


# ---------------------------------------------------------------- esqueletos
def skull(c, eye=EMBER, jaw=True):
    c = V(*c)
    head = blend(1.6, ell(c, (5.9, 5.5, 5.7)), ell(c + V(2.6, 0, -3.6), (3.2, 3.3, 2.6)))
    p = [Part(head, BONE, tint=lambda P: -.22 * (np.abs(P[:, 2] - (c[2] - 4.4)) < .45) * (P[:, 0] > c[0] + 3))]
    for s_ in (-1, 1):
        p.append(Part(ell(c + V(4.3, s_ * 2.4, .1), (1.9, 1.75, 1.9)), NIGHT, line=False))
        p.append(Part(ell(c + V(5.5, s_ * 2.4, .3), (1.15, 1.1, 1.2)), eye, glow=True, line=False))
    return p


def ribs(c, w=4.6, h=6, lean=.1):
    c = V(*c)
    body = bump(ell(c, (3.7, w, h), lean), lambda P: .75 * (np.sin(P[:, 2] * 2.1) > .15))
    return Part(body, BONE)


def bone_legs(phase, run=1., boot=None, stride=5.8):
    return legs(phase, BONE, boot or BONE, run=run, spread=3.4, stride=stride, r=1.35)


def rag(c, h, w, mat, flare=1.25):
    """Saia de trapo."""
    c = V(*c)
    d = cyl(c, w * flare, h, rnd=.8, r2=w * .8)
    return Part(cut(bump(d, lambda P: .8 * np.sin(np.arctan2(P[:, 1], P[:, 0]) * 7), .6),
                    lambda P: (P[:, 2] - (c[2] - h + 2 + 1.7 * np.sin(np.arctan2(P[:, 1], P[:, 0]) * 5 + 1)))), mat)


def soldier(k):
    ph = k / 6 * 2 * math.pi
    sw = math.sin(ph)
    b = abs(math.cos(ph)) * .8
    p = bone_legs(ph) + [rag((0, 0, 14.4 + b), 3.8, 4.9, RUST), ribs((.6, 0, 22 + b))]
    p.append(Part(cap((-1, -6.2, 26 + b), (-1, 6.2, 26 + b), 1.9), STEEL))
    p += skull((2.6, 0, 33.2 + b))
    # elmo aberto e amassado, com crista
    helm = cut(ell((.6, 0, 35.4 + b), (6.9, 6.5, 6.1)), box((9.4, 0, 30.8 + b), (8, 9, 5.6)))
    p.append(Part(helm, RUST))
    p.append(Part(cut(cyl((.6, 0, 32 + b), 6.9, .8), box((9, 0, 32 + b), (8, 9, 4))), STEEL))
    p.append(Part(cyl((1, 0, 36.8 + b), 6.9, .7), STEEL))
    p.append(Part(blend(1, cap((4.5, 0, 41.2 + b), (-2.5, 0, 42.6 + b), 1.3), cap((-2.5, 0, 42.6 + b), (-7, 0, 38 + b), 1.4, .8)), CRIMSON))
    # escudo redondo na esquerda, espada na direita
    sh = V(6.4 - sw * 1.2, -7.6, 20.5 + b)
    p.append(Part(limb((0, -6, 26 + b), sh, (-1.5, -1, -1), 1.4, 1.2, 1.2), BONE))
    p.append(Part(cyl(sh + V(1.4, -.4, 0), 6, .9, (.93, -.36, 0)), WOOD, tint=lambda P: -.12 * (np.sin(P[:, 1] * 2.2) > .7)))
    p.append(Part(cut(cyl(sh + V(1.4, -.4, 0), 6.7, 1.1, (.93, -.36, 0)), cyl(sh + V(1.4, -.4, 0), 5.4, 3, (.93, -.36, 0))), STEEL))
    p.append(Part(ell(sh + V(2.6, -.8, 0), (1.7, 1.7, 1.7)), STEEL))
    h = V(6 + sw * 2, 7.4, 19 + b)
    p.append(Part(limb((0, 6, 26 + b), h, (-2, 1.4, -1), 1.4, 1.2, 1.2), BONE))
    d = V(.72, .1, .62)
    p.append(Part(cap(h - d * 1.6, h + d * 2, .9), LEATHER))
    p.append(Part(box(h + d * 2.4, (.8, 2.9, .9), d), GOLD))
    p.append(Part(both(box(h + d * 10, (8, 1.55, .7), d, rnd=.3), cap(h, h + d * 17.5, 2.6, .5)), STEEL))
    return p


def archer(k):
    walk = k < 6
    ph = k / 6 * 2 * math.pi if walk else 0
    b = abs(math.cos(ph)) * .8 if walk else 0
    p = bone_legs(ph, 1 if walk else .25) + [rag((0, 0, 14 + b), 4.4, 5, TEAL), ribs((.4, 0, 22 + b))]
    p += skull((2.8, 0, 32.8 + b), CYAN)
    hood = blend(2.2, ell((0, 0, 34.4 + b), (7, 6.8, 7.2)), ell((-5.4, 0, 33.5 + b), (4, 3.6, 4)), ell((-8.4, 0, 31 + b), (2.4, 2, 2.4)))
    p.append(Part(cut(hood, ell((8, 0, 32.4 + b), (6.4, 5.4, 6.6))), TEAL))
    p.append(Part(cut(blend(2, ell((-1, 0, 27 + b), (6, 8, 3.8)), ell((-4.4, 0, 21 + b), (2.6, 6.6, 7), .3)), box((6, 0, 19 + b), (5.4, 5.4, 6))), TEAL))
    p.append(Part(cap((-5.2, 4, 19 + b), (-7.6, -3.6, 31 + b), 1.9, 2.2), LEATHER))
    for dx in (-1, 1):
        p.append(Part(cap((-7.7 + dx, -3.8, 31 + b), (-8.6 + dx, -5.4, 35.4 + b), .8), BONE))
    if walk:
        bow, _ = arc_bow((7.4, -7.2, 19.5 + b), 12.5, 4.4, RUST, up=(.4, -.1, .9), fwd=(.9, 0, -.4))
        p += bow
        p.append(Part(limb((0, -6, 26 + b), (6.8, -7.2, 19.6 + b), (-1.4, -1.4, -1), 1.4, 1.2, 1.2), BONE))
        p.append(Part(limb((0, 6, 26 + b), (3.4 + math.sin(ph) * 3, 7.4, 17.5 + b), (-1.6, 1.4, 0), 1.4, 1.2, 1.3), BONE))
    else:
        pull = (1.5, 8.5)[k - 6]
        bow, nock = arc_bow((12.6, -1.4, 26.4), 14, 4.6, RUST, up=(0, -.16, .98), pull=pull)
        p += bow + arrow_parts(nock, (1, 0, 0), 18, BONE, CYAN if k == 7 else STEEL, TEAL)
        p.append(Part(limb((.6, -6, 26), (12, -1.6, 26.4), (0, -1.6, -1), 1.4, 1.2, 1.3), BONE))
        p.append(Part(limb((-.4, 6, 26), nock + V(-.4, .5, 0), (-2.6, 3.4, .6), 1.4, 1.2, 1.3), BONE))
    return p


def spear(h, d, back, front, tip=STEEL, shaft=WOOD, tassel=VIOLET, r=.95):
    h, d = V(*h), V(*d) / np.linalg.norm(d)
    e = h + d * front
    p = [Part(cap(h - d * back, e, r), shaft)]
    blade = blend(.6, cap(e, e + d * 3.4, 1, 2.3), cap(e + d * 3.4, e + d * 10, 2.3, .15))
    p.append(Part(blade, tip))
    if tassel is not None:
        p.append(Part(ell(e - d * 1.6, (1.9, 1.9, 1.9)), tassel))
    return p


def lancer(k):
    walk = k < 6
    ph = k / 6 * 2 * math.pi if walk else 0
    b = abs(math.cos(ph)) * .8 if walk else 0
    low = 0 if walk else -2.2
    if walk:
        p = legs(ph, BONE, STEEL, spread=3.6, stride=5.8, r=1.5)
    else:   # base aberta: um pé na frente, outro atrás
        p = []
        for s_, f in ((-1, 6.4 if k == 6 else 8.4), (1, -6 if k == 6 else -8.6)):
            p.append(Part(limb((0, s_ * 3, 14), (f, s_ * 4, 4), (2, 0, 1), 1.7, 1.5, 1.5), BONE))
            p.append(Part(blend(1.2, ell((f + 1.3, s_ * 4, 1.9), (3.7, 2.2, 1.9)), cap((f - .4, s_ * 4, 2), (f - .5, s_ * 4, 7), 2.2, 2.5)), STEEL))
    z = b + low
    fwd = 0 if walk else (-1.6 if k == 6 else 3.4)
    p.append(rag((fwd * .3, 0, 14.6 + z), 4, 5, VIOLET))
    p.append(ribs((fwd * .7 + .4, 0, 22 + z)))
    p.append(Part(ell((fwd * .7 + .9, 0, 22.6 + z), (4.3, 5.1, 4.6)), STEEL))
    for s_ in (-1, 1):
        p.append(Part(ell((fwd * .7, s_ * 6.6, 26.6 + z), (3.7, 3.2, 3)), STEEL))
    c = V(fwd + 1.8, 0, 33.2 + z)
    p += skull(c, EMBER)
    # elmo fechado com pluma roxa
    p.append(Part(cut(ell(c + V(-.8, 0, 1.4), (6.8, 6.5, 7)), box(c + V(7.4, 0, -1), (5.4, 4.6, 3.6))), STEEL))
    p.append(Part(cap(c + V(5.6, 0, 4), c + V(7, 0, -2), .7), STEEL))
    p.append(Part(blend(1.6, cap(c + V(2, 0, 8.6), c + V(-4.6, 0, 10), 1.6, 2.2), cap(c + V(-4.6, 0, 10), c + V(-11, 0, 3.4), 2.2, 1.3)), VIOLET))
    if walk:
        h = V(5.4, 7.2, 20 + z)
        p += spear(h, (.62, -.04, .78), 14, 20)
        p.append(Part(limb((0, 6.4, 26 + z), h, (-1.6, 1.6, -1), 1.5, 1.3, 1.4), BONE))
        p.append(Part(limb((0, -6.4, 26 + z), (3.4 - math.sin(ph) * 3, -7.4, 18 + z), (-1.6, -1.4, 0), 1.5, 1.3, 1.4), BONE))
    else:
        hz = 19.5 + low
        h = V(-1.5, 5, hz) if k == 6 else V(9, 3.6, hz)
        g = V(8, 1.4, hz) if k == 6 else V(17, 1.2, hz)
        p += spear(h, g - h, 13 if k == 6 else 14, 25 if k == 6 else 25)
        p.append(Part(limb((fwd * .7, 6.4, 26 + z), h, (-3, 2.6, 0), 1.5, 1.3, 1.5), BONE))
        p.append(Part(limb((fwd * .7, -6.4, 26 + z), g, (1, -2.6, -1), 1.5, 1.3, 1.5), BONE))
    return p


# ---------------------------------------------------------------- chefes
def mage(k):
    cast = k >= 4
    t = k / 4 * 2 * math.pi
    f = 0 if cast else math.sin(t) * 1.3      # flutua
    p = []
    robe = blend(3, cyl((0, 0, 16 + f), 9.6, 13, rnd=2, r2=5.4), ell((0, 0, 32 + f), (6.6, 8.8, 7)))
    ang = lambda P: np.arctan2(P[:, 1], P[:, 0])
    robe = bump(robe, lambda P: .95 * np.sin(ang(P) * 9 + (0 if cast else math.sin(t))) * np.clip((28 + f - P[:, 2]) / 18, 0, 1), .6)
    hem = lambda P: (P[:, 2] - (5.6 + f + 2.2 * np.sin(ang(P) * 4 + t)))
    p.append(Part(cut(robe, hem), VIOLET))
    p.append(Part(cut(cyl((0, 0, 14 + f), 8.2, 12, rnd=1, r2=5), lambda P: P[:, 2] - (3 + f + 2 * np.sin(ang(P) * 5 + t + 1))), NIGHT))
    # estola dourada na frente e gola
    p.append(Part(both(box((8, 0, 20 + f), (6, 2.3, 13)), cyl((0, 0, 16 + f), 10.6, 14, rnd=2, r2=6.6)), GOLD, tint=lambda P: -.2 * (np.abs(np.sin(P[:, 2] * .62)) < .28)))
    mantle = blend(2, ell((-.6, 0, 37 + f), (7.4, 11.6, 4.4)), cap((-.6, -10.5, 36.6 + f), (-1, -14.5, 40 + f), 2.6, .5), cap((-.6, 10.5, 36.6 + f), (-1, 14.5, 40 + f), 2.6, .5))
    p.append(Part(mantle, NIGHT))
    p.append(Part(cyl((0, 0, 40 + f), 5.4, .9), GOLD))
    c = V(2.4, 0, 46.2 + f)
    p += skull(c, CYAN)
    p.append(Part(cut(blend(2, ell(c + V(-1.6, 0, 1), (7.4, 7.2, 8)), ell(c + V(-6.4, 0, -1), (4, 4.6, 6))), ell(c + V(6.4, 0, -.6), (6.4, 5.4, 6.6))), NIGHT))
    for s_ in (-1, 1):  # chifres
        a, m, e = c + V(-.6, s_ * 5, 5), c + V(-2.6, s_ * 10.4, 9), c + V(.6, s_ * 11, 16)
        p.append(Part(blend(1.2, cap(a, m, 2.3, 1.8), cap(m, e, 1.8, .3)), BONE))
    p.append(Part(blend(.8, *[cap(c + V(5.6, y, 5.2), c + V(6 - abs(y) * .3, y, 8.4 + (2.4 if y == 0 else 0)), 1, .3) for y in (-3.4, 0, 3.4)]), GOLD))
    # cajado na direita, orbe
    reach = 0 if not cast else (3 if k == 4 else 8)
    h = V(8 + reach, 9.5 - reach * .5, 27 + f + (3 if cast else 0))
    d = V(.05, .03, 1) if not cast else (V(-.1, .1, 1) if k == 4 else V(.42, -.02, .9))
    d = d / np.linalg.norm(d)
    p.append(Part(blend(.7, cap(h - d * (24 if not cast else 20), h + d * 20, 1.15), cap(h + d * 20, h + d * 25 + V(-2.6, 0, 0), 1.3, 1), cap(h + d * 20, h + d * 25 + V(2.8, 0, 0), 1.3, 1)), WOOD))
    orb = h + d * 26
    p.append(Part(ell(orb, (3.5, 3.5, 3.5) if k != 5 else (4.8, 4.8, 4.8)), CYAN, glow=True, line=False))
    p.append(Part(limb((.6, 9, 36 + f), h, (-1, 2.4, -2), 2.8, 3.3, 3.6), VIOLET))
    p.append(Part(ell(h, (1.9, 1.9, 1.9)), BONE))
    if cast:
        q = V(11 if k == 4 else 15, -7, 33 if k == 4 else 31)
    else:
        q = V(5, -11, 25 + f)
    p.append(Part(limb((.6, -9, 36 + f), q - V(2, 0, 0), (-1, -2.4, -1.4), 2.8, 3.3, 3.8), VIOLET))
    p.append(Part(ell(q, (2, 1.9, 2)), BONE))
    if k == 5:
        p.append(Part(ell(q + V(4.6, 0, 1), (2.3, 2.3, 2.3)), CYAN, glow=True, line=False))
    return p


def horse(ph, gait, head=0., rear=0.):
    """ph fase do passo; gait 0 parado, 1 passo, 2 galope. rear empina."""
    p = []
    cr, sr = math.cos(rear), math.sin(rear)

    def B(f, r, u):   # gira em volta das patas de trás
        f0, u0 = f + 15, u - 14
        return (f0 * cr - u0 * sr - 15, r, f0 * sr + u0 * cr + 14)
    lift = 0 if gait < 2 else 2 + 2.2 * math.sin(ph)
    z = 24 + lift
    body = blend(5, ell(B(-13, 0, z + .6), (10, 8.6, 9.2), -rear), ell(B(12, 0, z + 1), (10, 8.2, 9.8), -rear), ell(B(0, 0, z), (15, 7.9, 8), -rear))
    p.append(Part(body, HORSE))
    nb, nh = B(18, 0, z + 4), B(27, 0, z + 19 - head * 14)
    neck = blend(3, cap(nb, nh, 6.6, 4.4))
    p.append(Part(neck, HORSE))
    mz = V(*B(38.5, 0, z + 11 - head * 17))
    hd = blend(2, cap(nh, V(*nh) * .5 + mz * .5 + V(0, 0, .6), 4.6, 3.8), cap(V(*nh) * .5 + mz * .5 + V(0, 0, .6), mz, 3.6, 2.8))
    p.append(Part(hd, HORSE))
    # testeira de aço com chifre e olhos em brasa
    dirh = (mz - V(*nh)) / np.linalg.norm(mz - V(*nh))
    nrm = V(-dirh[2], 0, dirh[0])
    p.append(Part(both(bump(hd, lambda P: P * 0 @ V(0, 0, 0) - .9, 1), box(V(*nh) + dirh * 5 + nrm * 4, (6.4, 3.2, 3.6), dirh)), STEEL))
    p.append(Part(cap(V(*nh) + dirh * 3.4 + nrm * 4, V(*nh) + dirh * 6 + nrm * 11, 1.3, .15), GOLD))
    for s_ in (-1, 1):
        p.append(Part(ell(V(*nh) + dirh * 3.4 + nrm * .8 + V(0, s_ * 4, 0), (1.2, 1.1, 1.2)), EMBER, glow=True, line=False))
        p.append(Part(cap(V(*nh) + V(-1.5, s_ * 2.4, 3), V(*nh) + V(-2.5, s_ * 3.4, 8), 1.4, .3), HORSE))
    # crina
    mane = blend(2, *[ell(V(*nb) * (1 - t) + V(*nh) * t + V(-4.6, 0, 3.4 - t * .5), (3.4, 1.8, 3.6)) for t in (.15, .5, .85, 1.1)])
    p.append(Part(mane, CRIMSON))
    sway = math.sin(ph) * 3
    tb = V(*B(-22, 0, z + 3))
    flow = 9 if gait == 2 else 4
    p.append(Part(blend(2, cap(tb, tb + V(-flow, sway * .4, -3), 2.2, 3), cap(tb + V(-flow, sway * .4, -3), tb + V(-flow * 1.7, sway, -13 + flow * .7), 3, .9)), CRIMSON))
    # patas
    for i, (f, s_, off) in enumerate(((14, -1, 0), (14, 1, .5), (-14, -1, .55), (-14, 1, .05)) if gait < 2 else ((14, -1, 0), (14, 1, .12), (-14, -1, .5), (-14, 1, .62))):
        a = ph + off * 2 * math.pi
        st = (0, 6, 13)[gait]
        fx, up = math.sin(a) * st, max(math.cos(a), 0) * (0, 4, 8)[gait]
        hip = V(*B(f, s_ * 5, z - 2))
        if f > 0 and rear > .1:
            foot = V(*B(f + 7 + i * 3, s_ * 5, 12 + i * 3))
            bend = (4, 0, 2)
        else:
            foot = V(f + fx, s_ * 5, 2 + up)
            bend = (3 if f > 0 else -3.4, 0, 1)
        p.append(Part(limb(hip, foot + V(0, 0, 2), bend, 4.1, 2.5, 2), HORSE))
        p.append(Part(cyl(foot, 2.9, 2, r2=2.3), NIGHT))
    # manta: cobre peito e garupa
    skirt = blend(3, ell(B(-12, 0, z - 1), (12, 10.4, 11.5), -rear), ell(B(11, 0, z - 1), (10.6, 10, 12), -rear), ell(B(0, 0, z), (14, 9.6, 9.6), -rear))
    skirt = cut(skirt, lambda P: P[:, 2] - (z - 9 + 1.6 * np.sin(P[:, 0] * .8 + ph)) if rear < .1 else P[:, 2] - 13)
    p.append(Part(bump(skirt, lambda P: .5 * np.sin(P[:, 0] * 1.1), .7), NIGHT, tint=lambda P: .34 * (np.abs(P[:, 2] - (z - 5.6)) < 1.1)))
    return p, B, z


def knight_parts(ph, gait, head, rear, lance, slump=0., arm=True):
    p, B, z = horse(ph, gait, head, rear)
    seat = V(*B(-3, 0, z + 9))
    lean = {'low': .34, 'up': .05, 'free': .1}[lance] + slump
    sL, cL = math.sin(lean), math.cos(lean)
    at = lambda f, r, u: seat + V(f * cL + u * sL, r, -f * sL + u * cL)
    p.append(Part(ell(seat + V(0, 0, -.6), (7.6, 6.4, 2.8)), LEATHER))
    for s_ in (-1, 1):
        k = seat + V(7.6, s_ * 9.4, -3)
        p.append(Part(limb(seat + V(0, s_ * 4.6, .6), seat + V(3.4, s_ * 10.6, -14), (4.6, s_ * 2, 2.6), 3.7, 3, 2.5), STEEL))
        p.append(Part(ell(seat + V(5, s_ * 10.6, -15.6), (4, 2.2, 2)), STEEL))
    # tronco, capa, ombreiras
    p.append(Part(blend(2, ell(at(.6, 0, 11), (5.6, 7.2, 7.4), lean), ell(at(0, 0, 4), (4.8, 5.8, 4), lean)), STEEL, tint=lambda P: -.10 * (np.abs(P[:, 1]) < .5)))
    p.append(Part(cyl(at(0, 0, 4.6), 5.9, 1.2), GOLD))
    wind = 1.6 if gait == 2 else .5
    cloak = blend(3, ell(at(-4.6, 0, 14), (3.4, 8, 4.6), .2), ell(at(-7.4 - wind * 2, 0, 5), (3, 8.8, 9), .3 + wind * .28), ell(at(-10 - wind * 6, 0, -3 + wind * 2), (3, 8.6, 7), .4 + wind * .4))
    p.append(Part(bump(cloak, lambda P: .8 * np.sin(P[:, 1] * 1.0 + ph), .7), CRIMSON))
    for s_ in (-1, 1):
        p.append(Part(blend(1.4, ell(at(0, s_ * 8.4, 15.6), (4.8, 4.2, 4)), cap(at(0, s_ * 9.4, 17), at(-1, s_ * 13.4, 21), 1.8, .3)), STEEL))
        p.append(Part(cyl(at(0, s_ * 8.4, 14), 4.7, .8), GOLD))
    # elmo com viseira acesa e chifres
    c = at(1.2, 0, 24.6)
    helm = cut(ell(c, (6.8, 6.4, 7.6), lean), box(c + V(7.4, 0, 1.2), (3.6, 5.2, 1.5), rnd=.3))
    p.append(Part(helm, STEEL))
    p.append(Part(box(c + V(4.4, 0, 1.2), (1.6, 4.4, 1.5), rnd=.3), EMBER, glow=True, line=False))
    p.append(Part(cap(c + V(6.4, 0, 6), c + V(-6, 0, 5.8), .9), GOLD))
    for s_ in (-1, 1):
        a, m, e = c + V(-.4, s_ * 5.6, 3), c + V(-1.2, s_ * 10.6, 5.6), c + V(1.8, s_ * 12, 12)
        p.append(Part(blend(1.2, cap(a, m, 2, 1.7), cap(m, e, 1.7, .3)), BONE))
    sl, sr_ = at(.4, -8, 14), at(.4, 8, 14)
    rein = V(*B(17, -2, z + 12))
    p.append(Part(limb(sl, rein, (-1, -3, -2), 2.6, 2.2, 2.2), STEEL))
    if lance == 'up':
        h = at(6.5, 10, 6)
        p.append(Part(limb(sr_, h, (-2, 2.6, -2), 2.6, 2.2, 2.4), STEEL))
        p += spear(h, (.30, .05, .95), 14, 34, tassel=CRIMSON, shaft=NIGHT, r=1.35)
        p.append(Part(cyl(h + V(1, .2, 3), 3.6, 1.6, (.30, .05, .95), r2=1.7), GOLD))
    elif lance == 'low':
        h = at(4, 10.4, 5)
        p.append(Part(limb(sr_, h, (-4.4, 2.6, -1), 2.6, 2.2, 2.4), STEEL))
        d = V(.985, -.12, -.14)
        p += spear(h, d, 13, 44, tassel=CRIMSON, shaft=NIGHT, r=1.45)
        p.append(Part(cyl(h + d * 4, 4, 2, d, r2=1.7), GOLD))
    elif arm:
        p.append(Part(limb(sr_, at(7, 7, 8), (-1, 3, -2), 2.6, 2.2, 2.4), STEEL))
    return p


def knight(k):
    if k < 6:
        return knight_parts(k / 6 * 2 * math.pi, 1, 0, 0, 'up')
    if k == 6:
        return knight_parts(.8, 0, .25, .42, 'low')
    if k < 11:
        return knight_parts((k - 7) / 4 * 2 * math.pi, 2, .35, 0, 'low')
    if k == 11:
        return knight_parts(.4, 0, 1.25, 0, 'free', slump=.55)
    return knight_parts(.3, 0, .1, 0, 'free')


def lance_only(k):
    """A lança do leque, separada do corpo para apontar para qualquer lado."""
    return spear((10, 0, 0), (1, 0, 0), 12, 60, tassel=CRIMSON, shaft=NIGHT, r=1.5) + [Part(cyl((14, 0, 0), 4, 2, (1, 0, 0), r2=1.7), GOLD)]


def flecha(k):
    """0 a 2: voando (player, perfurante, inimiga), com a ponta na origem. 3 a 5: fincadas no chão."""
    mat, tip, fe = ((WOOD, STEEL, CRIMSON), (GOLD, CYAN, VIOLET), (BONE, EMBER, NIGHT))[k % 3]
    d = V(1, 0, 0) if k < 3 else V(.72, 0, -.69)
    n = 26.4 if k < 3 else 20
    p = arrow_parts(d * -n + V(0, 0, 0 if k < 3 else -2), d, n - 3.4, mat, tip, fe)
    p[1].glow = k % 3 > 0
    return p


# nome: (função, quadros, largura, altura, x e y do pé dentro do quadro, direções)
MODELS = {
    'player_pernas': (player_legs, 7, 48, 48, 24, 34, 16),
    'player': (player_body, 5, 72, 72, 36, 50, 16),
    'soldier': (soldier, 6, 60, 60, 30, 42, 16),
    'archer': (archer, 8, 72, 68, 36, 46, 16),
    'lancer': (lancer, 8, 112, 96, 56, 58, 16),
    'boss': (mage, 6, 80, 92, 40, 66, 16),
    'knight': (knight, 13, 148, 140, 74, 88, 16),
    'lance': (lance_only, 1, 176, 140, 88, 70, 32),
    'flecha': (flecha, 6, 72, 60, 36, 30, 48),
}


def job(a):
    name, d, k = a
    fn, n, w, h, ox, oy, dirs = MODELS[name]
    t = d * 2 * math.pi / dirs
    # Compensa a inclinação: na tela o boneco aponta exatamente para o ângulo do jogo
    t = math.atan2(math.sin(t) / .76, math.cos(t))
    thin = name in ('flecha', 'lance')
    return a, render(fn(k), w, h, ox, oy, t, far=260 if name in ('knight', 'lance') else 170, steps=60)


def build(names, dirs=None):
    jobs = [(n, d, k) for n in names for d in (dirs or range(MODELS[n][6])) for k in range(MODELS[n][1])]
    sheets = {n: np.zeros((MODELS[n][3] * MODELS[n][6], MODELS[n][2] * MODELS[n][1], 4), np.uint8) for n in names}
    with Pool() as pool:
        for (n, d, k), im in pool.imap_unordered(job, jobs, 4):
            w, h = MODELS[n][2:4]
            if im[0, :, 3].any() or im[-1, :, 3].any() or im[:, 0, 3].any() or im[:, -1, 3].any():
                print('cortado:', n, d, k)
            sheets[n][d * h:(d + 1) * h, k * w:(k + 1) * w] = im
    return sheets


def save(name, a):
    """Paleta indexada: a imagem fica bem menor e continua com as mesmas cores."""
    im = Image.fromarray(a, 'RGBA')
    cols = np.unique(a.reshape(-1, 4), axis=0)
    if len(cols) <= 256:
        look = {tuple(c): i for i, c in enumerate(cols)}
        flat = a.reshape(-1, 4).astype(np.uint32)
        key = flat[:, 0] << 24 | flat[:, 1] << 16 | flat[:, 2] << 8 | flat[:, 3]
        ck = cols.astype(np.uint32)
        ck = ck[:, 0] << 24 | ck[:, 1] << 16 | ck[:, 2] << 8 | ck[:, 3]
        o = np.argsort(ck)
        idx = o[np.searchsorted(ck[o], key)].astype(np.uint8).reshape(a.shape[:2])
        im = Image.fromarray(idx, 'P')
        im.putpalette(cols[:, :3].tobytes())
        im.save(os.path.join(OUT, name + '.png'), optimize=True, transparency=bytes(cols[:, 3].tolist()))
    else:
        im.save(os.path.join(OUT, name + '.png'), optimize=True)


if __name__ == '__main__':
    names = sys.argv[1:] or list(MODELS)
    for n, a in build(names).items():
        save(n, a)
