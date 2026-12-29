"""Campo simples: gera ../campo.png e campo.aseprite (com camadas)."""
import math, os
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from aseprite import save

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..')
W, H = 800, 600
TUFOS, FLORES = 1100, 85       # quantidade de cada coisa no campo
rng = np.random.default_rng(2016)


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


GRASS = [rgb(c) for c in ('3f7b45', '478447', '508e49', '5a994c', '68a852', '78b65a')]


def noise(sigma):
    n = gaussian_filter(rng.standard_normal((H, W)), sigma, mode='wrap')
    return (n - n.mean()) / n.std()


def stamp(img, x, y, art, pal):
    """art: linhas de texto, cada letra é uma cor da paleta e '.' é transparente. (x, y) = pé do desenho."""
    h, w = len(art), len(art[0])
    x0, y0 = int(x - w // 2), int(y - h + 1)
    for j, row in enumerate(art):
        for i, ch in enumerate(row):
            if ch != '.' and 0 <= y0 + j < H and 0 <= x0 + i < W:
                img[y0 + j, x0 + i] = pal[ch]


# ---------------------------------------------------------------- chão: manchas grandes e suaves
tone = np.clip(np.round(1.5 + .5 * noise(60) + .16 * noise(1.2)), 0, 3).astype(int)
base = np.array(GRASS, np.uint8)[tone]

# ---------------------------------------------------------------- tufos de grama
TUFTS = [['b.b', '.b.'], ['b...b', '.b.b.', '..b..'], ['..b.', 'b.b.', '.b.b']]
grass = np.zeros((H, W, 4), np.uint8)
for _ in range(TUFOS):
    x, y = rng.uniform(2, W - 2), rng.uniform(3, H - 1)
    stamp(grass, x, y, TUFTS[rng.integers(0, 3)], {'b': GRASS[tone[int(y), int(x)] + 2]})

# ---------------------------------------------------------------- flores de poucos pixels, espalhadas
FLOWER = ['.p.', 'pyp', '.p.']
BUD = ['pp', 'pp']
COLORS = [('fbf8ec', 'ffd44f'), ('fbf8ec', 'ffd44f'), ('ffdf58', 'e8973a'), ('f7a8c6', 'fff1a0'), ('b79bf0', 'fff1a0')]
flowers = np.zeros((H, W, 4), np.uint8)
placed = []
while len(placed) < FLORES:
    # Umas sozinhas, outras em duplas ou trios da mesma cor
    x, y = rng.uniform(8, W - 8), rng.uniform(8, H - 8)
    p, c = COLORS[rng.integers(0, len(COLORS))]
    for _ in range(rng.choice([1, 1, 1, 2, 3])):
        if all(math.hypot(x - a, y - b) > 7 for a, b in placed):
            placed.append((x, y))
            stamp(flowers, x, y, FLOWER if rng.random() < .75 else BUD, {'p': rgb(p), 'y': rgb(c)})
        x, y = x + rng.uniform(-15, 15), y + rng.uniform(-12, 12)


if __name__ == '__main__':
    layers = [('chao', base), ('grama', grass), ('flores', flowers)]
    out = Image.fromarray(base, 'RGBA')
    for _, l in layers[1:]:
        out.alpha_composite(Image.fromarray(l, 'RGBA'))
    final = out.convert('RGB')
    final.quantize(192, dither=Image.Dither.NONE).save(os.path.join(OUT, 'campo.png'), optimize=True)
    save(os.path.join(HERE, 'campo.aseprite'), [(n, [l]) for n, l in layers], [100])
