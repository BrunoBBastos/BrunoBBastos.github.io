"""Personagens em baixa resolução e cor chapada: 1 unidade do modelo = 1 pixel, dois tons por material, sem contorno.
Cada linha da imagem é uma direção; cada coluna, um quadro."""
import math, os, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image
from r3d import *

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
DIRS = 16
RED, CLOTH, DARK = ramp('9c2038', 'e84a3c'), ramp('33406e', '5b76a8'), ramp('2b2142', '2b2142')
WOOD, BONE, STEEL = ramp('6e3d34', 'd2914f'), ramp('a8938a', 'fbf1d6'), ramp('5a7492', 'dbe9e4')
RUST, TEAL, VIOLET = ramp('97432e', 'ea8a45'), ramp('1c6468', '4fbf9b'), ramp('56359a', 'aa7fe6')
NIGHT, HORSE, GOLD = ramp('28264a', '454374'), ramp('35263a', '6a4a4a'), ramp('c47f2c', 'ffd65a')
EYE, FOE, ORB = ramp('8ff5e4', '8ff5e4'), ramp('ff4a34', 'ff4a34'), ramp('46d8cf', 'd9fff4')
R, T, L = 2.7, 14.5, 1.05      # raio da cabeça, altura do ombro, grossura dos membros


def P_(d, mat, glow=False): return Part(d, mat, glow=glow, line=False)
def many(ds): return lambda P: np.min([d(P) for d in ds], 0)


def legs(ph, run, mat, boot, hip=6.4, gap=1.9, stride=3.):
    out = []
    for s in (-1, 1):
        a = ph + (math.pi if s > 0 else 0)
        f, u = math.sin(a) * stride * run, max(math.cos(a), 0) * 2 * run
        out += [P_(cap((0, s * gap * .8, hip), (f, s * gap, 1.6 + u), L), mat), P_(cap((f - .3, s * gap, 1.2 + u), (f + 1.4, s * gap, 1 + u), L * 1.12), boot)]
    return out


def bow(c, h, b, mat, pull, up=(0, 0, 1), fwd=(1, 0, 0)):
    c, up, F = V(*c), V(*up) / np.linalg.norm(up), V(*fwd) / np.linalg.norm(fwd)
    ys = np.linspace(-1, 1, 7)
    pts = [c + up * h * y + F * (b * (1 - y * y) - b - pull * .2 * y * y) for y in ys]
    nock = c - F * (b + pull)
    return [P_(many([cap(pts[i], pts[i + 1], .8) for i in range(6)]), mat), P_(many([cap(pts[0], nock, .3), cap(pts[-1], nock, .3)]), BONE)], nock


def hood(z, mat, face, eye, x=0.):
    h = blend(1, ell((x, 0, z), (R * 1.06, R, R * 1.08)), ell((x - R * .85, 0, z - R * .3), (R * .62, R * .55, R * .6)))
    p = [P_(cut(h, ell((x + R * 1.15, 0, z - R * .22), (R * .95, R * .72, R * .8))), mat), P_(ell((x + R * .3, 0, z - R * .2), (R * .72, R * .66, R * .74)), face)]
    return p + [P_(ell((x + R * .95, s * R * .36, z - R * .18), (.55, .52, .6)), eye, True) for s in (-1, 1)]


def cloak(mat, w=1., low=4.6, back=3.4, z=T):
    c = blend(1.6, ell((-.6, 0, z - .6), (2.7 * w, 3.9 * w, 2)), cap((-1.4, 0, z - 1.4), (-back, 0, low), 2.5 * w, 3.5 * w))
    return P_(cut(c, box((3.8, 0, z - 5), (3.4, 5, 7))), mat)


def player_legs(k):
    return legs(0, .15, CLOTH, WOOD, 6) if k == 0 else legs((k - 1) / 6 * 2 * math.pi, 1, CLOTH, WOOD, 6)


