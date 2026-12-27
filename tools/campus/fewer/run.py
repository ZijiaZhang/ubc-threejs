"""All steps one after another, for any state of the street tiles. See README.md.

    python run.py <public;public ...> <ubc-lightmaps/v2> <inventory> <props-cache> <work> <out>"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k, h in (('layers', 'folders like public/, the first that has a file wins'), ('light', 'the baked light'), ('inventory', 'tools/ground25: which triangle belongs to which model'),
                 ('export', 'the models as exported, for their names and materials'), ('work', 'own folder, about 3.5 GB'), ('out', 'gets public/ with the changed files only')):
        a.add_argument(k, help=h)
    a.add_argument('--from', dest='start', default='find', choices=['find', 'gather', 'solids', 'stand', 'work', 'pack', 'check'], help='begin with this step; what comes before is in the work folder')
    a.add_argument('--learn', help='the tiles that the inventory was made for, when the input is another state')
    a.add_argument('--levels', action='store_true', help='find out again how freely the leaves of each model may be cut, about an hour and a half')
    a.add_argument('--compare', action='store_true', help='also draw every model before and after, about 40 minutes')
    a = a.parse_args()
    w, after = a.work, f'{a.out}/public;{a.layers}'
    Path(w).mkdir(parents=True, exist_ok=True)
    f = Path(w)/'swatches.json'
    if not f.exists():
        src = (HERE.parents[2]/'src/hedge-swatches.js').as_uri()
        code = f"import {{hedgeSwatches as h,leafSwatches as l}} from '{src}'; console.log(JSON.stringify({{hedge:[...h],leaf:[...l]}}))"
        f.write_text(subprocess.run(['node', '--input-type=module', '-e', code], check=True, capture_output=True, text=True).stdout)
    steps = [('find', [a.learn or a.layers, a.inventory, a.export, w]), ('gather', [a.layers, w]), ('solids', [a.layers, w]), ('stand', [a.layers, w]), ('work', [w, a.light]),
             ('pack', [a.layers, a.light, w, a.out]), ('check', [a.layers, after, a.light, w])]
    if a.levels:
        steps.insert(4, ('levels', [a.layers, a.light, w]))
    if a.compare:
        steps.append(('compare', [a.layers, after, w, f'{w}/look']))
    begin = [s for s, _ in steps].index(a.start)
    for name, args in steps[begin:]:
        t = time.time()
        print('----', name, flush=True)
        subprocess.run([sys.executable, '-X', 'utf8', str(HERE/f'{name}.py'), *args], check=True)
        print('----', name, round(time.time()-t), 's', flush=True)


if __name__ == '__main__':
    main()
