#!/usr/bin/env python3
"""
Count cliques and anticliques (independent sets) in an undirected graph.

This demo counts all non-empty cliques and independent sets using igraph.
"""

from __future__ import annotations

from typing import List, Tuple

import igraph as ig

def count_cliques_and_anticliques(g: ig.Graph) -> Tuple[int, int]:
    cliques = g.cliques(min=1)
    anticliques = g.complementer().cliques(min=1)
    return len(cliques), len(anticliques)


def make_test_graph() -> ig.Graph:
    # 5-vertex graph: a triangle among 0-1-2, plus a tail 2-3-4.
    edges = [(0, 1), (1, 2), (0, 2), (2, 3), (3, 4)]
    g = ig.Graph(edges=edges, directed=False)
    return g


def main() -> None:
    g = make_test_graph()
    cliques, anticliques = count_cliques_and_anticliques(g)
    print("Vertices:", list(range(g.vcount())))
    print("Edges:", sorted(g.get_edgelist()))
    print(f"Non-empty cliques: {cliques}")
    print(f"Non-empty anticliques (independent sets): {anticliques}")


if __name__ == "__main__":
    main()
