"""Mini renderizador 3D que devolve pixel art.

Os modelos são feitos de formas simples (elipsoides, cápsulas, caixas...) descritas por distância.
Cada pixel lança um raio; a cor sai de uma rampa curta por material, com luz, sombra de contato e contorno.
Eixos do modelo: f = frente, r = direita, u = cima. No mundo: x = direita, y = para a câmera, z = cima.
"""
import math
import numpy as np

SKY = np.array([-.52, .30, .80]); SKY = SKY / np.linalg.norm(SKY)      # luz principal: alto, à esquerda, de frente
BACK = np.array([.75, -.55, .30]); BACK = BACK / np.linalg.norm(BACK)  # contraluz fria, por trás
OUTLINE = (20, 22, 38)


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def ramp(*hexes):
    return np.array([rgb(h) for h in hexes], np.float64)


def V(*a):
    return np.array(a, float)


# ---------------------------------------------------------------- formas: devolvem a distância de cada ponto P (N, 3)
def ell(c, rad, tilt=0., roll=0.):
    """Elipsoide; tilt inclina para a frente, roll para o lado."""
    c, rad = V(*c), V(*rad)
    ct, st, cr, sr = math.cos(tilt), math.sin(tilt), math.cos(roll), math.sin(roll)

    def d(P):
        q = P - c
        f, r, u = q[:, 0], q[:, 1], q[:, 2]
        f, u = f * ct - u * st, f * st + u * ct
        r, u = r * cr - u * sr, r * sr + u * cr
        q = np.stack([f, r, u], 1)
        k0 = np.linalg.norm(q / rad, axis=1)
        k1 = np.linalg.norm(q / (rad * rad), axis=1)
        return np.where(k0 < 1e-6, -rad.min(), k0 * (k0 - 1) / np.maximum(k1, 1e-9))
    return d


def cap(a, b, ra, rb=None):
    """Cápsula de a até b, podendo afinar."""
    a, b = V(*a), V(*b)
    rb = ra if rb is None else rb
    ab = b - a
    L = max(ab @ ab, 1e-9)

    def d(P):
        t = np.clip(((P - a) @ ab) / L, 0, 1)
        return np.linalg.norm(P - a - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)
    return d


def box(c, half, dirf=(1, 0, 0), up=(0, 0, 1), rnd=.6):
    """Caixa com o eixo f apontando para dirf."""
    c, half = V(*c), V(*half) - rnd
    F = V(*dirf); F = F / np.linalg.norm(F)
    U = V(*up); U = U - (U @ F) * F; U = U / np.linalg.norm(U)
    M = np.stack([F, np.cross(U, F), U], 1)

    def d(P):
        q = np.abs((P - c) @ M) - half
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - rnd
    return d


def cyl(c, rad, h, axis=(0, 0, 1), rnd=.5, r2=None):
    """Cilindro (ou tronco de cone) centrado em c, com meia altura h."""
    c, A = V(*c), V(*axis) / np.linalg.norm(axis)
    r2 = rad if r2 is None else r2

    def d(P):
        q = P - c
        z = q @ A
        rr = np.linalg.norm(q - z[:, None] * A, axis=1)
        R = rad + (r2 - rad) * np.clip((z + h) / (2 * h), 0, 1)
        a, b = rr - R + rnd, np.abs(z) - h + rnd
        return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - rnd
    return d


def cut(d1, d2):
    return lambda P: np.maximum(d1(P), -d2(P))


def both(d1, d2):
    return lambda P: np.maximum(d1(P), d2(P))


def blend(k, *ds):
    """União suave."""
    def d(P):
        a = ds[0](P)
        for f in ds[1:]:
            b = f(P)
            h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
            a = b * (1 - h) + a * h - k * h * (1 - h)
        return a
    return d


def bump(d, fn, lip=.7):
    """Deforma a superfície por fn(P)."""
    return lambda P: (d(P) + fn(P)) * lip


class Part:
    def __init__(self, dist, mat, glow=False, tint=None, line=True):
        self.dist, self.mat, self.glow, self.tint, self.line = dist, mat, glow, tint, line


