"""Rebuild the tables embedded in main.py (offline; takes minutes).

For each of the twelve groups in main.PARTITIONS, run a 0-1 BFS over
the abstract state (positions of the group's five tiles plus the
blank): sliding a group tile costs 1, sliding any other tile costs 0.
The distance from the abstract goal (group tiles home, blank anywhere)
is the least number of group-tile moves needed.  Minimising over the
blank's starting cell gives a table indexed only by the five tile
positions; storing half its excess over the group's Manhattan sum
(the excess is always even) as one byte per placement, in placement
code order, then LZMA-compressing and base64-encoding all twelve
tables gives the TABLE_DATA block in main.py, which this script
rewrites in place between its BEGIN/END EMBEDDED TABLES markers.
The entry itself never runs this script and ships no data file.
"""

import base64
import lzma
import os
import re
from collections import deque

NEIGHBOURS = (
    (1, 4), (0, 2, 5), (1, 3, 6), (2, 7),
    (0, 5, 8), (1, 4, 6, 9), (2, 5, 7, 10), (3, 6, 11),
    (4, 9, 12), (5, 8, 10, 13), (6, 9, 11, 14), (7, 10, 15),
    (8, 13), (9, 12, 14), (10, 13, 15), (11, 14),
)
PARTITIONS = (
    ((1, 2, 5, 6, 9), (3, 4, 7, 8, 12), (10, 11, 13, 14, 15)),
    ((1, 2, 3, 5, 6), (9, 10, 13, 14, 15), (4, 7, 8, 11, 12)),
    ((1, 2, 3, 4, 8), (5, 6, 7, 9, 10), (11, 12, 13, 14, 15)),
    ((1, 5, 9, 13, 14), (2, 3, 6, 7, 10), (4, 8, 11, 12, 15)),
)


def group_table(group):
    # Exact abstract distances, indexed by code | blank << 20 where
    # code packs the five tile positions, first tile most significant.
    size = 1 << 24
    dist = bytearray(b"\xff" * size)
    goal_code = 0
    for j, t in enumerate(group):
        goal_code |= (t - 1) << (16 - 4 * j)
    queue = deque()
    for blank in range(16):
        if blank + 1 in group:
            continue
        state = goal_code | blank << 20
        dist[state] = 0
        queue.append(state)
    while queue:
        state = queue.popleft()
        d = dist[state]
        blank = state >> 20
        positions = [(state >> (16 - 4 * j)) & 15 for j in range(5)]
        for nb in NEIGHBOURS[blank]:
            if nb in positions:
                j = positions.index(nb)
                nxt = state & ~(15 << (16 - 4 * j)) & ~(15 << 20)
                nxt |= blank << (16 - 4 * j) | nb << 20
                nd = d + 1
            else:
                nxt = (state & ~(15 << 20)) | nb << 20
                nd = d
            if nd < dist[nxt]:
                dist[nxt] = nd
                if nd == d:
                    queue.appendleft(nxt)
                else:
                    queue.append(nxt)
    # Minimise over the blank, subtract Manhattan, halve.
    table = bytearray(1 << 20)
    for code in range(1 << 20):
        positions = [(code >> (16 - 4 * j)) & 15 for j in range(5)]
        if len(set(positions)) < 5:
            continue
        best = min(dist[code | blank << 20] for blank in range(16)
                   if blank not in positions)
        manhattan = sum(
            abs((t - 1) // 4 - p // 4) + abs((t - 1) % 4 - p % 4)
            for t, p in zip(group, positions)
        )
        table[code] = (best - manhattan) // 2
    return bytes(table)


def encode_tables(raw):
    """LZMA-compress the concatenated tables and base64-encode them,
    wrapped as the TABLE_DATA literal main.py carries."""
    filters = [{
        "id": lzma.FILTER_LZMA1, "dict_size": 1 << 18, "lc": 3, "lp": 0,
        "pb": 2, "mode": lzma.MODE_NORMAL, "nice_len": 273,
        "mf": lzma.MF_BT4, "depth": 0,
    }]
    compressed = lzma.compress(raw, format=lzma.FORMAT_ALONE,
                               filters=filters)
    encoded = base64.b64encode(compressed).decode()
    lines = [encoded[i:i + 2048] for i in range(0, len(encoded), 2048)]
    return "TABLE_DATA = (\n" + "\n".join(
        f'    "{line}"' for line in lines) + "\n)"


def main():
    raw = b"".join(
        group_table(group) for groups in PARTITIONS for group in groups
    )
    block = encode_tables(raw)
    main_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "main.py")
    with open(main_path, "r", encoding="utf-8") as fh:
        source = fh.read()
    pattern = (r"(# BEGIN EMBEDDED TABLES\n)TABLE_DATA = \(\n"
               r"(?:.*\n)*?\)(\n# END EMBEDDED TABLES)")
    source, count = re.subn(
        pattern, lambda m: m.group(1) + block + m.group(2), source,
        count=1)
    if count != 1:
        raise SystemExit("embedded-table markers not found in main.py")
    with open(main_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(source)
    print(f"rewrote TABLE_DATA in main.py ({len(block)} chars)")


if __name__ == "__main__":
    main()
