"""Exact 15-puzzle solver: A* with additive pattern-database heuristics.

Heuristic: four partitions of the 15 tiles into three groups of five.
For each group a precomputed table (table.txt, built offline by
build_tables.py) gives, for every placement of the group's five tiles,
half the excess over the group's Manhattan sum of the least number of
moves of those tiles needed to bring them home, minimised over the
blank's starting cell.  Summing Manhattan + 2 * residuals over the
three disjoint groups of a partition is a lower bound on the number
of moves still needed (each move slides a tile of exactly one group),
and the maximum over the four partitions is used as the A* heuristic.
A* therefore proves the first goal it pops optimal.
"""

import base64
import heapq
import lzma
import os
import sys

# Four partitions of tiles 1..15 into groups of five.  The second and
# fourth are the transposes (mirror across the main diagonal, which
# fixes the blank's home corner) of the first and third.
PARTITIONS = (
    ((1, 2, 5, 6, 9), (3, 4, 7, 8, 12), (10, 11, 13, 14, 15)),
    ((1, 2, 3, 5, 6), (9, 10, 13, 14, 15), (4, 7, 8, 11, 12)),
    ((1, 2, 3, 4, 8), (5, 6, 7, 9, 10), (11, 12, 13, 14, 15)),
    ((1, 5, 9, 13, 14), (2, 3, 6, 7, 10), (4, 8, 11, 12, 15)),
)

# Neighbour cells of each cell, in a fixed order.
NEIGHBOURS = (
    (1, 4), (0, 2, 5), (1, 3, 6), (2, 7),
    (0, 5, 8), (1, 4, 6, 9), (2, 5, 7, 10), (3, 6, 11),
    (4, 9, 12), (5, 8, 10, 13), (6, 9, 11, 14), (7, 10, 15),
    (8, 13), (9, 12, 14), (10, 13, 15), (11, 14),
)

TABLE_SIZE = 1 << 20  # one byte per placement of five tiles (16**5)
MASK20 = TABLE_SIZE - 1
# Partition heuristic values are packed into 7-bit fields.
PH_ONES = 1 + (1 << 7) + (1 << 14) + (1 << 21)


def load_tables():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "table.txt")
    with open(path, "rb") as fh:
        encoded = b"".join(fh.read().split())
    raw = lzma.decompress(base64.b64decode(encoded))
    return tuple(
        raw[i * TABLE_SIZE:(i + 1) * TABLE_SIZE] for i in range(12)
    )


TABLES = load_tables()

# For each tile: one (packed-code shift, packed-heuristic shift, table)
# entry per partition, for the group containing the tile.  A group's
# placement code packs its five tile positions as nibbles, first tile
# most significant, matching the order tables were stored in.
TILE_INFO = [None] * 16
# Packed-code delta and Manhattan delta for sliding tile t from cell
# nb into the blank at cell blank, indexed by (t << 8) + (blank << 4) + nb.
CODE_DELTA = [0] * (16 * 256)
MANH_DELTA = [0] * (16 * 256)
for _t in range(1, 16):
    _info = []
    for _pi, _groups in enumerate(PARTITIONS):
        for _gi, _group in enumerate(_groups):
            if _t in _group:
                _j = _group.index(_t)
                _info.append((20 * (_pi * 3 + _gi), 7 * _pi,
                              TABLES[_pi * 3 + _gi], 16 - 4 * _j))
    TILE_INFO[_t] = tuple(info[:3] for info in _info)
    _goal = _t - 1
    for _blank in range(16):
        for _nb in NEIGHBOURS[_blank]:
            _delta = 0
            for _shift20, _shift7, _tab, _nibble in _info:
                _delta += ((_blank - _nb) << _nibble) << _shift20
            CODE_DELTA[(_t << 8) + (_blank << 4) + _nb] = _delta
            MANH_DELTA[(_t << 8) + (_blank << 4) + _nb] = (
                abs(_goal // 4 - _blank // 4) + abs(_goal % 4 - _blank % 4)
                - abs(_goal // 4 - _nb // 4) - abs(_goal % 4 - _nb % 4)
            )


def solve(board):
    """Fewest single-tile slides turning board (16 ints) into solved."""
    pos = [0] * 16
    for i, t in enumerate(board):
        pos[t] = i
    blank = pos[0]
    packed = 0
    ph = [0, 0, 0, 0]
    manhattan = 0
    for t in range(1, 16):
        goal = t - 1
        manhattan += abs(goal // 4 - pos[t] // 4) + abs(goal % 4 - pos[t] % 4)
    for pi, groups in enumerate(PARTITIONS):
        residual = 0
        for gi, group in enumerate(groups):
            code = 0
            for j, t in enumerate(group):
                code |= pos[t] << (16 - 4 * j)
            packed |= code << (20 * (pi * 3 + gi))
            residual += TABLES[pi * 3 + gi][code]
        ph[pi] = manhattan + 2 * residual
    h0 = max(ph)
    if h0 == 0:
        return 0
    code0 = 0
    for i, t in enumerate(board):
        code0 |= t << (4 * i)
    ph_packed = ph[0] | ph[1] << 7 | ph[2] << 14 | ph[3] << 21
    heap = [(h0, 0, code0, packed, ph_packed, blank)]
    best = {code0: 0}
    best_get = best.get
    push = heapq.heappush
    pop = heapq.heappop
    neighbours = NEIGHBOURS
    tile_info = TILE_INFO
    code_delta = CODE_DELTA
    manh_delta = MANH_DELTA
    while heap:
        f, neg_g, code, packed, ph_packed, blank = pop(heap)
        g = -neg_g
        if best_get(code, 999) != g:
            continue
        if f == g:  # heuristic 0: the solved board, proven optimal
            return g
        ng = g + 1
        for nb in neighbours[blank]:
            t = (code >> (4 * nb)) & 15
            child_code = code + (t << (4 * blank)) - (t << (4 * nb))
            if best_get(child_code, 999) <= ng:
                continue
            key = (t << 8) + (blank << 4) + nb
            npacked = packed + code_delta[key]
            nph = ph_packed + manh_delta[key] * PH_ONES
            for shift20, shift7, tab in tile_info[t]:
                delta = (tab[(npacked >> shift20) & MASK20]
                         - tab[(packed >> shift20) & MASK20])
                if delta:
                    nph += (2 * delta) << shift7
            nh = max(nph & 127, (nph >> 7) & 127,
                     (nph >> 14) & 127, (nph >> 21) & 127)
            best[child_code] = ng
            push(heap, (ng + nh, -ng, child_code, npacked, nph, nb))
    raise ValueError("unsolvable board")


def answers_for(text):
    numbers = [int(x) for x in text.split()]
    return [solve(numbers[i:i + 16]) for i in range(0, len(numbers), 16)]


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = []
    if os.path.isdir(input_dir):
        names = sorted(n for n in os.listdir(input_dir) if n.endswith(".in"))
    if names:
        os.makedirs(output_dir, exist_ok=True)
        for name in names:
            with open(os.path.join(input_dir, name), "r",
                      encoding="utf-8") as fh:
                answers = answers_for(fh.read())
            out_path = os.path.join(output_dir, name[:-3] + ".out")
            with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(f"{a}\n" for a in answers))
    else:
        answers = answers_for(sys.stdin.read())
        sys.stdout.write("".join(f"{a}\n" for a in answers))


if __name__ == "__main__":
    main()
