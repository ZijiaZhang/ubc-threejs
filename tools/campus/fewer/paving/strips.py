"""Sidewalks and kerbs in one piece: the same corners, fewer triangles between them (strips.mjs)."""
import struct
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np

TOLERANCE = .004        # metres that the surface may move
WORTH = 30              # triangles that a tile must lose, or it stays as it is


def simplify(book, rows, edit):
    log, tiles = Counter(faces=len(rows)), np.unique(rows[:, 0])
    old, jobs, n = {t: np.unique(rows[rows[:, 0] == t, 1]) for t in tiles}, [], 0
    for t in tiles:
        page = book[t]
        corners, inv = np.unique(page.lit[old[t]], return_inverse=True)
        plain = plainly(page, corners)
        uv = page.uv[corners] if page.uv is not None else np.zeros((len(corners), 2))
        jobs.append((np.full(len(corners), t), corners, page.pos[plain],
                     np.c_[page.normal[plain]/127., page.ink[plain]/255., uv/2560.], inv.ravel()+n))
        n += len(corners)
    tile, corner, place, look, faces = map(np.concatenate, zip(*jobs))
    # Where two tiles meet nothing moves: every tile can then do without its share.
    each = np.unique(np.c_[place, tile], axis=0)
    spots, count = np.unique(each[:, :3], axis=0, return_counts=True)
    spots, at = np.unique(np.concatenate([spots[count > 1], place]), axis=0, return_inverse=True)
    shared = np.zeros(len(spots), bool)
    shared[at.ravel()[:(count > 1).sum()]] = True
    lock = shared[at.ravel()[(count > 1).sum():]]
    data = [struct.pack('<IIf', n, len(faces), TOLERANCE), tile.astype('<u4').tobytes(), lock.astype('<u4').tobytes(),
            ((place-place.min(0))/8192).astype('<f4').tobytes(), look.astype('<f4').tobytes(), faces.astype('<u4').tobytes()]
    got = subprocess.run(['node', str(Path(__file__).with_name('strips.mjs'))], input=b''.join(data), stdout=subprocess.PIPE, check=True)
    new = np.frombuffer(got.stdout, '<u4').reshape(-1, 3)
    for t in tiles:
        mine = new[tile[new[:, 0]] == t]
        if book[t].tile.been:
            log['before'] += len(old[t])
        elif len(old[t])-len(mine) >= WORTH:
            edit(t).drop.append(old[t])
            edit(t).keep.append(corner[mine])
            log['new'] += len(mine)
        else:
            log['new'] += len(old[t])
    return log


def plainly(page, corners):
    """The corners of the tile behind the copies that a seam of the light needs."""
    if page.source is None or not len(page.source):
        return corners
    n = len(page.pos)
    return np.where(corners < n, corners, page.source[np.maximum(corners-n, 0) % len(page.source)])
