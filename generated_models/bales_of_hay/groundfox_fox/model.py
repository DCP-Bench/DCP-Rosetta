# bales_of_hay: a FOX model for GroundFOX from DCP Rosetta.
#
# You have a number of bales of hay.
#
# For some reason, instead of being weighed individually, they were weighed in all possible
# combinations of two. The weights of each of these combinations were written down and
# arranged in numerical order, without keeping track of which weight matched which pair of
# bales. The weights are given in a list.
#
# Print the weight of each bale (bales) as a list of integers.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/bales_of_hay.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py bales_of_hay.json --check
# Model: bales(i, v) gives bale i the weight v, and pairw(p, w) matches each pair p of bales to
# one listed weight w. Data: the bales, the pairs, the listed weights (Wt), and the table Sum of
# a + b = c. The theory chooses the bale weights; each pair must weigh a listed weight.

# bales_of_hay: a FOX model for GroundFOX from DCP Rosetta.

from dcp_fox import structure_block


def fox(instance):
    n = instance["n"]
    weights = instance["weights"]
    m = len(weights)
    # Hand-derived bound: a bale weighs at most the heaviest listed pair weight (weights are >= 0).
    top = max(weights) if weights else 0
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
    structure = structure_block({
        # Bale: the bale indexes 0..n-1.
        "Bale": range(n),
        # Pair: the pair indexes, one per unordered pair of bales.
        "Pair": range(len(pairs)),
        # WIdx: the indexes of the listed weights.
        "WIdx": range(m),
        # Val: the possible bale weights 0..top.
        "Val": range(top + 1),
        # PairOf(p, i, j): pair p is made of bales i and j.
        "PairOf": [(p, i, j) for p, (i, j) in enumerate(pairs)],
        # Wt(w, s): the listed weight number w has value s.
        "Wt": [(w, weights[w]) for w in range(m)],
        # Sum(a, b, c): a + b = c, all within 0..top.
        "Sum": [(a, b, a + b) for a in range(top + 1) for b in range(top + 1 - a)],
    })
    return """
invocabulary { Bale/1 Pair/1 WIdx/1 Val/1 PairOf/3 Wt/2 Sum/3 }
outvocabulary { bales/2 pairw/2 }
theory {
    // Each bale has exactly one weight.
    ! i [Bale(i)] : ? v [Val(v)] : bales(i, v).
    ! i [Bale(i)] : ! v [Val(v)] : ! u [Val(u) & v ~= u] : ~bales(i, v) | ~bales(i, u).

    // Each pair of bales is matched with exactly one listed weight.
    ! p [Pair(p)] : ? w [WIdx(w)] : pairw(p, w).
    ! p [Pair(p)] : ! w [WIdx(w)] : ! u [WIdx(u) & w ~= u] : ~pairw(p, w) | ~pairw(p, u).

    // Each listed weight belongs to exactly one pair.
    ! w [WIdx(w)] : ? p [Pair(p)] : pairw(p, w).
    ! w [WIdx(w)] : ! p [Pair(p)] : ! q [Pair(q) & p ~= q] : ~pairw(p, w) | ~pairw(q, w).

    // The two bales of a pair weigh together the listed weight matched to that pair.
    ! p [Pair(p)] : ! w [WIdx(w)] : ! s [Wt(w, s)] : ! i [Bale(i)] : ! j [PairOf(p, i, j)] : ! v [Val(v)] : ! u [Val(u) & ~Sum(v, u, s)] : ~pairw(p, w) | ~bales(i, v) | ~bales(j, u).
}
""" + structure
