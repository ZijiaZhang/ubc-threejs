"""Called by one.sh:  python steps/one.py <A..H> <OUT> <site[;site]> <id> [<id> ..]
Copies the files of the finished site around the new things into OUT/live and writes OUT/local.json, the settings
for area.sh: OUT/live is the present site, and the list holds nothing but the things named."""
import shutil
from lib import *
sys.path.insert(1, str(HERE.parent))
from area import needed

area, out, sites, *ids = sys.argv[1:]
out, sites = Path(out).resolve(), [Path(s) for s in sites.split(';')]
LOCAL['only'] = ids
if {q['id'] for q in measured() if q['area'] == area and q['use'].startswith('build')} != set(ids):
    raise SystemExit(f'not in the list of area {area}, or left out: {ids}')
shutil.rmtree(out, ignore_errors=True)
size, miss = 0, []
box, names = needed(area)
for f in sorted(names | {'ground/cells/laid.bin', 'props/paving.bin'}):
    a, b = next((s/f for s in sites if (s/f).exists()), None), out/'live'/f
    if a is None:
        miss.append(f)
        continue
    b.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(a, b)
    size += b.stat().st_size
(out/'run'/'public').mkdir(parents=True)                         # no new ground
(out/'local.json').write_text(json.dumps({**LOCAL, 'present': (out/'live').as_posix()}, indent=1), encoding='utf8')
print(area, 'box', [round(v) for v in box], len(names), 'files', round(size/1e6, 1), 'MB', *(['not on the site:', *miss] if miss else []))
