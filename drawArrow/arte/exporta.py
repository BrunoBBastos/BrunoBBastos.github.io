"""Grava um .aseprite para cada desenho do jogo, com os quadros separados e uma tag por direção."""
import os
import numpy as np
from PIL import Image
from aseprite import save
from elenco import MODELS, OUT, DIRS

HERE = os.path.dirname(os.path.abspath(__file__))
# largura e altura do quadro de cada peça
PIECES = {'ruinas': (10, 25), 'sebe': (10, 25), 'arvore': (48, 56), 'coluna': (20, 38), 'entulho': (18, 18), 'moita': (22, 20), 'tombada': (26, 18),
          'laje': (14, 14), 'canteiro': (14, 14), 'altar': (168, 168), 'calcada': (104, 104), 'fonte': (70, 70), 'chafariz': (36, 42),
          'icons': (11, 11), 'drop': (17, 17), 'alert': (13, 13), 'campo': (520, 340), 'jardim': (520, 340), 'patio': (520, 340)}


def cells(name, w, h):
    a = np.array(Image.open(os.path.join(OUT, name + '.png')).convert('RGBA'))
    return [a[y:y + h, x:x + w] for y in range(0, a.shape[0], h) for x in range(0, a.shape[1], w)]


if __name__ == '__main__':
    for name, (_, n, w, h, _, _) in MODELS.items():
        fr = cells(name, w, h)
        save(os.path.join(HERE, name + '.aseprite'), [(name, fr)], [110] * len(fr), [(f'{round(d * 360 / DIRS)} graus', d * n, d * n + n - 1) for d in range(DIRS)])
    for name, (w, h) in PIECES.items():
        fr = cells(name, w, h)
        save(os.path.join(HERE, name + '.aseprite'), [(name, fr)], [110] * len(fr))
