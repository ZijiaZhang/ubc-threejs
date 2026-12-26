"""Step 3b: names for triangles that were changed after the export. An older version of the same file
with the same number of triangles still has the old corners at the same places of its index."""
from lib import *

if __name__ == '__main__':
    d = dict(np.load(TMP/'lost.npz'))
    F, K, KP = lists()['props'], load('keys'), load('key_piece')
    names, po = json.loads((OUT/'names.json').read_text(encoding='utf8')), load('piece_object')
    first, P = load('tri_first'), load('tri_piece', None)
    git = lambda *a: subprocess.run(['git', '-C', str(ROOT), *a], check=True, capture_output=True).stdout
    left = 0
    for k in np.unique(d['of']):
        t, path = d['tri'][d['of'] == k], F[k]['path']
        m = first[k+1]-first[k]
        found = np.full(len(t), -1)
        for c in git('log', '--format=%h', START, '--', 'public/'+path).decode().split()[1:]:
            try:
                b = git('show', f'{c}:public/{path}')
            except subprocess.CalledProcessError:
                continue
            q, _, _, i = tile(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b)
            if len(i) != m:
                continue
            h = hashes(q[i[t]])
            j = np.minimum(np.searchsorted(K, h), len(K)-1)
            found = np.where((found < 0) & (K[j] == h), KP[j], found)
            if (found >= 0).all():
                break
        P[first[k]+t] = found
        left += int((found < 0).sum())
        u, n = np.unique(po[found[found >= 0]], return_counts=True)
        print(path, len(t), 'triangles, without a name', int((found < 0).sum()), {names[a]: int(b) for a, b in zip(u, n)})
    save('tri_piece2', P)
    print('left', left)
