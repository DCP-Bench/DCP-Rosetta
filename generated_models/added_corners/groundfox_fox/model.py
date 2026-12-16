# added_corners: a FOX model for GroundFOX from DCP Rosetta.
#
# Enter the digits 1 through 8 into the eight positions around the edge of a 3 by 3 grid whose
# centre is empty, using each digit exactly once. The corners are circles (C) and the middles
# of the sides are squares (F):
#
# ```text C F C F F C F C ```
#
# The number in each square must equal the sum of the numbers in the two circles adjoining it.
#
# Print the values for each position (positions), starting from the top left corner and moving
# like reading a book, i.e., left to right, top to bottom.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/added_corners.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py added_corners.json --check
# Model: positions(i, v) says that position i (0..7, reading order) holds digit v.
# Data: the positions, the digits, the squares with their two circles (Sq) and the sum table Add.
# The theory chooses the digit in each position.

from dcp_fox import structure_block


def fox(instance):
    # Positions 0..7 read like a book: 0 TL, 1 TM, 2 TR, 3 ML, 4 MR, 5 BL, 6 BM, 7 BR.
    # Each square (1 TM, 3 ML, 4 MR, 6 BM) is the sum of its two adjoining circles.
    structure = structure_block({
        # Pos: the eight positions, 0..7 (see above).
        "Pos": range(8),
        # Val: the digits 1..8, each used once.
        "Val": range(1, 9),
        # Sq(s, c1, c2): square position s sits between circle positions c1 and c2.
        "Sq": [(1, 0, 2), (3, 0, 5), (4, 2, 7), (6, 5, 7)],
        # Add(a, b, c): a + b = c, with a, b, c all digits 1..8.
        "Add": [(a, b, a + b) for a in range(1, 9) for b in range(1, 9) if a + b <= 8],
    })
    return """
invocabulary { Pos/1 Val/1 Sq/3 Add/3 }
outvocabulary { positions/2 }
theory {
    // Each position holds exactly one digit.
    ! i [Pos(i)] : ? v [Val(v)] : positions(i, v).
    ! i [Pos(i)] : ! v [Val(v)] : ! w [Val(w) & v ~= w] : ~positions(i, v) | ~positions(i, w).

    // Each digit is used exactly once.
    ! v [Val(v)] : ? i [Pos(i)] : positions(i, v).
    ! v [Val(v)] : ! i [Pos(i)] : ! j [Pos(j) & i ~= j] : ~positions(i, v) | ~positions(j, v).

    // The number in each square is the sum of the two circles next to it.
    ! s [Pos(s)] : ! c1 [Pos(c1)] : ! c2 [Sq(s, c1, c2)] : ! a [Val(a)] : ! b [Val(b)] : ! c [Val(c) & ~Add(a, b, c)] : ~positions(c1, a) | ~positions(c2, b) | ~positions(s, c).
}
""" + structure