def player_body(k):
    """0: arco baixo. 1 a 4: puxando a corda."""
    p = [P_(blend(1.5, ell((.2, 0, T - 4.4), (2.3, 2.9, 3.8)), ell((0, 0, 7), (2, 2.4, 2))), CLOTH), cloak(RED)]
    p += hood(T + R * .82, RED, DARK, EYE)
    if k == 0:
        b, _ = bow((5, -3.6, 9.4), 6, 2, WOOD, 0, (.45, -.1, .9), (.9, 0, -.45))
        return p + b + [P_(cap((0, -3, T - 1.4), (4.4, -3.7, 9.6), L, L * .9), CLOTH), P_(cap((0, 3, T - 1.4), (1.8, 3.8, 8.6), L, L * .9), CLOTH)]
    q = (1.2, 2.4, 3.6, 4.8)[k - 1]
    b, nock = bow((7, -.6, T - 1.6), 6.6, 2.2, WOOD, q, (0, -.12, 1))
    return p + b + [P_(cap(nock, nock + V(8 + q * .4, 0, 0), .5), BONE), P_(ell(nock + V(9 + q * .4, 0, 0), (1.3, .8, .8)), STEEL),
                    P_(cap((0, -3, T - 1.4), (6.4, -.8, T - 1.6), L, L * .9), CLOTH), P_(cap((0, 3, T - 1.4), nock + V(0, .6, 0), L, L * .9), CLOTH)]


def skull(z, f=.4, eye=FOE, r=R * .92):
    p = [P_(blend(.5, ell((f, 0, z), (r, r * .95, r * .95)), ell((f + r * .4, 0, z - r * .62), (r * .55, r * .55, r * .45))), BONE)]
    return p + [P_(ell((f + r * .92, s * r * .4, z), (.6, .56, .64)), eye, True) for s in (-1, 1)]


def bones(ph, run, skirt, b=0.):
    return legs(ph, run, BONE, BONE, 6.4, 1.7) + [P_(cyl((0, 0, 6.8 + b), 2.9, 1.9, r2=2.1), skirt), P_(ell((.2, 0, T - 3.2 + b), (1.9, 2.5, 2.9)), BONE)]


def soldier(k):
    ph = k / 6 * 2 * math.pi; b = abs(math.cos(ph)) * .5; sw = math.sin(ph); t = T + b; z = t + R * .8
    p = bones(ph, 1, RUST, b) + skull(z)
    p.append(P_(cut(ell((-.1, 0, z + R * .3), (R * 1.1, R * 1.06, R)), box((R * 1.5, 0, z - R * .4), (R * 1.3, R * 2, R * .75))), RUST))
    p.append(P_(cap((R * .6, 0, z + R * 1.2), (-R * .9, 0, z + R * 1.05), .85), RED))
    h, s = V(3.4 + sw, 4, t - 5.4), V(3.6 - sw * .6, -4, t - 5)
    p += [P_(cap((0, 3, t - 1.6), h, L * .85), BONE), P_(cap(h, h + V(6.4, .6, 5.4), .95, .5), STEEL), P_(cap((0, -3, t - 1.6), s, L * .85), BONE)]
    return p + [P_(cyl(s + V(.8, -.2, 0), 3.4, .7, (.93, -.36, 0)), WOOD), P_(ell(s + V(1.6, -.5, 0), (1.1, 1.1, 1.1)), STEEL)]


