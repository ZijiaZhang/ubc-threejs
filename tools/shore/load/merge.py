"""Join the manifests of the shore packages into public/shore/index.json.

    python tools/shore/load/merge.py [site root]

Every package writes public/shore/<name>/manifest.json (name = ground, things,
built, woods) with whatever its module needs; paths in it are relative to
public/shore. The page gets them as ctx.manifest. The index adds the size and the
first 8 letters of the sha1 of every file, which the loader puts behind the address.
manifest.json itself is not asked for by the page. Run it after every export.
"""
import hashlib, json, os, sys

root = os.path.join(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', '..', '..', 'public'), 'shore')
root = os.path.abspath(root)
PACKAGES = ('ground', 'things', 'built', 'woods')
index = {'version': 1, 'files': {}}
for name in PACKAGES:
    path = os.path.join(root, name, 'manifest.json')
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            index[name] = json.load(f)
for folder, _, names in sorted(os.walk(root)):
    for name in sorted(names):
        file = os.path.relpath(os.path.join(folder, name), root).replace(os.sep, '/')
        if file == 'index.json' or name == 'manifest.json' or name.endswith(('.part', '.tmp')):
            continue
        with open(os.path.join(folder, name), 'rb') as f:
            data = f.read()
        index['files'][file] = [len(data), hashlib.sha1(data).hexdigest()[:8]]
# Tiles of the strip as [i, j, i, j, ...] of 128 m: those of the ground, or the plan's.
tiles = sorted({(t[0], t[1]) for t in index.get('ground', {}).get('tiles', [])}, key=lambda t: t[::-1])
if tiles:
    index['strip'] = [v for t in tiles for v in t]
else:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'strip.json')) as f:
        index['strip'] = json.load(f)
part = os.path.join(root, 'index.json.%d.part' % os.getpid())
with open(part, 'w', encoding='utf-8', newline='\n') as f:
    json.dump(index, f, separators=(',', ':'), ensure_ascii=False)
os.replace(part, os.path.join(root, 'index.json'))
total = {}
for file, (size, _) in index['files'].items():
    total[file.split('/')[0]] = total.get(file.split('/')[0], 0) + size
print('index.json', os.path.getsize(os.path.join(root, 'index.json')), 'bytes;', len(index['files']), 'files', total)
