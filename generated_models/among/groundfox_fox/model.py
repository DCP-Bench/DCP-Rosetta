# among: a FOX model for GroundFOX from DCP Rosetta.
#
# Find an array x of n integers between 0 and 7, inclusive, such that exactly m of them take
# one of the values in v. The other elements may take any other value in that range.
#
# Print the array x (x).
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/among.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py among.json --check
# Model: x(i, v) says that element i of the array takes value v. S(k, c) is a helper running
# count: after the first k elements, exactly c of them take a value in v.
# Data: the positions, the counts, the values 0..7, the values in v (InV), and the step tables.
# The theory chooses x.

from dcp_fox import structure_block


def fox(instance):
    n = instance["n"]
    m = instance["m"]
    v = instance["v"]
    in_range = sorted({a for a in v if 0 <= a <= 7})
    # Hand-chosen bound: large enough for every index and count (n, m and the 8 values), plus 2.
    top = max(n, m, 8) + 2
    structure = structure_block({
        # domain: the numbers used as indexes and counts, 0..top-1.
        "domain": range(top),
        # Pos: the element indexes 0..n-1.
        "Pos": range(n),
        # Ks: the prefix lengths 0..n (state index of the running count).
        "Ks": range(n + 1),
        # Cs: the counter values 0..n.
        "Cs": range(n + 1),
        # Val: the array values 0..7.
        "Val": range(8),
        # InV: the values that count (those in v, restricted to 0..7).
        "InV": in_range,
        # Step(k, k+1): the next prefix length after k.
        "Step": [(k, k + 1) for k in range(n)],
        # Succ(c, c+1): the next counter value.
        "Succ": [(c, c + 1) for c in range(n)],
        # Last: the final prefix length n.
        "Last": [n],
        # Target: the counter value m that is required at the end.
        "Target": [m],
    })
    return """
invocabulary { Pos/1 Val/1 InV/1 Ks/1 Cs/1 Step/2 Succ/2 Last/1 Target/1 }
outvocabulary { x/2 S/2 }
theory {
    // Each element of the array takes exactly one value from 0..7.
    ! i [Pos(i)] : ? v [Val(v)] : x(i, v).
    ! i [Pos(i)] : ! v [Val(v)] : ! w [Val(w) & v ~= w] : ~x(i, v) | ~x(i, w).

    // The running count starts at zero.
    ! u [u = 0] : S(0, 0).
    ! k [Ks(k)] : ? c [Cs(c)] : S(k, c).
    ! k [Ks(k)] : ! c [Cs(c)] : ! d [Cs(d) & c ~= d] : ~S(k, c) | ~S(k, d).

    // Each element with a value from v raises the count by one.
    ! k [Ks(k)] : ! k1 [Step(k, k1)] : ! c [Cs(c)] : ! c1 [Succ(c, c1)] : ! v [Val(v) & InV(v)] : ~S(k, c) | ~x(k, v) | S(k1, c1).

    // Each element with any other value leaves the count as it is.
    ! k [Ks(k)] : ! k1 [Step(k, k1)] : ! c [Cs(c)] : ! v [Val(v) & ~InV(v)] : ~S(k, c) | ~x(k, v) | S(k1, c).

    // In the end exactly m elements take a value from v.
    ! k [Last(k)] : ! c [Cs(c) & ~Target(c)] : ~S(k, c).
}
""" + structure