def archer(k):
    walk = k < 6; ph = k / 6 * 2 * math.pi if walk else 0; b = abs(math.cos(ph)) * .5 if walk else 0; t = T + b
    p = bones(ph, 1 if walk else .3, TEAL, b) + [cloak(TEAL, .92, 6.6, 2.4, t)] + hood(t + R * .8, TEAL, BONE, FOE)
    if walk:
        w, _ = bow((4.6, -3.6, 9.6 + b), 5.6, 2, RUST, 0, (.45, -.1, .9), (.9, 0, -.45))
        return p + w + [P_(cap((0, -2.8, t - 1.6), (4, -3.6, 9.8 + b), L * .85), BONE), P_(cap((0, 2.8, t - 1.6), (1.6 + math.sin(ph), 3.6, 8.6 + b), L * .85), BONE)]
    q = (.6, 4)[k - 6]
    w, nock = bow((6.4, -.6, t - 1.8), 6.2, 2.2, RUST, q, (0, -.12, 1))
    return p + w + [P_(cap(nock, nock + V(9, 0, 0), .5), BONE), P_(ell(nock + V(9.6, 0, 0), (1.3, .9, .9)), FOE if k == 7 else STEEL, k == 7),
                    P_(cap((0, -2.8, t - 1.6), (6, -.8, t - 1.8), L * .85), BONE), P_(cap((0, 2.8, t - 1.6), nock, L * .85), BONE)]


def lancer(k):
    walk = k < 6; ph = k / 6 * 2 * math.pi if walk else 0; b = abs(math.cos(ph)) * .5 if walk else -.8; t = T - .4 + b
    fw = 0 if walk else (-.8 if k == 6 else 1.8)
    if walk: p = legs(ph, 1, BONE, STEEL, 6.4, 1.8)
    else:
        p = []
        for s, f in ((-1, 3.4 if k == 6 else 4.6), (1, -3.2 if k == 6 else -4.8)):
            p += [P_(cap((fw * .4, s * 1.4, 6), (f, s * 1.9, 1.4), L), BONE), P_(cap((f - .3, s * 1.9, 1.2), (f + 1.4, s * 1.9, 1), L * 1.12), STEEL)]
    p += [P_(cyl((fw * .4 - .3, 0, 6.8 + b), 3, 2, r2=2.2), VIOLET), P_(ell((fw * .7, 0, t - 2.8), (2.4, 3.2, 3)), STEEL)]
    z = t + R * .75; x = fw + .2
    p += skull(z, x)
    p.append(P_(cut(ell((x - .3, 0, z + R * .22), (R * 1.1, R * 1.05, R * 1.08)), box((x + R * 1.4, 0, z - R * .2), (R * .9, R * .8, R * .6))), STEEL))
    p.append(P_(blend(.8, cap((x + R * .3, 0, z + R * 1.3), (x - R * .9, 0, z + R * 1.5), .9, 1.2), cap((x - R * .9, 0, z + R * 1.5), (x - R * 1.9, 0, z + R * .4), 1.2, .7)), VIOLET))
    def spear(a, c):
        d = (c - a) / np.linalg.norm(c - a)
        return [P_(cap(a, c, .72), WOOD), P_(cap(c, c + d * 4.4, 1.3, .2), STEEL)]
    if walk:
        h = V(2.6, 3.7, 9.6 + b)
        return p + spear(h - V(3.4, 0, 5), h + V(6, 0, 9)) + [P_(cap((0, 3, t - 1.6), h, L * .85), BONE), P_(cap((0, -3, t - 1.6), (1.6 - math.sin(ph), -3.7, 8.8 + b), L * .85), BONE)]
    hz, o = t - 4.4, 0 if k == 6 else 4.4
    return p + spear(V(-9 + o, 2.6, hz), V(12.4 + o, .8, hz)) + [P_(cap((fw * .7, 3, t - 1.6), (-1.4 + o, 2.2, hz), L * .85), BONE), P_(cap((fw * .7, -3, t - 1.6), (4.4 + o, 1.4, hz), L * .85), BONE)]


