# futoshiki: a FOX model for GroundFOX from DCP Rosetta.
#
# The futoshiki puzzle is played on a square grid, such as 5 x 5. The objective is to place
# the numbers 1 to 5 (or whatever the dimensions are) such that each row, and column contains
# each of the digits 1 to 5. Some digits may be given at the start. In addition, inequality
# constraints are also initially specified between some of the squares, such that one must be
# higher or lower than its neighbour. These constraints must be honoured as the grid is filled
# out.
#
# Print the completed grid (grid) that satisfies the above conditions as a list of lists of
# integers.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/futoshiki.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py futoshiki.json --check
# Model: grid(r, c, v) says that the cell in row r, column c holds the digit v.
# Data: the rows, columns and digits, the given digits (Giv), the inequality signs as pairs of cells
# (Ineq), and the order table Less. The theory fills the rest of the grid.

from dcp_fox import structure_block


def fox(instance):
    values = instance["values"]
    n = len(values)
    structure = structure_block({
        # Row: the row indexes 0..n-1.
        "Row": list(range(n)),
        # Col: the column indexes 0..n-1.
        "Col": list(range(n)),
        # Val: the digits 1..n.
        "Val": list(range(1, n + 1)),
        # Less(a, b): a < b for two digits.
        "Less": [(a, b) for a in range(1, n + 1) for b in range(1, n + 1) if a < b],
        # Giv(r, c, v): cell (r, c) is given the digit v (only non-zero givens).
        "Giv": [(r, c, values[r][c]) for r in range(n) for c in range(n) if values[r][c] != 0],
        # Ineq(r1, c1, r2, c2): cell (r1, c1) must hold a smaller digit than cell (r2, c2).
        # Each inequality is a row of the instance's lt list, shifted from 1-based to 0-based.
        "Ineq": [tuple(x - 1 for x in row) for row in instance["lt"]],
    })
    return """
invocabulary { Row/1 Col/1 Val/1 Less/2 Giv/3 Ineq/4 }
outvocabulary { grid/3 }
theory {
    // Each cell holds exactly one digit.
    ! r [Row(r)] : ! c [Col(c)] : ? v [Val(v)] : grid(r, c, v).
    ! r [Row(r)] : ! c [Col(c)] : ! v [Val(v)] : ! w [Val(w) & ~(v = w)] : ~grid(r, c, v) | ~grid(r, c, w).

    // Each row and each column has no digit twice.
    ! r [Row(r)] : ! v [Val(v)] : ! c [Col(c)] : ! d [Col(d) & ~(c = d)] : ~grid(r, c, v) | ~grid(r, d, v).
    ! c [Col(c)] : ! v [Val(v)] : ! r [Row(r)] : ! s [Row(s) & ~(r = s)] : ~grid(r, c, v) | ~grid(s, c, v).

    // The given digits stay where they are.
    ! r [Row(r)] : ! c [Col(c)] : ! v [Giv(r, c, v)] : grid(r, c, v).

    // Each inequality sign is honoured: the smaller side holds the smaller digit.
    ! r1 [Row(r1)] : ! c1 [Col(c1)] : ! r2 [Row(r2)] : ! c2 [Col(c2) & Ineq(r1, c1, r2, c2)] : ! a [Val(a)] : ! b [Val(b) & ~Less(a, b)] : ~grid(r1, c1, a) | ~grid(r2, c2, b).
}
""" + structure
