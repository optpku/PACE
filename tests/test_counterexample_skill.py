import itertools
import json
import runpy
import subprocess
import sys
from collections import Counter

import pytest

from pace.runtime.prompts import materialize_run_resources


@pytest.fixture(scope="module")
def snapshot(tmp_path_factory):
    root = tmp_path_factory.mktemp("cycles")
    resources = root / "resources"
    materialize_run_resources(root, resource_variant="standard", destination=resources)
    return resources / "skills/construct-counterexamples/scripts/cycle_spectrum.py"


def test_every_labeled_five_vertex_graph(snapshot):
    """Compare DFS against independent ordered subsets, dividing out all symmetries."""
    check = runpy.run_path(str(snapshot))["cycle_spectrum"]
    pairs = list(itertools.combinations(range(5), 2))
    walks = [
        [tuple(sorted(edge)) for edge in zip(p, p[1:] + p[:1])]
        for size in range(3, 6) for p in itertools.permutations(range(5), size)
    ]
    for mask in range(1 << len(pairs)):
        edges = {edge for i, edge in enumerate(pairs) if mask & (1 << i)}
        expected = Counter(len(w) for w in walks if edges.issuperset(w))
        answer = check(5, list(map(list, edges)))
        assert answer["status"] == "complete"
        assert answer["counts"] == {k: v // (2 * k) for k, v in expected.items()}
        assert set(answer["witnesses"]) == set(expected)
        for k, walk in answer["witnesses"].items():
            assert walk[0] == walk[-1]
            assert len(set(walk)) == len(walk) - 1 == k
            assert all(tuple(sorted(e)) in edges for e in zip(walk, walk[1:]))


def test_installed_command_and_cutoff(snapshot, tmp_path):
    graph = tmp_path / "test graph.json"
    edges = (
        [[i, (i + 1) % 5] for i in range(5)]
        + [[i + 5, (i + 2) % 5 + 5] for i in range(5)]
        + [[i, i + 5] for i in range(5)]
    )

    def run(code, data, *options):
        graph.write_text(json.dumps(data), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-I", str(snapshot), str(graph), *options],
            capture_output=True, text=True, check=False, cwd=tmp_path, timeout=10,
        )
        assert result.returncode == code, result.stderr
        return json.loads(result.stdout)

    data = {"n": 10, "edges": edges}
    result = run(0, data)
    assert result["degrees"] == [3] * 10
    assert result["counts"] == {"5": 12, "6": 10, "8": 15, "9": 20}
    partial = run(1, data, "--max-steps", "4")
    assert partial["status"] == "incomplete"
    assert partial["steps"] == 4 and "lower_bounds" in partial and "counts" not in partial
    assert run(2, {**data, "directed": True})["status"] == "invalid"


@pytest.mark.parametrize("n, edges", [
    (0, []), (33, []), (True, []), (2, [[0, 0]]), (2, [[0, 1], [1, 0]]),
    (2, [[0, 2]]), (2, [[-1, 0]]), (2, [[False, 1]]), (2, [[0.0, 1]]),
    (3, [[0, 1, 2]]), (3, {}), (3, [None]),
])
def test_reject_unsupported_graph(snapshot, n, edges):
    with pytest.raises(ValueError):
        runpy.run_path(str(snapshot))["cycle_spectrum"](n, edges)
