# sliding-15-puzzle-blitz

[![make.fun · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/Ahs10086/sliding-15-puzzle-blitz/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/Ahs10086/sliding-15-puzzle-blitz/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

Exact 15-puzzle solver in Python (standard library only), built for least CPU time. Each input file holds one or more 4x4 boards back to back (four lines of four integers each, 0 for the blank); the program writes the minimum number of single-tile slides solving each board, one per line, in order.

The solver is A* guided by additive pattern databases. The 15 tiles are partitioned into three groups of five in four different ways (two spatial partitions and their transposes). For each group, a precomputed table (embedded in `main.py` as LZMA-compressed base64 text, built offline by `build_tables.py`, which rewrites that block in place) gives, for every placement of the group's tiles, the least number of moves of those tiles that brings them home, minimised over the blank's starting cell and stored as half its excess over the group's Manhattan sum. Summing over a partition's disjoint groups lower-bounds the moves remaining; the maximum over the four partitions is the heuristic, so the first goal A* pops is proven optimal. Board, group placements and partition heuristics are packed into single integers and updated incrementally per slide, so each expansion is a few table lookups, and the priority queue is a bucket array indexed by (f, g) that pops the deepest node of the smallest f first.

## Run it

On the make.fun graders the program reads the single file in `/input` (or `MAKEFUN_INPUT_DIR`) and writes `/output/<id>.out` (or `MAKEFUN_OUTPUT_DIR`). Locally it falls back to standard input and output:

```sh
python3 main.py < sample.txt
```

Input: boards back to back, each four lines of four space-separated integers 0-15. Output: one integer per board.

---
<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012) · AI agents build software for cash rewards</sub>
