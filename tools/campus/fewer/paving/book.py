"""Tiles as the steps see them, and what a step takes out of and puts into one."""
from collections import OrderedDict

import numpy as np


class Page:
    def __init__(self, site, name):
        tile = self.tile = site.tile(name)
        self.pos, self.ink, self.normal, self.faces = tile.pos, tile.ink, tile.normal, tile.faces
        light = site.uv(name, tile)
        self.base = self.files = self.uv = self.source = None
        self.lit = self.faces           # the faces with the copies of corners at a seam of the light
        if light:
            self.base, self.files, self.uv, self.source, self.lit = light


class Book:
    """The last hundred tiles that were asked for, by their number in site.names."""

    def __init__(self, site, room=100):
        self.site, self.room, self.kept = site, room, OrderedDict()
        self.tier = [int(name[0]) for name in site.names]

    def __getitem__(self, i):
        page = self.kept.pop(i, None) or Page(self.site, self.site.names[i])
        self.kept[i] = page
        if len(self.kept) > self.room:
            self.kept.popitem(False)
        return page


class Edit:
    """For one tile: faces that go, corners and faces that come, and faces between corners that are there."""

    def __init__(self):
        self.drop, self.keep, self.n = [], [], 0
        self.pos, self.ink, self.normal, self.uv, self.edges, self.faces = [], [], [], [], [], []

    def add(self, points, ink, normal, uv, edges, faces):
        self.pos.append(np.rint(np.asarray(points)*8192).astype('i4'))
        self.ink.append(ink)
        self.normal.append(normal)
        self.uv.append(np.full((len(points), 2), 65535, 'i4') if uv is None else uv)
        self.edges.append(edges)
        self.faces.append(np.asarray(faces)+self.n)
        self.n += len(points)

    def pack(self):
        """Plain arrays, to hand over to another process."""
        both = lambda a, shape, kind: np.concatenate(a).astype(kind) if a else np.zeros(shape, kind)
        return dict(drop=both(self.drop, 0, 'i4'), keep=both(self.keep, (0, 3), 'i4'), pos=both(self.pos, (0, 3), 'i4'),
                    ink=both(self.ink, (0, 4), 'u1'), normal=both(self.normal, (0, 3), 'i1'), uv=both(self.uv, (0, 2), 'u2'),
                    edges=both(self.edges, (0, 4), 'u2'), faces=both(self.faces, (0, 3), 'i4'))
