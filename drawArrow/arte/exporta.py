"""Grava um .aseprite para cada desenho do jogo, com os quadros separados e uma tag por direção."""
import os
import numpy as np
from PIL import Image
from aseprite import save
from elenco import MODELS, OUT

HERE = os.path.dirname(os.path.abspath(__file__))
# largura e altura do quadro das peças de cenário
PIECES = {'ruinas': (20, 50), 'sebe': (20, 50), 'arvore': (84, 112), 'coluna': (48, 76), 'entulho': (36, 36), 'moita': (40, 40), 'tombada': (56, 40),
          'laje': (30, 30), 'canteiro': (30, 30), 'altar': (330, 330), 'calcada': (200, 200), 'fonte': (140, 140), 'chafariz': (72, 84),
          'campo': (1040, 680), 'jardim': (1040, 680)}


def cells(name, w, h):
    a = np.array(Image.open(os.path.join(OUT, name + '.png')).convert('RGBA'))
    return [a[y:y + h, x:x + w] for y in range(0, a.shape[0], h) for x in range(0, a.shape[1], w)]


if __name__ == '__main__':
    for name, (_, n, w, h, _, _, dirs) in MODELS.items():
        tags = [(f'{round(d * 360 / dirs)} graus', d * n, d * n + n - 1) for d in range(dirs)]
        fr = cells(name, w, h)
        save(os.path.join(HERE, name + '.aseprite'), [(name, fr)], [110] * len(fr), tags)
    for name, (w, h) in PIECES.items():
        fr = cells(name, w, h)
        save(os.path.join(HERE, name + '.aseprite'), [(name, fr)], [110] * len(fr))
