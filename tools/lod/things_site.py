"""The street objects as they are published: which triangles of props/ belong to which object of the export.

The tiles were changed after the export (heights, new steps, moved things), so everything is read from
them. The inventory of tools/ground25 knows the object of every corner; the number and order of corners
did not change since."""
import gzip
import json
import os
from pathlib import Path
import sys

os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/'things25'), str(HERE.parent/'ground25')]
import codec


def linear(c):
    return (np.asarray(c, 'f8')/255)**2.2


def swatch(c):
    return np.rint(255*np.clip(c, 0, 1)**(1/2.2)).astype('u1')


class Objects:
    """layers: folders like public/, the first that has a file wins. inventory: its folder. work: for what is kept between runs.
    taken: the list of tools/lod-small, triangles that went out of these tiles into the pool of the small things"""

    def __init__(self, layers, inventory, work, taken=None):
        self.layers, self.inventory, self.work = [Path(p) for p in layers], Path(inventory), Path(work)
        self.names = json.loads((self.inventory/'names.json').read_text(encoding='utf8'))
        self.number = {n: i for i, n in enumerate(self.names)}
        self.files = json.loads((self.inventory/'things.json').read_text(encoding='utf8'))['files']
        self.work.mkdir(parents=True, exist_ok=True)
        flat = self.work/'corner-object.u2'
        if not flat.exists():
            piece = np.frombuffer(gzip.open(self.inventory/'corner-piece.bin.gz').read(), '<u4')
            object_of = np.load(self.inventory/'w/pieces.npz')['object']
            np.where(object_of < 0, 65535, object_of).astype('<u2')[piece].tofile(flat)
            piece.tofile(self.work/'corner-piece.u4')
        self.of = np.memmap(flat, '<u2', 'r')
        self.piece = np.memmap(self.work/'corner-piece.u4', '<u4', 'r')
        self.taken = {}
        if taken:
            z = np.load(taken)
            order = np.argsort(z['tile'], kind='stable')
            at = np.searchsorted(z['tile'][order], np.arange(len(z['tiles'])+1))
            self.taken = {str(t): z['face'][order[at[k]:at[k+1]]] for k, t in enumerate(z['tiles'])}

    def file(self, path):
        for p in self.layers:
            if (p/path).is_file():
                return p/path
        raise FileNotFoundError(path)

    def tile(self, k):
        """corners, colour with kind, normals, triangles, object and piece of the corners"""
        f = self.files[k]
        t = codec.Tile(gzip.decompress(self.file(f['path']).read_bytes()))
        if t.n != f['corners']:
            raise ValueError(f"{f['path']} has other corners than the inventory")
        at = slice(f['first'], f['first']+f['corners'])
        return t.xyz, t.rgba, t.ns, t.index, self.of[at], self.piece[at]

    def index(self):
        """files of every object"""
        kept = self.work/'files-of-object.npz'
        if not kept.exists():
            rows = []
            for k, f in enumerate(self.files):
                rows.append(np.unique(self.of[f['first']:f['first']+f['corners']]).astype('i8')*65536+k)
            rows = np.sort(np.concatenate(rows))
            np.savez(kept, rows=rows)
        rows = np.load(kept)['rows']
        self.first, self.member = np.searchsorted(rows, np.arange(len(self.names)+1)*65536), rows % 65536

    def object(self, name, tiles=None):
        """triangles (n,3,3), colour with kind (n,4), normals (n,3,3), layer (n) and piece (n) of one object"""
        if not hasattr(self, 'first'):
            self.index()
        o, out = self.number[name], []
        for k in self.member[self.first[o]:self.first[o+1]]:
            if tiles is not None and k in tiles:
                xyz, rgba, ns, index, of, piece = tiles[k]
            else:
                xyz, rgba, ns, index, of, piece = self.tile(k)
                if tiles is not None:
                    tiles[k] = xyz, rgba, ns, index, of, piece
            m = of[index[:, 0]] == o
            gone = self.taken.get(self.files[k]['path'])
            if gone is not None:
                m[gone] = False
            i = index[m]
            layer = int(self.files[k]['path'].split('/')[-1].split('_')[0])
            out.append((xyz[i], rgba[i[:, 0]], ns[i], np.full(len(i), layer), piece[i[:, 0]]))
        return tuple(np.concatenate(v) for v in zip(*out))
