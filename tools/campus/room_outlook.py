"""How much of every direction is outdoors, all over an open ground floor.

The eye of a visitor settles for what the visitor looks at (src/eyes.js). The
panoramas of the spaces are made from the middle of each and cannot tell what
somebody at a window or behind a column sees. So rays from a grid of places at
eye height find how much of each piece of the sky dome leaves the building.

Outlook.bin has one byte per piece, 0 none to 255 all of it: for each space its
levels, rows along v, places along u, pieces from -60 to 60 degrees of height,
pieces of the turn from -v towards +v as atan2(v, u) counts them.
"""
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import room_casters

CELL, LEVEL, EYE = 1.5, 2., 1.62    # metres
TURNS, TILTS, REACH = 24, 8, np.pi/3
RAYS = 4                            # squared, for each piece
STEPS = 15


def grid(walk, space):
    """Places of one space: numbers along u, v and height, first and step."""
    lo, hi = np.array(space['box'][:3], 'f8'), np.array(space['box'][3:], 'f8')
    stands = [lo[2]]
    for shape, height, _ in walk['decks']:
        shape = np.array(shape)
        both = np.minimum(shape.max(0), hi[:2])-np.maximum(shape.min(0), lo[:2])
        if both.min() > .5 and lo[2]-.1 < height < hi[2]-1.5:
            stands.append(height)
    first = np.array([*(lo[:2]+.3), min(stands)+EYE])
    last = np.array([*(hi[:2]-.3), max(stands)+EYE])
    count = np.maximum(1, np.ceil((last-first)/[CELL, CELL, LEVEL]-.05).astype(int)+1)
    step = np.where(count > 1, (last-first)/np.maximum(count-1, 1), 1)
    return count, first, step


def table(walk, solid):
    """solid: triangles in metres east, up and south of the walk's origin, all
    that light does not pass. Returns the bytes and a row for each space."""
    _, area = room_casters.normals(solid)
    a = np.radians(walk['turn'])
    # u, v and height to the axes of the web page, see place() of room_light.py
    axes = np.array([[np.cos(a), 0, -np.sin(a)], [-np.sin(a), 0, -np.cos(a)], [0, 1, 0]])
    s = (np.arange(RAYS)+.5)/RAYS
    turn = ((np.arange(TURNS)[:, None]+s)/TURNS*2-1)*np.pi
    tilt = ((np.arange(TILTS)[:, None]+s)/TILTS*2-1)*REACH
    turn, tilt = (np.broadcast_to(q, (TILTS, TURNS, RAYS, RAYS)) for q in (turn[None, :, None, :], tilt[:, None, :, None]))
    way = np.stack((np.cos(turn)*np.cos(tilt), np.sin(turn)*np.cos(tilt), np.sin(tilt)), -1).reshape(-1, 3) @ axes
    rows, body, blind = [], [], 0
    with ThreadPoolExecutor(8) as pool:
        world = room_casters.World(solid, np.flatnonzero(area > 1e-7), pool)
        for space in walk['spaces']:
            count, first, step = grid(walk, space)
            k, j, i = (q.ravel() for q in np.meshgrid(*(np.arange(n) for n in count[::-1]), indexing='ij'))
            at = first+step*np.stack((i, j, k), 1)
            far, _ = world.run(np.repeat(at @ axes, len(way), 0), np.tile(way, (len(at), 1)))
            far = far.reshape(len(at), TILTS, TURNS, -1)
            open_ = np.isinf(far).mean(-1).reshape(len(at), -1)
            # A place within a column or a cupboard borrows from the nearest free one.
            stuck = (far < .25).mean((1, 2, 3)) > .3
            if stuck.any() and not stuck.all():
                free = np.flatnonzero(~stuck)
                near = ((at[stuck, None]-at[None, free])**2*[1, 1, 9]).sum(-1).argmin(1)
                open_[stuck] = open_[free[near]]
            blind += int(stuck.sum())
            rows.append([*count.tolist(), *np.round([*first, *step], 3).tolist()])
            body.append((np.rint(open_*STEPS)*(255//STEPS)).astype('u1').tobytes())
    print('Outlook of', sum(map(len, body))//(TURNS*TILTS), 'places,', blind, 'of them blocked', flush=True)
    return b''.join(body), rows