def render(parts, w, h, ox, oy, angle=0., ground=.76, lift=.68, steps=46, outline=True, contrast=1., rim=.22, far=170, soft=False, keep=None, info=None, edge=None, crease_at=2.6, ao=(3.2, 7)):
    """Desenha as peças numa imagem w x h com a origem do modelo no pixel (ox, oy).
    ground e lift: quanto a profundidade e a altura aparecem na vertical da tela."""
    sx, sy = np.meshgrid(np.arange(w) - ox + .5, np.arange(h) - oy + .5)
    n = w * h
    # tela_y = y * ground - z * lift: andar por D não muda o ponto na tela
    D = np.array([0, -lift, -ground]); D = D / np.linalg.norm(D)
    O = np.zeros((n, 3))
    O[:, 0] = sx.ravel()
    O[:, 1] = sy.ravel() / ground
    O = O - D * far * .55
    ca, sa = math.cos(angle), math.sin(angle)
    R = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]])      # modelo -> mundo
    Ol, Dl = O @ R, D @ R
    t = np.zeros(n)
    alive = np.ones(n, bool)
    hit = np.zeros(n, bool)
    for _ in range(steps):
        idx = np.nonzero(alive)[0]
        if not len(idx):
            break
        P = Ol[idx] + t[idx, None] * Dl
        d = np.min([p.dist(P) for p in parts], axis=0)
        t[idx] += np.maximum(d, .12)
        h_ = d < .16
        hit[idx[h_]] = True
        alive[idx[h_ | (t[idx] > far)]] = False
    img = np.zeros((h, w, 4), np.uint8)
    idx = np.nonzero(hit)[0]
    if not len(idx):
        return img
    P = Ol[idx] + t[idx, None] * Dl
    all_d = np.array([p.dist(P) for p in parts])
    pid = all_d.argmin(0)
    scene = lambda Q: np.min([p.dist(Q) for p in parts], axis=0)
    e = .35
    K = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]], float)
    N = sum(k[None] * scene(P + k * e)[:, None] for k in K)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    L, B = SKY @ R, BACK @ R
    ndl = N @ L
    ao = np.clip(scene(P + N * ao[0]) / ao[0], 0, 1) * .5 + np.clip(scene(P + N * ao[1]) / ao[1], 0, 1) * .5
    # sombra própria: um passo longo na direção da luz
    sh = np.ones(len(idx))
    for s in (2.5, 5, 9, 14, 20):
        sh = np.minimum(sh, np.clip(scene(P + N * .8 + L * s) / (s * .16) + .15, 0, 1))
    tone = .16 + .56 * np.clip(ndl, 0, 1) * (.35 + .65 * sh) + .13 * (N[:, 2] * .5 + .5) + .20 * (ao - .5)
    tone = .5 + (tone - .5) * contrast
    z = np.full(n, 1e9); z[idx] = t[idx]
    ids = np.full(n, -1); ids[idx] = pid
    Z, I = z.reshape(h, w), ids.reshape(h, w)
    # linhas internas: onde outra peça está bem na frente
    crease = np.zeros((h, w), bool)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        z2, i2 = np.roll(Z, (dy, dx), (0, 1)), np.roll(I, (dy, dx), (0, 1))
        crease |= (Z - z2 > crease_at) & (i2 >= 0) & (i2 != I)
    crease = crease.ravel()[idx]
    rimlight = np.clip(N @ B, 0, 1) ** 2 * rim
    out = np.zeros((len(idx), 3))
    for k, p in enumerate(parts):
        m = pid == k
        if not m.any():
            continue
        pal = p.mat
        q = len(pal)
        if p.glow:
            out[m] = pal[np.clip((ndl[m] * .5 + .6) * q, 0, q - 1).astype(int)]
            continue
        v = tone[m] + (p.tint(P[m]) if p.tint else 0) + rimlight[m]
        if p.line:
            v = np.where(crease[m], v - .26, v)
        if soft:
            f = np.clip(v * q - .5, 0, q - 1.001)
            i = f.astype(int)
            out[m] = pal[i] * (1 - (f - i))[:, None] + pal[np.minimum(i + 1, q - 1)] * (f - i)[:, None]
        else:
            out[m] = pal[np.clip((v * q).astype(int), 0, q - 1)]
    flat = img.reshape(-1, 4)
    flat[idx, :3] = np.clip(out, 0, 255)
    flat[idx, 3] = 255
    if outline:
        A = img[..., 3] > 0
        pad = np.pad(A, 1)
        near = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
        ring = near & ~A
        img[ring] = tuple(edge or OUTLINE) + (255,)
    W = P @ R.T
    if keep:    # Fica só com a parte do modelo que pertence a este bloco (o resto são os vizinhos)
        x0, x1, y0, y1 = keep
        off = (W[:, 0] < x0) | (W[:, 0] >= x1) | (W[:, 1] < y0) | (W[:, 1] >= y1)
        flat[idx[off]] = 0
    if info is not None:
        info['id'] = I
        info['pos'] = np.full((n, 3), np.nan)
        info['pos'][idx] = W
        info['pos'] = info['pos'].reshape(h, w, 3)
    return img


def limb(a, b, bend, r1, r2, r3):
    """Braço ou perna em duas partes, com o cotovelo empurrado por bend."""
    a, b = V(*a), V(*b)
    m = (a + b) / 2 + V(*bend)
    return blend(1.0, cap(a, m, r1, r2), cap(m, b, r2, r3))
