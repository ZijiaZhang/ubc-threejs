"""Shared opaque face selection and optical palette for streamed site meshes."""
from functools import cache
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
WINDOWS = json.loads((ROOT/'src/window-finishes.json').read_bytes())
HARDWARE = np.array([int(key, 16) for key in WINDOWS['hardware']], dtype='u4')
CLEAR = json.loads((ROOT/'src/open-glazing.json').read_bytes())

# src/building-water.js. These water surfaces use ordinary wall swatches.
# Match the exact finish, all three upward normals and both height limits.
POOLS = {
    'VBL10093': (0x4f6e6a02, -277.43, -257.62, -245.29, -231.00, 81.604, 81.647),
    'VBL10103': (0x2e4d5c01,  645.39,  268.30,  655.47,  277.99, 94.091, 94.092),
    'VBL10112': (0x28494d00,  866.55,  420.47,  884.46,  429.63, 95.814, 95.816),
    'VBL10249': (0x4d797a02, -273.01, -181.80, -261.16, -166.84, 84.738, 84.739),
    'VBL10290': (0x496b7402,  260.70, -536.95,  270.28, -530.42, 85.328, 85.329),
    'VBL10345': (0x34464100, 1416.19, 1761.61, 1423.24, 1765.54, 76.021, 76.021),
}


@cache
def _glazing():
    # Tail groups use the full-detail triangle counts, before panel sorting.
    buildings = json.loads((ROOT/'public/buildings/index.json').read_bytes())
    return {b['uid']: sum(group[1] for group in b.get('glazing', [])) for b in buildings}


def building_faces(row, xyz, faces, ink, data):
    uid = row['id'].split('/')[-1]
    opaque = np.ones(len(faces), bool)
    tail = _glazing()[uid]
    if tail:
        if tail > len(opaque):
            raise ValueError(f'Invalid glazing count for {uid}')
        opaque[-tail:] = False
    rule = CLEAR.get(row['code'])
    if not rule and uid not in POOLS:
        return opaque
    key = ink.view('>u4').ravel()
    if rule:
        swatches = np.array([int(c+'01', 16) for c in rule['colours']], dtype='u4')
        clear = np.isin(key[faces[:, 0]], swatches)
        if 'ranges' in rule:
            surveyed = np.zeros(len(faces), bool)
            for start, end in rule['ranges'][0]:
                surveyed[start:end] = True
            clear &= surveyed
        opaque &= ~clear
    if uid in POOLS:
        code, x0, z0, x1, z1, y0, y1 = POOLS[uid]
        x, y, z = (xyz.astype('f8') + row['origin']).T
        normal_y = np.frombuffer(data, 'i1', 3*len(xyz), 8+16*len(xyz))[1::3]
        water = ((key == code) & (normal_y == 127) &
                 (x >= x0-.01) & (x <= x1+.01) & (z >= z0-.01) & (z <= z1+.01) &
                 (y >= y0-.001) & (y <= y1+.001))
        opaque &= ~water[faces].all(axis=1)
    return opaque


def prop_faces(row, xyz, faces, ink):
    # Keep opaque window simulations and the entire vegetation canopy.
    # Only clear panes use 0x81. Tags 6 and 7 are water, foam and spray.
    key = ink.view('>u4').ravel()
    opaque = ~np.isin(ink[:, 3], [6, 7, 0x81])
    # Village | Cascade also labels the untagged jets and Hampton ripples.
    opaque &= key != 0x90a1a600
    # src/campus-flag.js removes only the cloth, not its stand or halyard.
    if row['id'].split('/')[-1].startswith('2_'):
        x, y, z = xyz.T
        cloth = ((x > -172.71) & (x < -169.29) & (y > 105.16) & (y < 108.03) &
                 (z > -232.94) & (z < -230.33) &
                 ((key == 0xa60f1405) | (key == 0xadaba600)))
        opaque &= ~cloth
    return opaque[faces[:, 0]]


def optical_palette(row, finish):
    """Match bounce.unpack after filtering, including the night emitter flag."""
    color = finish[:, :3].copy()
    emitter = finish[:, 3] == 1
    color[emitter] = [55, 69, 78]
    metal = finish[:, 3] == 2
    color[metal] = np.round(color[metal]*.69).astype('u1')
    if row['kind'] == 'prop' and emitter.any():
        ids = np.flatnonzero(emitter)
        r, g, b = finish[ids, :3].astype('u4').T
        emitter[ids] &= ~np.isin((r << 16) | (g << 8) | b, HARDWARE)
    channel = WINDOWS['channel'].get(row.get('code'))
    if channel:
        emitter |= np.all(finish == list(bytes.fromhex(channel)), axis=1)
    return np.column_stack((color, emitter.astype('u1'))) if emitter.any() else color