def mage(k):
    cast, t = k >= 4, k / 4 * 2 * math.pi
    f = 0 if cast else math.sin(t) * .8
    p = [P_(blend(1.6, cyl((0, 0, 8.4 + f), 5.4, 6.6, rnd=1, r2=2.9), ell((0, 0, 16.4 + f), (3.4, 4.6, 3.4))), VIOLET)]
    p.append(P_(cut(cyl((0, 0, 5.4 + f), 4.8, 5, rnd=.6, r2=3), lambda P: P[:, 2] - (1.6 + f)), NIGHT))
    p.append(P_(both(box((4.4, 0, 10 + f), (3.4, 1.3, 6.6)), cyl((0, 0, 8.4 + f), 6, 7, rnd=1, r2=3.6)), GOLD))
    p.append(P_(blend(1, ell((-.3, 0, 18.8 + f), (3.9, 5.8, 2.2)), cap((-.3, -5.2, 18.8 + f), (-.6, -7.6, 20.8 + f), 1.4, .4), cap((-.3, 5.2, 18.8 + f), (-.6, 7.6, 20.8 + f), 1.4, .4)), NIGHT))
    z = 23.6 + f
    p += skull(z, 1.2, EYE, 2.9)
    p.append(P_(cut(blend(1, ell((-.5, 0, z + .5), (3.7, 3.7, 4)), ell((-2.8, 0, z - .6), (2, 2.4, 3))), ell((4, 0, z - .4), (3.4, 2.9, 3.4))), NIGHT))
    for s in (-1, 1):
        p.append(P_(blend(.6, cap((0, s * 2.8, z + 2.6), (-1, s * 5.4, z + 4.4), 1.2, 1), cap((-1, s * 5.4, z + 4.4), (.4, s * 5.6, z + 8), 1, .3)), BONE))
    r = 0 if not cast else 1.6 if k == 4 else 4.2
    h = V(4 + r, 5 - r * .4, 13.6 + f + (1.4 if cast else 0)); d = V(.05, 0, 1) if not cast else V(-.1, .1, 1) if k == 4 else V(.42, 0, .9); d /= np.linalg.norm(d)
    p.append(P_(cap(h - d * 11, h + d * 11, .75), WOOD))
    q = 2 if k != 5 else 2.9
    p.append(P_(ell(h + d * 13, (q, q, q)), ORB, True))
    g = V(3, -5.4, 12.6 + f) if not cast else V(6 + r * .6, -3.4, 16)
    p += [P_(cap((.3, 4.4, 18 + f), h, 1.5, 2), VIOLET), P_(cap((.3, -4.4, 18 + f), g, 1.5, 2), VIOLET), P_(ell(g + V(1, 0, -.4), (1.1, 1.1, 1.1)), BONE)]
    if k == 5: p.append(P_(ell(g + V(2.8, 0, .4), (1.4, 1.4, 1.4)), ORB, True))
    return p


