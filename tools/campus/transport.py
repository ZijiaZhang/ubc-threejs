"""Diffuse path transport shared by the campus probes and pavement light maps."""
import numpy as np


def _linear(encoded):
    """IEC sRGB to linear reflectance."""
    u = np.asarray(encoded, dtype='f4') / 255
    return np.where(u <= .04045, u / 12.92, ((u + .055) / 1.055)**2.4)


def _cosine(normal, rng):
    # Bisecting a uniform sphere direction with n gives cos(theta) / pi.
    # This avoids tangent-frame discontinuities and cancels Lambert's cosine.
    z, phi = rng.random((2, len(normal)), dtype='f4')
    z = 2*z - 1
    radius = np.sqrt(np.maximum(0, 1 - z*z))
    phi *= np.float32(2*np.pi)
    out = normal + np.column_stack((np.cos(phi)*radius, z, np.sin(phi)*radius))
    length2 = np.einsum('ij,ij->i', out, out)
    out /= np.sqrt(np.maximum(length2, 1e-12))[:, None]
    grazing = length2 < 1e-9
    out[grazing] = normal[grazing]
    return out


class DiffuseTransport:
    """Trace one shared set of diffuse paths for the daylight, evening and night keys.

    Returned energy is incident *radiance* in units of solar irradiance / pi,
    separately per RGB channel. The caller averages over its own directions.
    The runtime multiplies by sunColor * sunIntensity / pi and receiver albedo.
    A first-ray miss contributes zero: runtime sky and direct sun cover it.

    Face bytes 0:3 encode sRGB reflectance. Optional bytes 3:6 encode linear
    RGB hemispherical transmittance. Each thin leaf has two diffuse lobes,
    with the same optical properties on both sides of the sheet. Byte 6
    marks glazing with a lit interior (constant mean outgoing radiance).
    """

    def __init__(self, world, rgb, suns, bounces=4, *, gold_only=False):
        if bounces < 1 or len(suns) not in (2, 3):
            raise ValueError('Expected positive bounce count and two or three lighting directions')
        self.world = world
        self.suns = [np.ascontiguousarray(s, dtype='f4').reshape(1, 3) for s in suns]
        self.bounces = bounces
        # Legacy evening-only updates must not query either other key.
        self.active = slice(1, 2) if gold_only else slice(None)
        if rgb.ndim != 2 or rgb.shape[1] not in (3, 6, 7) or rgb.dtype != np.uint8:
            raise ValueError('Invalid optical palette')
        self.rgb = np.ascontiguousarray(rgb[:, :3])
        self.thin = None
        if rgb.shape[1] >= 6:
            self.transmission = rgb[:, 3:6]
            t = self.transmission
            self.thin = (t[:, 0] | t[:, 1] | t[:, 2]) != 0
        self.lut = _linear(np.arange(256))
        # Diffuse sky approximation in the units of src/light.js. Integrate
        # the normalized panorama and the blue upper hemisphere separately;
        # solar disks are accounted for by explicit shadow rays at each hit.
        # Match light.js. Day and hemisphere fill are sRGB swatches,
        # while both late keys and the night panorama mean are linear.
        key_rgb = np.float32([_linear([255, 227, 186]), [1., .361, .104], [.38, .60, 1.]])
        key_e = key_rgb*np.float32([[6.6], [7.6], [.145]])
        sky_rgb = np.float32([[1., 1., 1.], [1., 1., 1.], [.22, .45, 1.]])
        fill = _linear([[177, 215, 255], [177, 215, 255], [162, 197, 255]])
        sky_e = (sky_rgb*np.float32([[.265], [.16], [.057]])*np.float32(np.pi)
                 + fill*np.float32([[.42], [.425], [.09]]))
        self.sky = (sky_e / key_e)[:len(suns)]
        self.windows = None
        if not gold_only and len(suns)==3 and rgb.shape[1]==7:
            self.windows = np.ascontiguousarray(rgb[:, 6], dtype=bool)
            # Average over blinds, room colours and viewing angles. Shader
            # reflections and the sky are already handled separately.
            self.window_radiance = np.float32([.09,.063,.036]) * np.float32(np.pi) / key_e[2]

    def trace(self, start, rays, rng, far):
        """Return first distances (N,) and indirect radiance (N,number_of_keys,3), float32.

        The world is a single Embree mesh indexed by rgb. Coordinates are
        metres. Call world.run once before dispatching concurrent workers.
        """
        energy = np.zeros((len(rays), len(self.suns), 3), dtype='f4')
        if not len(rays):
            return np.empty(0, 'f4'), energy
        ids = np.arange(len(rays), dtype='i4')
        throughput = None
        for depth in range(self.bounces + 1):
            hit = self.world.run(start, rays, output=1)
            dist = hit['tfar']
            if depth == 0:
                first = dist
            else:
                # Only an actual escape to the upper sky carries radiance.
                # Do not light a path that hit a distant wall beyond far.
                escape = (hit['primID'] < 0) & (rays[:, 1] > 0)
                energy[ids[escape], self.active] += throughput[escape, None, :] * self.sky[self.active]
            # Emission belongs to the incoming path, before multiplying by
            # the hit's albedo. Include the terminal vertex after four bounces.
            keep = np.flatnonzero((hit['primID'] >= 0) & (dist < far))
            if self.windows is not None:
                lit = keep[self.windows[hit['primID'][keep]]]
                if len(lit):
                    normal = hit['Ng'][lit]
                    norm = np.sqrt(np.maximum(1e-25, np.einsum('ij,ij->i', normal, normal)))
                    facing = np.abs(np.einsum('ij,ij->i', normal, rays[lit])) / norm
                    # Fresnel losses at grazing angles and weaker roof lights.
                    gain = (.34+.66*np.minimum(facing*1.55,1.)) * (1-.52*np.abs(normal[:,1])/norm)
                    glow = gain[:,None]*self.window_radiance
                    if depth:
                        glow *= throughput[lit]
                    energy[ids[lit], 2] += glow
            if depth == self.bounces:
                break
            if not len(keep):
                break
            ids = ids[keep]
            faces = hit['primID'][keep]
            albedo = self.lut[self.rgb[faces]]
            leaves = None
            if self.thin is not None:
                leaves = np.flatnonzero(self.thin[faces])
                if len(leaves):
                    # Enforce R + T <= 1 for each wavelength, including when
                    # the two byte encodings round up at a channel boundary.
                    trans = self.transmission[faces[leaves]].astype('f4') / 255
                    np.minimum(trans, 1 - albedo[leaves], out=trans)
                    if depth:
                        trans *= throughput[keep[leaves]]
            throughput = albedo if depth == 0 else throughput[keep]*albedo
            normal = hit['Ng'][keep]
            normal /= np.sqrt(np.maximum(1e-25, np.einsum('ij,ij->i', normal, normal)))[:, None]
            incoming = rays[keep]
            normal[np.einsum('ij,ij->i', normal, incoming) > 0] *= -1
            # Offset back into the incident half-space by a few float ulps,
            # not centimetres, so that trim and thin occluders remain opaque.
            point = start[keep] + incoming*dist[keep, None]
            eps = .00035 + 5e-7 * np.max(np.abs(point), axis=1)
            offset = normal*np.minimum(eps, dist[keep]*.15)[:, None]
            if leaves is not None and len(leaves):
                behind = point[leaves] - offset[leaves]
            point += offset
            for k in range(len(self.suns))[self.active]:
                sun = self.suns[k]
                cos = np.einsum('ij,j->i', normal, sun[0])
                lit = np.flatnonzero(cos > 0)
                if len(lit):
                    # embreex OCCLUDED returns -1 on escape, zero on blockage.
                    lit = lit[self.world.run(point[lit], sun, query='OCCLUDED') < 0]
                    energy[ids[lit], k] += throughput[lit]*cos[lit, None]
                # Exactly one lobe sees this sun. Shadow queries stop at every
                # intervening sheet; any additional scattering there belongs
                # to later path vertices, never a second transparent shadow.
                if leaves is not None and len(leaves):
                    back = np.flatnonzero(cos[leaves] < 0)
                    if len(back):
                        back = back[self.world.run(behind[back], sun, query='OCCLUDED') < 0]
                        rows = leaves[back]
                        energy[ids[rows], k] += trans[back]*(-cos[rows, None])

            if leaves is not None and len(leaves):
                # Sample just one continuation per leaf. Probabilities use
                # path-weighted peak reflectance/transmittance. Dividing by
                # the chosen lobe probability preserves its expected energy.
                r = throughput[leaves].max(axis=1)
                t = trans.max(axis=1)
                total = r + t
                cross = rng.random(len(leaves), dtype='f4') * total < t
                rows = leaves[cross]
                normal[rows] *= -1
                point[rows] = behind[cross]
                throughput[rows] = trans[cross]
                weight = total / np.maximum(np.where(cross, t, r), 1e-30)
                throughput[leaves] *= weight[:, None]

            # Next-event sunlight above is never thinned. Surviving diffuse
            # paths carry inverse survival probability, including sky escapes.
            probability = np.clip(throughput.max(axis=1), .30, .95)
            survive = np.flatnonzero(rng.random(len(ids), dtype='f4') < probability)
            if not len(survive):
                break
            throughput = throughput[survive] / probability[survive, None]
            ids = ids[survive]
            start = point[survive]
            rays = _cosine(normal[survive], rng)
        return first, energy
