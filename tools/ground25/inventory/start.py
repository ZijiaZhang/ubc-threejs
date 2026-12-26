"""Step 1: the files of the commit, the list of them (files.json) and the shown ground of the whole campus."""
from lib import *


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    if not (SITE/'done').exists():
        want = ['public/'+p for p in ('ground', 'props', 'trees/cells', 'trees/mall.json', 'beds', 'buildings', 'places.json', 'finishes/street-lamps.json',
                                      'finishes/lamp-depth.bin', 'rooms', 'beaty', 'shore/index.json', 'shore/ground')]+['src']
        SITE.mkdir(exist_ok=True)
        pack = TMP/'start.tar'
        subprocess.run(['git', '-C', str(ROOT), 'archive', '-o', str(pack), START, *want], check=True)
        import tarfile
        with tarfile.open(pack) as t:
            t.extractall(SITE, filter='data')
        pack.unlink()
        (SITE/'done').write_text(START)
    code = (f"import {{files, shared}} from '{(TOOL/'area.mjs').as_uri()}'; import fs from 'node:fs';"
            f"fs.writeFileSync({json.dumps(str(OUT/'files.json'))}, JSON.stringify({{...files({ALL}), shared}}))")
    subprocess.run(['node', '--input-type=module', '-e', code], check=True)
    f = lists()
    print({k: len(v) for k, v in f.items()})
    subprocess.run(['node', str(TOOL/'shape.mjs'), str(TMP/'ground'), str(SITE/'public'), json.dumps(ALL), '0'], check=True)


if __name__ == '__main__':
    main()
