"""A row in thinned.bin for every tile that differs from a release (or had one there) and has none: those that only got flat paving. The
page then asks for them under a new address, and nobody gets an old tile from the cache with a new table. The row holds
the number of corners and no gap. The word of the list is made from what all these files hold.

    python address.py <newest;...;public> <public of the release> <public that gets props/thinned.bin>

After paving and planting, as the last step."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct

from street import *           # noqa: F401,F403
from light import thinned


def make(after, before, out):
    A, B, S = Site(before), Site(after), hashlib.sha1()
    was = {f['path']: k for k, f in enumerate(A.tiles())}
    left = [was[f['path']] for f in B.tiles() if f['path'] in was]
    assert left == sorted(left), 'the tiles are in another order than in the release'
    print('tiles', len(B.tiles()), 'of', len(was), 'in the release, new ones', len(B.tiles())-len(left))
    thin, had, new = thinned(B), thinned(A), 0
    for f in B.tiles():
        a, b = A.file(f['path']) if f['path'] in was else None, B.file(f['path'])
        now = b.read_bytes()
        if a and (a == b or a.read_bytes() == now):
            assert f['id'] not in thin or f['id'] in had, f['id']+': a row for a tile as in the release'
            # without its row it would go back to the address that an older state had
            if f['id'] not in had or f['id'] in thin:
                continue
        n, t = struct.unpack_from('<I', gzip.decompress(now))[0], thin.get(f['id'])
        if t is None:
            thin[f['id']] = [n]
            new += 1
        else:
            assert t[0]-sum(t[2::2]) == n, f['id']+': the row does not fit'
        S.update(f['id'].encode()+hashlib.sha1(now).digest())
    text = json.dumps(thin, separators=(',', ':')).encode()
    S.update(text)
    word = S.hexdigest()[:8]
    file = Path(out)/'props/thinned.bin'
    file.write_bytes(gzip.compress(b'{"version":"'+word.encode()+b'","gaps":true,"tiles":'+text+b'}', 9, mtime=0))
    print('rows', len(thin), 'new ones without gaps', new, 'word', word, 'bytes', file.stat().st_size)


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ('after', 'before', 'out'):
        a.add_argument(k)
    a = a.parse_args()
    make(a.after, a.before, a.out)
