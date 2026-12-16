# csplib_024_langford: a FOX model for GroundFOX from DCP Rosetta.
#
# Consider two sets of the numbers from 1 to k. The problem is to arrange the 2k numbers in
# the two sets into a single sequence in which the two 1’s appear one number apart, the two
# 2’s appear two numbers apart, ..., and the two k's appear k numbers apart.
#
# Print the solution sequence (sol) as a list of 2k integers from 1 to k.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/csplib_024_langford.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py csplib_024_langford.json --check
# Model: sol(p, v) says that position p of the sequence holds value v (each value twice).
# First(v, p) marks the first copy of v at position p; its second copy is then at q = p + v + 1.
# Data: the positions, the values 1..k, and the pairs of positions Far(v, p, q) with q = p + v + 1.
# The theory chooses the sequence.

from dcp_fox import structure_block


def fox(instance):
    k = instance["k"]
    n = 2 * k
    # Far(v, p, q): the first copy of v at p and the second copy at q = p + v + 1 (both in 0..n-1).
    far = [(v, p, p + v + 1) for v in range(1, k + 1) for p in range(n) if p + v + 1 < n]
    structure = structure_block({
        # Pos: the 2k positions 0..n-1.
        "Pos": list(range(n)),
        # Val: the values 1..k.
        "Val": list(range(1, k + 1)),
        # Far: see above.
        "Far": far,
        # Left(v, p): v may have its first copy at p (the first column of Far).
        "Left": [(v, p) for (v, p, _) in far],
        # Reach(v, r): v may have its second copy at r (the last column of Far).
        "Reach": [(v, r) for (v, _, r) in far],
    })
    return """
invocabulary { Pos/1 Val/1 Left/2 Far/3 Reach/2 }
outvocabulary { sol/2 First/2 }
theory {
    // Each position holds exactly one value.
    ! p [Pos(p)] : ? v [Val(v)] : sol(p, v).
    ! p [Pos(p)] : ! v [Val(v)] : ! w [Val(w) & ~(v = w)] : ~sol(p, v) | ~sol(p, w).

    // Each value has exactly one first copy, at a position where its second copy still fits.
    ! v [Val(v)] : ? p [Left(v, p)] : First(v, p).
    ! v [Val(v)] : ! p [Left(v, p)] : ! q [Left(v, q) & ~(p = q)] : ~First(v, p) | ~First(v, q).
    ! v [Val(v)] : ! p [Pos(p) & ~Left(v, p)] : ~First(v, p).

    // The first copy of v is at its position; the second copy is v + 1 positions further on.
    ! v [Val(v)] : ! p [Left(v, p)] : ~First(v, p) | sol(p, v).
    ! v [Val(v)] : ! p [Left(v, p)] : ! q [Far(v, p, q)] : ~First(v, p) | sol(q, v).

    // A position holds v only as the first copy, or as the second copy of v (Far).
    ! v [Val(v)] : ! p [Reach(v, p)] : ? q [Far(v, q, p)] : First(v, q) | ~sol(p, v) | First(v, p).
    ! v [Val(v)] : ! p [Pos(p) & ~Reach(v, p)] : ~sol(p, v) | First(v, p).
}
""" + structure
