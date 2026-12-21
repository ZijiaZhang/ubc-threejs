"""Extract outdoor path-light lenses from the current Blender evaluation.

Run python tools/campus/lamps.py after export_props.py and export_ground.py.
Rows: [x, y, z, height above terrain, lens radius, type] in Three.js metres.
y is the underside of the diffuser. Types: globe 0, disc 1, flat head 2,
low path light 3. Lights are model positions, not a field survey.
"""
import gzip
import json
from pathlib import Path
import struct

import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "test-results/modular"
OUT = DATA / "raw/finishes/street-lamps.json"

# The same materials appear on walls, signs, bollard reflectors, emergency
# call stations and roof lights. Match both the mesh and its material slot.
SHARED = {
    "West Mall | Road paint": ("West Mall | Lamps and fittings",),
    "Stores | White enamel": ("Stores | Service furniture",),
    "Southern | Ivory enamel": ("Toronto | Stop plates and streetlights",),
    "Marine porch | Warm lens": ("Marine porch | Exterior light fittings",),
    "Field | earth lens": ("Field | Earth Sciences",),
    "CGPH | Warm glass": ("CGPH | Garden lanterns",),
    "CHAN | Paving": ("Carey grounds | Low path lights",),
    "Street | Reflector": ("Main Mall | Disc luminaire", "N Mall | Pedestrian light",
                           "S Mall | Pedestrian light", "West walk | Pedestrian light"),
    "Garden | Dial": ("Plaza | pedestrian lights",),
    "Southern | Lamp glass": ("Southern | Diffusers",),
    "Main Mall survey | Opal": ("MM walk | Walk light", "MM walk | Greenway lantern"),
    "Transit walk | Opal": ("Walk | Roundabout lantern", "Walk | Twin arm trolley standard",
                            "Walk | Opal garden column"),
    "Field | opal": ("Field | Hawthorn lantern", "Field | Walter Gage Tallwood parking lamp",
                     "Field | Barber East Mall crossing and forecourt"),
    "Village | Lamp": ("Village | Shrum lamp and cycle stands",),
    "Barber | Opal": (
        "BIOC | Court timber seats and low luminaires", "Buchanan approach | Globe standard",
        "Focal | Lights benches and hoops", "FBIC | Lamps, wayfinding",
        "FRWO | Court furniture", "HENN | Opaline globes", "MSL | Globe lamps and hydrant",
        "NRC | Silver guard rails and shielded lamps", "ROSE | Groundcover",
        "WLIB | Street corner marker and path lights", "STJN | HospiceWalkMall Lights",
        "RXPL | Circular pavement lights and bollards", "Bus Island | Cable lighting",
    ),
}

# Only confirmed outdoor fittings. In particular, the help point and the
# crosswalk signs use the exact same opal as the neighbouring standards.
OPAL = (
    "Lamp globes", "Acorn lamp glass", "Opal lamps", "Opal lanterns", "Glass globes",
    "Glass diffusers", "Light diffusers", "Opal glass", "Frosted bowls", "Opal lenses",
    "Lamp lens", "Campus lighting and signposts", "Posts and luminaires",
    "Boulevard lights", "Walk lamps", "Street poles and hydrants", "Diffuser rings and globes",
    "Twin light standards and hydrants", "Pedestrian posts and banners",
    "Court · disc lamps", "Hoops, paired path lamps",
    "Recessed lights and path posts", "Hospital Lane and four way stop",
    "Projectors and housings",
)


def lenses():
    folder = DATA / "props-cache"
    source = json.loads((folder / "site.json").read_bytes())
    materials = [item[0] for item in source["materials"]]
    eligible = np.array([m in SHARED or m == "Southern | Opal globe" for m in materials])
    raw = np.memmap(folder / "site.raw", mode="r", dtype="u1")
    start = 0
    for name, vertices, count, tint in source["objects"]:
        a = start + 12*vertices
        b = a + 21*count
        xyz = raw[start:a].view("<f4").reshape(-1, 3)
        faces = raw[a:a+12*count].view("<i4").reshape(-1, 3)
        ids = raw[b:b+2*count].view("<u2")
        start = b + 2*count + (3*vertices if tint else 0)
        for i in np.unique(ids[eligible[ids]]):
            label = materials[i]
            if label == "Southern | Opal globe":
                if name != "Koerner court | Standards and signs" and not name.split(" | ")[-1].startswith(OPAL):
                    continue
            elif label not in SHARED or not name.startswith(SHARED[label]):
                continue
            points = xyz[np.unique(faces[ids == i])]
            # Separate twins, while joining rings, recessed lenses and the
            # two ends of each tall diffuser in the transit gardens.
            cloud = points[:, ::2] if name.startswith("Walk | Opal garden column") else points
            tree = cKDTree(cloud)
            graph = tree.sparse_distance_matrix(tree, .63, output_type="coo_matrix")
            n, component = connected_components(graph, directed=False)
            for j in range(n):
                p = points[component == j]
                lo, hi = p.min(0), p.max(0)
                x, _, z = (lo+hi)*.5
                size = hi-lo
                # The painted sign faces and the opal inserts in these
                # batches share a slot. Check the lens profiles as well.
                if label == "West Mall | Road paint" and not (
                        (len(p) == 28 and abs(size[1]-.054) < .001) or
                        (len(p) == 96 and abs(size[1]-.326) < .001)):
                    continue
                if label == "Stores | White enamel" and len(p) != 32:
                    continue
                if label == "Southern | Ivory enamel" and len(p) != 34:
                    continue
                if label == "Marine porch | Warm lens" and len(p) != 28:
                    continue
                if label == "Field | earth lens" and len(p) != 36:
                    continue
                if name == "Focal | Lights benches and hoops" and abs(size[1]-.046) > .001:
                    continue
                yield name, np.array([x,lo[1],z]), max(size[0],size[2])*.5, size[1]
    if start != raw.size:
        raise ValueError("Update lamp extraction for the new site.raw layout")