def knight(k):
    walk, charge = k < 6, 7 <= k < 11
    ph = k / 6 * 2 * math.pi if walk else (k - 7) / 4 * 2 * math.pi if charge else .6
    rear = .42 if k == 6 else 0; drop = 6. if k == 11 else 1.6 if charge else 0.
    cr, sr = math.cos(rear), math.sin(rear)
    B = lambda f, r, u: V((f + 7.5) * cr - (u - 7) * sr - 7.5, r, (f + 7.5) * sr + (u - 7) * cr + 7)
    z = 12.4 + (1 + 1.2 * math.sin(ph) if charge else 0)
    p = [P_(blend(2.5, ell(B(-6.5, 0, z), (5, 4.2, 4.6), -rear), ell(B(6, 0, z + .4), (5, 4.1, 4.9), -rear), ell(B(0, 0, z), (7.5, 3.9, 4), -rear)), HORSE)]
    nb, nh, mz = B(8.6, 0, z + 2), B(13.4, 0, z + 9.4 - drop), B(18.6, 0, z + 5.8 - drop * 1.2)
    p += [P_(cap(nb, nh, 3.4, 2.4), HORSE), P_(cap(nh, mz, 2.4, 1.6), HORSE), P_(cap(nh * .7 + mz * .3 + V(.4, 0, 1.2), nh * .3 + mz * .7 + V(.4, 0, 1), 1.5, 1.1), STEEL)]
    p += [P_(ell(nh + V(1.6, s * 2.2, .4), (.7, .65, .7)), FOE, True) for s in (-1, 1)] + [P_(cap(nh + V(-.8, s * 1.2, 1.6), nh + V(-1.2, s * 1.6, 4), .8, .3), HORSE) for s in (-1, 1)]
    p.append(P_(blend(1, *[ell(nb * (1 - q) + nh * q + V(-2.4, 0, 1.8), (1.8, 1., 1.9)) for q in (.1, .5, .95)]), RED))
    tb, fl = B(-11, 0, z + 1.4), 4.6 if charge else 2
    p.append(P_(blend(1, cap(tb, tb + V(-fl, 0, -1.4), 1.2, 1.6), cap(tb + V(-fl, 0, -1.4), tb + V(-fl * 1.7, math.sin(ph), -6.4 + fl * .7), 1.6, .6)), RED))
    st, lf = (3, 2) if walk else (6.4, 3.8) if charge else (.6, 0)
    for f, s, o in ((7, -1, 0), (7, 1, .5 if walk else .12), (-7, -1, .55), (-7, 1, .05 if walk else .66)):
        a = ph + o * 2 * math.pi
        foot = B(f + 4 + (s + 1), s * 2.4, 6 + (s + 1)) if f > 0 and rear else V(f + math.sin(a) * st, s * 2.4, 1.2 + max(math.cos(a), 0) * lf)
        hip = B(f, s * 2.4, z - 1.4); mid = (hip + foot) / 2 + V(1.2 if f > 0 else -1.4, 0, .4)
        p += [P_(cap(hip, mid, 1.9, 1.3), HORSE), P_(cap(mid, foot, 1.3, 1.1), HORSE), P_(ell(foot, (1.5, 1.4, 1.2)), NIGHT)]
    sk = blend(1.5, ell(B(-6, 0, z - .4), (6, 5.1, 5.6), -rear), ell(B(5.6, 0, z - .4), (5.2, 4.9, 5.8), -rear), ell(B(0, 0, z), (7, 4.7, 4.6), -rear))
    p.append(P_(cut(sk, lambda P: P[:, 2] - (z - 4.4 + .9 * np.sin(P[:, 0] * 1.5 + ph)) if not rear else P[:, 2] - 7), NIGHT))
    p.append(P_(both(sk if rear else bump(sk, lambda P: P[:, 0] * 0 - .25, 1), box(B(0, 0, z - 2.6), (14, 7, .7), (cr, 0, sr))), GOLD))
    lean = .34 if charge or k == 6 else .62 if k == 11 else .06
    sl, cl = math.sin(lean), math.cos(lean); seat = B(-1.5, 0, z + 4.4); at = lambda f, r, u: seat + V(f * cl + u * sl, r, -f * sl + u * cl)
    for s in (-1, 1): p += [P_(cap(seat + V(0, s * 2.4, .4), seat + V(3, s * 5.2, -3), 1.8, 1.5), STEEL), P_(cap(seat + V(3, s * 5.2, -3), seat + V(2, s * 5.3, -7.4), 1.4, 1.2), STEEL)]
    p.append(P_(blend(1, ell(at(.3, 0, 5.4), (2.8, 3.7, 3.8), lean), ell(at(0, 0, 2), (2.4, 2.9, 2), lean)), STEEL))
    w = 3 if charge else 0
    p.append(P_(blend(1.6, ell(at(-2.2, 0, 7), (1.8, 4, 2.4)), ell(at(-3.8 - w * .5, 0, 2.6), (1.7, 4.4, 4.4), .3 + w * .1), ell(at(-5.2 - w * 1.4, 0, -1.4 + w), (1.7, 4.3, 3.4), .4 + w * .15)), RED))
    p += [P_(ell(at(0, s * 4.3, 7.6), (2.4, 2.2, 2)), STEEL) for s in (-1, 1)]
    c = at(.6, 0, 12.2)
    p += [P_(ell(c, (3.3, 3.1, 3.7), lean), STEEL), P_(box(c + V(2.5, 0, .3), (1, 2.3, .8), rnd=.3), FOE, True)]
    for s in (-1, 1): p.append(P_(blend(.6, cap(c + V(0, s * 2.6, 1.4), c + V(-.4, s * 5.2, 2.8), 1.1, .95), cap(c + V(-.4, s * 5.2, 2.8), c + V(1, s * 5.8, 6), .95, .3)), BONE))
    p.append(P_(cap(at(.2, -4, 7), B(8, -1, z + 6), 1.3, 1.1), STEEL))
    if walk:
        h = at(3.2, 5, 3); d = V(.3, .05, .95)
        p += [P_(cap(at(.2, 4, 7), h, 1.3, 1.1), STEEL), P_(cap(h - d * 7, h + d * 15, .85), NIGHT), P_(cap(h + d * 15, h + d * 20, 1.5, .2), STEEL), P_(ell(h + d * 14, (1.3, 1.3, 1.3)), RED)]
    elif charge or k == 6:
        h = at(2, 5.2, 2.4); d = V(.985, -.12, -.14)
        p += [P_(cap(at(.2, 4, 7), h, 1.3, 1.2), STEEL), P_(cap(h - d * 6, h + d * 21, .9), NIGHT), P_(cap(h + d * 21, h + d * 27, 1.6, .2), STEEL), P_(ell(h + d * 20, (1.5, 1.5, 1.5)), RED), P_(ell(h + d * 2.4, (1.4, 2.1, 2.1)), GOLD)]
    else: p.append(P_(cap(at(.2, 4, 7), at(3.4, 3.6, 4), 1.3, 1.2), STEEL))
    return p


