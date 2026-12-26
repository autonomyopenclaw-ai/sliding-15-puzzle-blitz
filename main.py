#!/usr/bin/env python3.13
"""Exact 15-puzzle solver: IDA* with dual additive PDBs and reflection."""
from __future__ import annotations

import base64
import lzma
import os

PDB_N = 524160
WD_N = 24964
GOAL = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 0)
PARTS = (
    ((1, 2, 3, 4, 5), (6, 7, 8, 9, 10), (11, 12, 13, 14, 15)),
    ((1, 2, 5, 6, 9), (3, 4, 7, 8, 12), (10, 11, 13, 14, 15)),
)
INF = 999

MUL5 = [1] * 5
_acc = 1
for _i in range(4, -1, -1):
    MUL5[_i] = _acc
    _acc *= 16 - _i

NEI = []
for _i in range(16):
    _r, _c = divmod(_i, 4)
    _n = []
    if _r:
        _n.append(_i - 4)
    if _r < 3:
        _n.append(_i + 4)
    if _c:
        _n.append(_i - 1)
    if _c < 3:
        _n.append(_i + 1)
    NEI.append(tuple(_n))

# Reflection across the main diagonal, then tile relabel so the goal stays put.
MAP = [0] * 16
for _t in range(1, 16):
    _r, _c = divmod(_t - 1, 4)
    MAP[_t] = (_c * 4 + _r) + 1

TILE_GROUP = [[-1] * 16, [-1] * 16]
for _p in range(2):
    for _gi, _tiles in enumerate(PARTS[_p]):
        for _t in _tiles:
            TILE_GROUP[_p][_t] = _gi


def load_tables():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "pdb.txt"), encoding="ascii") as f:
        packed = lzma.decompress(base64.b64decode(f.read()))
    return tuple(packed[i * PDB_N : (i + 1) * PDB_N] for i in range(6))


PDBS = load_tables()


def rank5(a, b, c, d, e):
    used = 0
    r = a * MUL5[0]
    used |= 1 << a
    r += (b - ((used & ((1 << b) - 1)).bit_count())) * MUL5[1]
    used |= 1 << b
    r += (c - ((used & ((1 << c) - 1)).bit_count())) * MUL5[2]
    used |= 1 << c
    r += (d - ((used & ((1 << d) - 1)).bit_count())) * MUL5[3]
    used |= 1 << d
    r += (e - ((used & ((1 << e) - 1)).bit_count())) * MUL5[4]
    return r


def group_value(p, gi, pos):
    tiles = PARTS[p][gi]
    return PDBS[p * 3 + gi][rank5(pos[tiles[0]], pos[tiles[1]], pos[tiles[2]], pos[tiles[3]], pos[tiles[4]])]


def make_mirror(board):
    mb = [0] * 16
    for r in range(4):
        row = r * 4
        for c in range(4):
            mb[c * 4 + r] = MAP[board[row + c]]
    mpos = [0] * 16
    for i, t in enumerate(mb):
        mpos[t] = i
    return mb, mpos


def solve_board(start):
    if start == GOAL:
        return 0
    board = list(start)
    pos = [0] * 16
    for i, t in enumerate(board):
        pos[t] = i
    mb, mpos = make_mirror(board)

    gh = [[group_value(p, gi, pos) for gi in range(3)] for p in range(2)]
    hs = [gh[0][0] + gh[0][1] + gh[0][2], gh[1][0] + gh[1][1] + gh[1][2]]
    mgh = [[group_value(p, gi, mpos) for gi in range(3)] for p in range(2)]
    mhs = [mgh[0][0] + mgh[0][1] + mgh[0][2], mgh[1][0] + mgh[1][1] + mgh[1][2]]

    def heuristic():
        a = hs[0] if hs[0] > hs[1] else hs[1]
        b = mhs[0] if mhs[0] > mhs[1] else mhs[1]
        return a if a > b else b

    def update(store, sums, ppos, tile):
        old0 = store[0][TILE_GROUP[0][tile]]
        old1 = store[1][TILE_GROUP[1][tile]]
        gi0 = TILE_GROUP[0][tile]
        gi1 = TILE_GROUP[1][tile]
        nv0 = group_value(0, gi0, ppos)
        nv1 = group_value(1, gi1, ppos)
        sums[0] += nv0 - store[0][gi0]
        sums[1] += nv1 - store[1][gi1]
        store[0][gi0] = nv0
        store[1][gi1] = nv1
        return old0, old1

    def restore(store, sums, tile, old0, old1):
        gi0 = TILE_GROUP[0][tile]
        gi1 = TILE_GROUP[1][tile]
        sums[0] += old0 - store[0][gi0]
        sums[1] += old1 - store[1][gi1]
        store[0][gi0] = old0
        store[1][gi1] = old1

    bound = heuristic()
    nei = NEI
    mmap = MAP
    # mirrored index of each cell: (r,c) -> (c,r)
    mir = (0, 4, 8, 12, 1, 5, 9, 13, 2, 6, 10, 14, 3, 7, 11, 15)

    def search(g, bound, blank, prev, seen):
        hv = heuristic()
        f = g + hv
        if f > bound:
            return f
        if hv == 0:
            return -1
        key = bytes(board)
        prevg = seen.get(key)
        if prevg is not None and prevg <= g:
            return INF
        seen[key] = g
        nxt = INF
        mblank = mir[blank]
        for nb in nei[blank]:
            if nb == prev:
                continue
            tile = board[nb]
            board[blank] = tile
            board[nb] = 0
            pos[tile] = blank
            pos[0] = nb
            old0, old1 = update(gh, hs, pos, tile)
            mt = mmap[tile]
            mnb = mir[nb]
            mb[mblank] = mt
            mb[mnb] = 0
            mpos[mt] = mblank
            mpos[0] = mnb
            mold0, mold1 = update(mgh, mhs, mpos, mt)
            t = search(g + 1, bound, nb, blank, seen)
            restore(mgh, mhs, mt, mold0, mold1)
            mb[mnb] = mt
            mb[mblank] = 0
            mpos[mt] = mnb
            mpos[0] = mblank
            restore(gh, hs, tile, old0, old1)
            board[nb] = tile
            board[blank] = 0
            pos[tile] = nb
            pos[0] = blank
            if t < 0:
                return -1
            if t < nxt:
                nxt = t
        return nxt

    while bound < 80:
        t = search(0, bound, pos[0], -1, {})
        if t < 0:
            return bound
        bound = t
    raise RuntimeError("search failed")


def read_boards(text):
    nums = text.split()
    boards = []
    for i in range(0, len(nums), 16):
        boards.append(tuple(int(x) for x in nums[i : i + 16]))
    return boards


def main():
    indir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = [n for n in os.listdir(indir) if n.endswith(".in")]
    name = names[0]
    with open(os.path.join(indir, name), encoding="utf-8") as f:
        boards = read_boards(f.read())
    lines = [str(solve_board(b)) for b in boards]
    with open(os.path.join(outdir, name[:-3] + ".out"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
