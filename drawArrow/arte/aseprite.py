"""Grava arquivos .aseprite (RGBA, com camadas, quadros e tags) sem precisar do programa."""
import struct, zlib
import numpy as np


def _chunk(kind, data):
    return struct.pack('<IH', len(data) + 6, kind) + data


def _str(s):
    b = s.encode()
    return struct.pack('<H', len(b)) + b


def save(path, layers, durations, tags=()):
    """layers: [(nome, [quadro RGBA, ...])]   tags: [(nome, primeiro, ultimo)]"""
    h, w = layers[0][1][0].shape[:2]
    body = b''
    for f, ms in enumerate(durations):
        chunks = []
        if f == 0:
            for name, _ in layers:
                chunks.append(_chunk(0x2004, struct.pack('<HHHHHHB3x', 3, 0, 0, 0, 0, 0, 255) + _str(name)))
            if tags:
                d = struct.pack('<H8x', len(tags))
                for name, a, b in tags:
                    d += struct.pack('<HHBH6x3Bx', a, b, 0, 0, 90, 160, 90) + _str(name)
                chunks.append(_chunk(0x2018, d))
        for i, (_, frames) in enumerate(layers):
            im = frames[f]
            ys, xs = np.nonzero(im[..., 3])
            if not len(ys):
                continue
            y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
            cel = im[y0:y1, x0:x1].astype(np.uint8)
            chunks.append(_chunk(0x2005, struct.pack('<HhhBHh5xHH', i, x0, y0, 255, 2, 0, x1 - x0, y1 - y0)
                                 + zlib.compress(cel.tobytes(), 9)))
        data = b''.join(chunks)
        body += struct.pack('<IHHH2xI', len(data) + 16, 0xF1FA, len(chunks), ms, len(chunks)) + data
    head = struct.pack('<IHHHHHIHIIB3xHBBhhHH', 128 + len(body), 0xA5E0, len(durations), w, h, 32, 1, 100,
                       0, 0, 0, 0, 1, 1, 0, 0, 16, 16)
    with open(path, 'wb') as out:
        out.write(head.ljust(128, b'\0') + body)
