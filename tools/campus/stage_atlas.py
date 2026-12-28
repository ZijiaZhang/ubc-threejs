"""Validate a complete campus bake and stage the offline distribution.

    python -B tools/campus/stage_atlas.py <workdir> [--version 3] [--public DIR] [--verify-only]

The version is the number of the folder in ubc-lightmaps: 2 has 5 cm cells, 3 has
15 cm cells, 4 is 3 after the ground repair of 2026-12-27. The format of all is the same. --public is the site data that was
baked, if the job has no snapshot/public; only beaty/ is read from it.
The only distribution files are bundled/BonesLight.bin and bundled/v<version>/.
The index is published locally last. Each mesh's first four fields retain
the original region records, followed by [packSizes, pageRows]. See
atlas_bundle.py for the byte ranges. Rerunning never rewrites matching files.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

if __package__:
    from . import atlas_bundle as bundle, pack_vertex_light as bones
    from . import publish_lightmaps as v1
else:
    import atlas_bundle as bundle
    import pack_vertex_light as bones
    import publish_lightmaps as v1

check = v1.check


def read(path):
    v1.plain(path)
    return json.loads(path.read_bytes())


def names(folder):
    v1.plain(folder, folder=True)
    return {p.name for p in folder.iterdir()}


def inventory(work):
    queue = read(work / 'queue.json')
    progress = read(work / 'progress.json')
    check(queue and progress['errors'] == [] and
          all(type(progress[k]) is int and progress[k] >= 0 for k in ('done', 'empty', 'total')) and
          progress['done'] + progress['empty'] == progress['total'] == len(queue),
          'Bake is incomplete or has errors')
    folders = {str(base) for base, _ in queue}
    check(len(folders) == len(queue) == len({r['id'] for _, r in queue}), 'Duplicate base or mesh')
    check(names(work / 'out') == names(work / 'state') == folders, 'Bake folders differ from queue')
    rows = []
    for base, mesh in queue:
        check(v1.positive(base) and (base - 1) % v1.SPAN == 0 and base <= v1.SPAN * 65535,
              f'Invalid mobile atlas slot for {base}')
        folder, meta = (work / key / str(base) for key in ('out', 'state'))
        v1.plain(folder, folder=True)
        v1.plain(meta, folder=True)
        if (meta / 'empty').exists():
            v1.plain(meta / 'empty')
            check((meta / 'empty').read_bytes() == mesh['id'].encode() and not names(folder)
                  and names(meta) == {'empty'}, f'Invalid empty mesh {base}')
            continue
        row = read(folder / 'done.json')
        v1.groups(row)
        check(row[:2] == [mesh['id'], base], f'Wrong mesh at {base}')
        summary = read(meta / 'summary.json')
        check(summary['id'] == row[0] and summary['base'] == base and summary['pages'] == len(row[3])
              and all(v1.positive(summary[k]) for k in ('triangles', 'charts', 'bytes', 'points')),
              f'Inconsistent summary for {base}')
        rows.append(row)
    check(len(rows) == progress['done'], 'Wrong number of completed receivers')
    check(any(row[0] == 'beaty/Bones' for row in rows), 'Missing whale skeleton')
    return rows, progress


def digest(blobs):
    h = sha256()
    for key in sorted(blobs):
        h.update(key.encode() + b'\0')
        h.update(len(blobs[key]).to_bytes(4, 'little'))
        h.update(blobs[key])
    return h.hexdigest()


def source_bytes(folder, row, previous):
    # A checkpoint only saves the WebP decompression. Even after an
    # interruption every range is compared against the original bytes.
    if previous:
        blobs = {}
        for key, count in v1.groups(row):
            for i in range(count):
                name = f'{key}-{i}.bin'
                path = folder / name
                check(0 < v1.plain(path) <= v1.PART, f'Invalid size for {path}')
                blobs[f'v1/{row[1]}/{name}'] = path.read_bytes()
        check(len(names(folder)) == len(blobs) + 1 and digest(blobs) == previous,
              f'Source changed after verification for {row[1]}')
        return blobs, previous
    blobs = v1.read_unit(folder, row, v1.MAX_BATCH)
    return blobs, digest(blobs)


def stage_file(path, data, scratch):
    if not path.exists() and scratch:
        # Keep interrupted temporary writes outside the distribution.
        temp = scratch / (path.parent.name + '-' + path.name)
        temp.write_bytes(data)
        temp.replace(path)
    check(v1.plain(path) == len(data) and path.read_bytes() == data,
          f'Staged file differs from bake: {path}')


def stage_mesh(work, dest, row, scratch, previous):
    _, base, uv_count, regions = row
    source, meta, target = (root / str(base) for root in (work / 'out', work / 'state', dest))
    blobs, checksum = source_bytes(source, row, previous)
    check(read(source / 'done.json') == row, f'Completion marker changed for {base}')
    (_, sizes, pages), files = bundle.bundle_blobs(row, blobs)
    summary = read(meta / 'summary.json')
    signature = uv_bytes = points = 0
    for i in range(uv_count):
        key = f'uv-{i}.bin'
        check(files[key] == blobs[f'v1/{base}/{key}'], f'Bad UV part at {base}/{key}')
        signature = zlib.crc32(files[key], signature)
        uv_bytes += len(files[key])
    for region, page in zip(regions, pages, strict=True):
        local = region[0]
        saved = read(meta / f'{local}.json')
        check(saved['entry'] == region and saved['signature'] == signature
              and saved['sizes'] == page[3:] and v1.positive(saved['samples']),
              f'Inconsistent page or UV signature at {base}/{local}')
        points += saved['samples']
    check(summary['points'] == points and summary['bytes'] == sum(sizes) + uv_bytes,
          f'Incorrect sample or byte totals for {base}')
    if scratch:
        target.mkdir(exist_ok=True)
    check(names(target) <= files.keys(), f'Unexpected files in {target}')
    for name, data in files.items():
        stage_file(target / name, data, scratch)
    # Independently exercise the reader's offsets, including multi-part WebPs.
    for region, (local, pack, offset, *lengths) in zip(regions, pages, strict=True):
        data = memoryview(files[f'pack-{pack}.bin'])
        check(local == region[0], 'Page order changed')
        for key, count, length in zip(v1.LAYERS, region[7:], lengths, strict=True):
            end = offset + length
            for i in range(count):
                part = blobs[f'v1/{base}/{local}-{key}-{i}.bin']
                check(data[offset:offset + len(part)] == part, f'Bad range at {base}/{local}/{key}')
                offset += len(part)
            check(offset == end, f'Bad layer length at {base}/{local}/{key}')
    return [*row, [sizes, pages]], checksum, points, uv_bytes


def stage(work, verify_only=False, version=3, public=None):
    work = Path(work).resolve()
    rows, progress = inventory(work)
    if public is None:
        public = work / 'snapshot/public' if (work / 'snapshot/public').exists() else bones.PUBLIC
    name = f'v{version}'
    root = work / 'bundled'
    dest = root / name
    if not verify_only:
        root.mkdir(exist_ok=True)
        v1.plain(root, folder=True)
        dest.mkdir(exist_ok=True)
    check(names(root) <= {name, 'BonesLight.bin'}, 'Unexpected distribution files')
    check(names(dest) <= {'index.bin', *(str(row[1]) for row in rows)}, f'Unexpected {name} entries')
    cache = work / f'stage-{name}-checksums.json'
    verified = read(cache) if not verify_only and cache.exists() else {}
    meshes = []
    total_points = total_uv = 0
    with (nullcontext() if verify_only else TemporaryDirectory(dir=work)) as temp:
        scratch = Path(temp) if temp else None

        def handle(row):
            return stage_mesh(work, dest, row, scratch, verified.get(str(row[1])))

        with ThreadPoolExecutor(max_workers=3) as pool:
            # Bound queued work so a bad input or Ctrl-C cannot leave the
            # executor waiting for the entire campus to finish.
            for start in range(0, len(rows), 100):
                for mesh, checksum, points, uv in pool.map(handle, rows[start:start + 100]):
                    meshes.append(mesh)
                    verified[str(mesh[1])] = checksum
                    total_points += points
                    total_uv += uv
                if scratch:
                    v1.replace(cache, json.dumps(verified, separators=(',', ':')).encode())
                print(f'Verified {len(meshes)}/{len(rows)} receivers', file=sys.stderr, flush=True)
        bundle.validate_manifest([m[1], *m[4]] for m in meshes)
        base = next(r[1] for r in rows if r[0] == 'beaty/Bones')
        vertex = bones.encode(work / 'out' / str(base), public)
        stage_file(root / 'BonesLight.bin', vertex, scratch)
        check(progress == read(work / 'progress.json'), 'Bake changed during staging')
        doc = dict(version=version, meshes=meshes)
        raw = json.dumps(doc, separators=(',', ':'), allow_nan=False).encode()
        index = gzip.compress(raw, compresslevel=6, mtime=0)
        stage_file(dest / 'index.bin', index, scratch)
    return dict(meshes=len(rows), empty=progress['empty'], points=total_points,
                pages=sum(len(m[3]) for m in meshes), packs=sum(len(m[4][0]) for m in meshes),
                webp_bytes=sum(sum(m[4][0]) for m in meshes), uv_bytes=total_uv,
                index_bytes=len(index), bones_bytes=len(vertex))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workdir', type=Path)
    parser.add_argument('--verify-only', action='store_true', help='Recheck every input and staged file')
    parser.add_argument('--version', type=int, choices=(2, 3, 4), default=4)
    parser.add_argument('--public', type=Path)
    args = parser.parse_args()
    result = stage(args.workdir, args.verify_only, args.version, args.public)
    if not args.verify_only:
        # Keep the mobile manifest beside the staged data. Replacing the live
        # table before publishing the new UVs would mix two versions.
        work = args.workdir.resolve()
        packer = Path(__file__).resolve().parents[1] / 'pack-ios-atlas.mjs'
        subprocess.run(['node', str(packer), str(work / f'bundled/v{args.version}/index.bin'),
                        str(work / 'mobile')], check=True, stdout=sys.stderr)
    print(json.dumps(result))
