"""Enumerate simple cycles of a small, undirected simple graph given as JSON."""

import argparse
import json
import sys
from pathlib import Path


def cycle_spectrum(n, edges, *, max_steps=1_000_000):
    """Count unoriented simple cycles once each. Partial counts are lower bounds."""
    if type(n) is not int or not 1 <= n <= 32:
        raise ValueError("n must be an integer from 1 to 32")
    if type(max_steps) is not int or not 1 <= max_steps <= 2_000_000:
        raise ValueError("max_steps must be an integer from 1 to 2000000")
    if not isinstance(edges, list):
        raise ValueError("edges must be an array of vertex pairs")
    adj = [set() for _ in range(n)]
    for edge in edges:
        if not isinstance(edge, list) or len(edge) != 2 or any(
            type(v) is not int or not 0 <= v < n for v in edge
        ):
            raise ValueError("each edge must contain two integer vertices in [0, n)")
        a, b = edge
        if a == b or b in adj[a]:
            raise ValueError("self-loops and repeated undirected edges are unsupported")
        adj[a].add(b)
        adj[b].add(a)

    neighbors = [sorted(row) for row in adj]
    counts, witnesses = {}, {}
    path = []
    steps = 0

    def visit(vertex, seen):
        nonlocal steps
        for nxt in neighbors[vertex]:
            if steps == max_steps:
                return False
            steps += 1
            start = path[0]
            if nxt == start:
                # The smallest vertex fixes the origin. Pick one of two directions.
                if len(path) >= 3 and path[1] < vertex:
                    length = len(path)
                    counts[length] = counts.get(length, 0) + 1
                    if length not in witnesses:
                        witnesses[length] = path + [start]
            elif nxt > start and not seen & (1 << nxt):
                path.append(nxt)
                if not visit(nxt, seen | (1 << nxt)):
                    return False
                path.pop()
        return True

    complete = True
    for start in range(n):
        path[:] = [start]
        if not visit(start, 1 << start):
            complete = False
            break
    return {
        "status": "complete" if complete else "incomplete",
        "vertices": n,
        "edges": len(edges),
        "degrees": [len(row) for row in neighbors],
        "steps": steps,
        "counts" if complete else "lower_bounds": counts,
        "witnesses": witnesses,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path, help='JSON file with keys "n" and "edges"')
    parser.add_argument("--max-steps", type=int, default=1_000_000, help="neighbor checks")
    args = parser.parse_args()
    try:
        with args.graph.open("rb") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError("graph JSON exceeds 64 KiB")
        data = json.loads(raw)
        if not isinstance(data, dict) or set(data) != {"n", "edges"}:
            raise ValueError('expected exactly {"n": integer, "edges": [[u,v], ...]}')
        result = cycle_spectrum(**data, max_steps=args.max_steps)
    except (OSError, ValueError, RecursionError) as exc:
        print(json.dumps({"status": "invalid", "error": str(exc)}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "complete" else 1


if __name__ == "__main__":
    sys.exit(main())
