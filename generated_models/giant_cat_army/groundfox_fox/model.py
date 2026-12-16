# giant_cat_army: a FOX model for GroundFOX from DCP Rosetta.
#
# Basically you start with [0], then you build this list by using one of three operations:
# adding 5, adding 7, or taking sqrt. You successfully complete the game when you have managed
# to build a list such that 2,10 and 14 appear on the list, in that order, and there can be
# other numbers between them.
#
# The rules also require that all the elements are distinct, they're all <=60 and are all only
# integers. For example, starting with [0], you can apply (add5, add7, add5), which would
# result in [0, 5, 12, 17], but since it doesn't have 2,10,14 in that order it doesn't satisfy
# the game.
#
# Print the sequence of integers (x) that satisfies the above conditions in the correct order
# starting from 0, ending with 14, and has length of 24.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/giant_cat_army.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py giant_cat_army.json --check
# Model: x(p, v) says that the list has the value v at position p (positions 0..23). s2(p) and
# got(p) are helper markers: s2(p) holds when 2 has appeared at or before position p, and got(p)
# when 10 has appeared at or before p after a 2. Data: the positions, the successor pairs,
# the values 0..60, the order table Lt and the operation table Step (a to a + 5, a + 7, or b to
# b when a = b * b). The theory chooses the list.

# giant_cat_army: a FOX model for GroundFOX from DCP Rosetta.

from dcp_fox import structure_block


def fox(instance):
    # Operations: add 5, add 7, integer square root (a = b*b maps to b); values in 0..60.
    top = 60
    step = set()
    for a in range(top + 1):
        for d in (5, 7):
            if a + d <= top:
                step.add((a, a + d))
    for b in range(top + 1):
        if b * b <= top:
            step.add((b * b, b))
    structure = structure_block({
        # Pos: the 24 positions 0..23 of the list.
        "Pos": range(24),
        # Nxt(p, p+1): the next position.
        "Nxt": [(p, p + 1) for p in range(23)],
        # First: position 0.
        "First": [0],
        # Last: position 23.
        "Last": [23],
        # Val: the values 0..60.
        "Val": range(top + 1),
        # Lt(a, b): a < b for two values.
        "Lt": [(a, b) for a in range(top + 1) for b in range(a + 1, top + 1)],
        # Step(a, b): b can be obtained from a by one operation (a + 5, a + 7, or the root b of a = b * b).
        "Step": sorted(step),
    })
    return """
invocabulary { Pos/1 Nxt/2 First/1 Last/1 Val/1 Lt/2 Step/2 }
outvocabulary { x/2 s2/1 got/1 }
theory {
    // The list starts at 0 and ends at 14.
    ! p [First(p)] : x(p, 0).
    ! p [Last(p)] : x(p, 14).
    // Each position holds exactly one value, and no value is repeated.
    ! p [Pos(p)] : ? v [Val(v)] : x(p, v).
    ! p [Pos(p)] : ! v [Val(v)] : ! w [Val(w) & Lt(v, w)] : ~x(p, v) | ~x(p, w).
    ! p [Pos(p)] : ! q [Pos(q) & Lt(p, q)] : ! v [Val(v)] : ~x(p, v) | ~x(q, v).
    // Each next value comes from the previous one by one of the operations (add 5, add 7, square root).
    ! p [Pos(p)] : ! q [Nxt(p, q)] : ! a [Val(a) & ~? b : Step(a, b)] : ~x(p, a).
    ! p [Pos(p)] : ! q [Nxt(p, q)] : ! a [Val(a) & ? b : Step(a, b)] : ? b [Step(a, b)] : x(q, b) | ~x(p, a).
    // 2, then 10, then 14 appear in that order: s2(p) = 2 seen at or before p, got(p) = 2 then 10 seen
    // at or before p; 14 is the last value, so got must hold at the last position.
    ! p [Pos(p)] : ~x(p, 2) | s2(p).
    ! q [Pos(q)] : ! p [Nxt(p, q)] : ~s2(q) | s2(p) | x(q, 2).
    ! p [First(p)] : ~s2(p) | x(p, 2).
    ! p [First(p)] : ~got(p).
    ! q [Pos(q)] : ! p [Nxt(p, q)] : ~got(q) | got(p) | x(q, 10).
    ! q [Pos(q)] : ! p [Nxt(p, q)] : ~got(q) | got(p) | s2(p).
    ! p [Last(p)] : got(p).
}
""" + structure
