"""Pack a completed bake into per-mesh, range-addressable WebP files.

    python -B tools/campus/atlas_bundle.py path/to/out path/to/new-version

The ordinary index.bin and uv-*.bin retain their v1 formats. bundles.bin
is a separate gzip JSON index with version 1 and a meshes list. Each entry
is [base, packSizes, pages]. A page is [local, pack, offset, skyBytes,
sunBytes, goldBytes, nightBytes]. All offsets are zero-based within
<base>/pack-<pack>.bin. There is no file header or padding. For daylight,
request bytes=offset-(offset+skyBytes+sunBytes-1). If the server returns
the full file, use the same offsets against its body.
"""
import argparse
import json
from pathlib import Path

if __package__:
    from . import publish_lightmaps as v1
else:
    import publish_lightmaps as v1


PACK_BYTES = 1024 * 1024


def bundle_blobs(row, blobs):
    """Convert v1.read_unit's verified bytes to (bundle row, basename -> bytes)."""
    v1.groups(row)
    _, base, uv_count, regions = row
    prefix = f'v1/{base}/'
    files = {f'uv-{i}.bin': blobs[f'{prefix}uv-{i}.bin'] for i in range(uv_count)}
    sizes, pages = [], []
    buf = bytearray()

    def flush():
        files[f'pack-{len(sizes)}.bin'] = bytes(buf)
        sizes.append(len(buf))
        buf.clear()

    # Start a new file only between pages. Requesting sky and any one
    # lighting condition never requires fetching two different files.
    for region in regions:
        local = region[0]
        layers = []
        for key, count in zip(v1.LAYERS, region[7:]):
            layers.append(b''.join(blobs[f'{prefix}{local}-{key}-{i}.bin'] for i in range(count)))
        lengths = list(map(len, layers))
        size = sum(lengths)
        v1.check(size <= PACK_BYTES, f'Page {base}/{local} exceeds a 1 MiB bundle')
        if len(buf) + size > PACK_BYTES:
            flush()
        pages.append([local, len(sizes), len(buf), *lengths])
        for layer in layers:
            buf.extend(layer)
    flush()
    return [base, sizes, pages], files


def validate_manifest(rows):
    """Reject duplicate pages, holes and invalid ranges in either index format."""
    seen = set()
    for base, sizes, pages in rows:
        v1.check(v1.positive(base) and base not in seen and sizes and pages, 'Invalid bundle row')
        seen.add(base)
        v1.check(all(v1.positive(n) and n <= PACK_BYTES for n in sizes), 'Invalid bundle size')
        used = [0] * len(sizes)
        ids = set()
        for local, pack, offset, *lengths in pages:
            v1.check(type(local) is int and 0 <= local < v1.SPAN and local not in ids,
                     f'Invalid page number for bundle {base}')
            ids.add(local)
            v1.check(type(pack) is int and 0 <= pack < len(sizes)
                     and type(offset) is int and offset == used[pack]
                     and len(lengths) == 4 and all(map(v1.positive, lengths)),
                     f'Invalid byte range for page {base}/{local}')
            used[pack] += sum(lengths)
        v1.check(used == sizes, f'Inconsistent file sizes for bundle {base}')


def encode_manifest(rows):
    rows = list(rows)
    validate_manifest(rows)
    return v1.encode(rows)


def write_manifest(path, rows):
    """Atomically expose the byte ranges after the files are in place."""
    v1.replace(Path(path), encode_manifest(rows))


def pack_mesh(source_dir, dest_dir, row):
    """Stage one completed mesh. Both directories include the numeric base."""
    source, dest = Path(source_dir), Path(dest_dir)
    v1.plain(source, folder=True)
    marker = source / 'done.json'
    v1.plain(marker)
    v1.check(json.loads(marker.read_bytes()) == row, 'Completion marker mismatch')
    blobs = v1.read_unit(source, row, v1.MAX_BATCH)
    v1.check(json.loads(marker.read_bytes()) == row, 'Completion marker changed')
    entry, files = bundle_blobs(row, blobs)
    v1.check(dest.name == str(row[1]) and dest.resolve() != source.resolve(),
             'Expected a separate destination directory for this base')
    dest.mkdir(parents=True, exist_ok=True)
    v1.plain(dest, folder=True)
    v1.check({p.name for p in dest.iterdir()} <= files.keys(), 'Unexpected destination files')
    for name, data in files.items():
        path = dest / name
        if path.exists():
            v1.plain(path)
            v1.check(path.read_bytes() == data, f'Conflicting bundle file {path}')
        else:
            v1.replace(path, data)
    return entry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Bake output containing <base>/done.json')
    parser.add_argument('dest', type=Path, help='Separate local staging directory')
    args = parser.parse_args()
    source, dest = args.source.resolve(), args.dest.resolve()
    v1.check(not (source.is_relative_to(dest) or dest.is_relative_to(source)),
             'Staging directory and bake must be separate')
    rows, bundles = [], []
    for folder in sorted((p for p in source.iterdir() if p.name.isdecimal()), key=lambda p: int(p.name)):
        marker = folder / 'done.json'
        if not marker.exists():
            continue
        v1.plain(folder, folder=True)
        v1.plain(marker)
        row = json.loads(marker.read_bytes())
        bundles.append(pack_mesh(folder, dest / folder.name, row))
        rows.append(row)
    v1.check(rows, 'No completed meshes')
    index = v1.encode(rows)
    v1.decode(index)  # Check global ID and virtual page uniqueness.
    write_manifest(dest / 'bundles.bin', bundles)
    v1.replace(dest / 'index.bin', index)
    print(json.dumps(dict(meshes=len(rows), pages=sum(len(r[2]) for r in bundles),
                          packs=sum(len(r[1]) for r in bundles),
                          webp_bytes=sum(sum(r[1]) for r in bundles))))


if __name__ == '__main__':
    main()