# nome: (função, quadros, largura, altura, x e y do pé dentro do quadro)
MODELS = {
    'player_pernas': (player_legs, 7, 24, 24, 12, 16), 'player': (player_body, 5, 40, 36, 20, 25), 'soldier': (soldier, 6, 34, 34, 17, 24),
    'archer': (archer, 8, 40, 36, 20, 25), 'lancer': (lancer, 8, 60, 50, 30, 31), 'boss': (mage, 6, 44, 52, 22, 38), 'knight': (knight, 13, 80, 76, 40, 48),
}


def job(a):
    name, d, k = a
    fn, n, w, h, ox, oy = MODELS[name]
    t = d * 2 * math.pi / DIRS
    t = math.atan2(math.sin(t) / .76, math.cos(t))      # na tela o boneco aponta exatamente para o ângulo do jogo
    return a, render(fn(k), w, h, ox, oy, t, far=130, steps=56, outline=False, crease_at=1.6, ao=(1.6, 3.5), rim=0, contrast=1.2)


def build(names):
    jobs = [(n, d, k) for n in names for d in range(DIRS) for k in range(MODELS[n][1])]
    sheets = {n: np.zeros((MODELS[n][3] * DIRS, MODELS[n][2] * MODELS[n][1], 4), np.uint8) for n in names}
    with Pool() as pool:
        for (n, d, k), im in pool.imap_unordered(job, jobs, 8):
            w, h = MODELS[n][2:4]
            if im[0, :, 3].any() or im[-1, :, 3].any() or im[:, 0, 3].any() or im[:, -1, 3].any(): print('cortado:', n, d, k)
            sheets[n][d * h:(d + 1) * h, k * w:(k + 1) * w] = im
    return sheets


def save(name, a):
    """PNG de paleta: arquivo bem menor, mesmas cores."""
    a = np.asarray(a, np.uint8)
    cols, idx = np.unique(a.reshape(-1, 4), axis=0, return_inverse=True)
    im = Image.fromarray(a, 'RGBA')
    if len(cols) <= 256:
        im = Image.fromarray(idx.reshape(a.shape[:2]).astype(np.uint8), 'P')
        im.putpalette(cols[:, :3].tobytes())
        im.save(os.path.join(OUT, name + '.png'), optimize=True, transparency=bytes(cols[:, 3].tolist()))
    else: im.save(os.path.join(OUT, name + '.png'), optimize=True)


if __name__ == '__main__':
    for n, a in build(sys.argv[1:] or list(MODELS)).items(): save(n, a)