def ground_height(xz):
    """Intersect the vertical line under each lens with the exported street."""
    floor = np.full(len(xz), -np.inf)
    for path in (DATA / "raw/ground").glob("*.ubg"):
        buf = gzip.decompress(path.read_bytes())
        n, k = struct.unpack_from("<II", buf)
        points = np.frombuffer(buf, "<f4", 3*n, 12).reshape(-1, 3)
        hit = ((points.min(0)[::2] <= xz) & (xz <= points.max(0)[::2])).all(1)
        if not hit.any():
            continue
        ids = np.frombuffer(buf, "<u2" if n < 65536 else "<u4", k, 12+12*n)
        triangles = points[ids.reshape(-1, 3)]
        low, high = triangles.min(1)[:, ::2], triangles.max(1)[:, ::2]
        for j in np.flatnonzero(hit):
            x, z = xz[j]
            near = (low[:,0]<=x) & (x<=high[:,0]) & (low[:,1]<=z) & (z<=high[:,1])
            a, b, c = triangles[near].astype("d").transpose(1,0,2)
            b -= a
            c -= a
            det = b[:,0]*c[:,2] - b[:,2]*c[:,0]
            dx, dz = x-a[:,0], z-a[:,2]
            with np.errstate(divide="ignore", invalid="ignore"):
                u = (dx*c[:,2]-dz*c[:,0])/det
                v = (dz*b[:,0]-dx*b[:,2])/det
                inside = (u>=-1e-5) & (v>=-1e-5) & (u+v<=1.00001)
            if inside.any():
                floor[j] = max(floor[j], (a[inside,1]+u[inside]*b[inside,1]+v[inside]*c[inside,1]).max())
    return floor

def lamps():
    candidates = list(lenses())
    floor = ground_height(np.array([row[1][::2] for row in candidates]))
    rows = []
    mall = {"MM walk | Walk light": 0, "MM walk | Greenway lantern": 0}
    for (name, (x, y, z), radius, depth), level in zip(candidates, floor):
        h = y-level
        if not np.isfinite(h):
            raise ValueError(("No terrain at lamp", name, x, z))
        # Ground markers and high projector banks need separate, directional
        # treatment. Keep their neighbouring lower pedestrian fixtures.
        if h < .35 or h > 9:
            continue
        if not .04 <= radius <= .39:
            raise ValueError((name, x, y, z, radius, h))
        if h < 1.5:
            kind = 3
        elif name.startswith(("MM walk | Walk light", "Main Mall | Disc luminaire",
                              "Plaza | pedestrian lights", "KPWK | Court", "FBIC | Lamps",
                              "WLIB | Street corner", "BIOC | Court")) or "Pedestrian light" in name:
            kind = 1
        elif depth >= .15:
            kind = 0
        else:
            kind = 2
        rows.append([round(float(t), 3) for t in (x, y, z, h, radius)] + [kind])
        key = name.split(".")[0]
        if key in mall:
            mall[key] += 1
    if list(mall.values()) != [14, 10]:
        raise ValueError(("Main Mall survey changed, check lighting coverage", mall))
    if cKDTree(np.array(rows)[:, [0, 2]]).query_pairs(.45):
        raise ValueError("Review coincident light sources before publishing")
    return sorted(rows)


if __name__ == "__main__":
    rows = lamps()
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text("[\n" + ",\n".join(json.dumps(row, separators=(",", ":")) for row in rows) + "\n]\n",
                   encoding="utf8", newline="\n")
    print(len(rows), "path lights")
