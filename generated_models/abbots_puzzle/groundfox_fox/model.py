# abbots_puzzle: a FOX model for GroundFOX from DCP Rosetta.
#
# If 100 bushels of corn were distributed among 100 people such that each man received three
# bushels, each woman two, and each child half a bushel, and there are five times as many
# women as men, find the number of men, women, and children.
#
# Print the number of men, women, and children (men, women, children).
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/abbots_puzzle.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py abbots_puzzle.json --check
# Model: men(v), women(v) and children(v) say that v is the number of men, women and children.
# Data: the counts 0..100 and the tables Five, Eq1 and Eq2 (built in structure()). The theory
# chooses the three numbers; the data contains no answer.

from dcp_fox import structure_block


def fox(instance):
    # Statement constants: 100 people, 100 bushels; a man takes 3, a woman 2, a child 1/2.
    # The bushels are doubled (200 half-bushels) so that all numbers are integers.
    people, bushels = 100, 200
    V = range(people + 1)
    structure = structure_block({
        # Val: every possible count, 0..100 (hand-derived: no group is larger than the 100 people).
        "Val": list(V),
        # Five(m, w): w = 5m, i.e. w women for m men with five times as many women.
        "Five": [(m, 5 * m) for m in V if 5 * m <= people],
        # Eq1(m, w, c): c = 100 - m - w, the children needed to make up 100 people.
        "Eq1": [(m, w, people - m - w) for m in V for w in V if people - m - w >= 0],
        # Eq2(m, w, c): c = 200 - 6m - 4w, the children that use exactly the 200 half-bushels.
        "Eq2": [(m, w, bushels - 6 * m - 4 * w) for m in V for w in V
                if 0 <= bushels - 6 * m - 4 * w <= people],
    })
    return """
invocabulary { Val/1 Five/2 Eq1/3 Eq2/3 }
outvocabulary { men/1 women/1 children/1 }
theory {
    // There is exactly one number of men, one number of women and one number of children.
    ? v [Val(v)] : men(v).
    ! v [Val(v)] : ! u [Val(u) & v ~= u] : ~men(v) | ~men(u).
    ? v [Val(v)] : women(v).
    ! v [Val(v)] : ! u [Val(u) & v ~= u] : ~women(v) | ~women(u).
    ? v [Val(v)] : children(v).
    ! v [Val(v)] : ! u [Val(u) & v ~= u] : ~children(v) | ~children(u).

    // There are five times as many women as men.
    ! m [Val(m)] : ! w [Val(w) & ~Five(m, w)] : ~men(m) | ~women(w).

    // There are 100 people in all: the children are the ones left over.
    ! m [Val(m)] : ! w [Val(w) & ~? c : Eq1(m, w, c)] : ~men(m) | ~women(w).

    // The 100 bushels are shared: a man takes 3, a woman 2, a child half a bushel.
    ! m [Val(m)] : ! w [Val(w) & ~? c : Eq2(m, w, c)] : ~men(m) | ~women(w).

    // The children count must agree with both the people count and the bushel count.
    ! m [Val(m)] : ! w [Val(w)] : ! c [Eq1(m, w, c)] : ~men(m) | ~women(w) | children(c).
    ! m [Val(m)] : ! w [Val(w)] : ! c [Eq2(m, w, c)] : ~men(m) | ~women(w) | children(c).
}
""" + structure
