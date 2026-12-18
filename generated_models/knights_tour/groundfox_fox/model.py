# knights_tour: a FOX model for GroundFOX from DCP Rosetta.
#
# A knight's tour is a sequence of moves of a knight on a chessboard such that the knight
# visits every square exactly once (without returning to the starting square). The objective
# is to find a knight's tour on a chessboard. The tour is represented by integers from 0 to
# `n*n-1`, where n is the size of the chessboard.
#
# Print the chessboard (x) as a list of lists of integers from 0 to `n*n-1`, where each
# integer represents the move number of the knight.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/knights_tour.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py knights_tour.json --check
# Model: x(r, c, k) says that the knight is on square (r, c) at move number k. Rk(r, k) says that
# move k is in row r. Data: the rows, columns and move numbers 0..n*n-1, the successor pairs
# Next(k, k+1), and the knight-move table KN (square to square). The theory chooses the tour.

from dcp_fox import structure_block


def fox(instance):
    n = instance["n"]
    # The eight knight moves (row change, column change).
    moves = [(1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1)]
    # KN(r, c, s, t): a knight on square (r, c) can jump to square (s, t) on the board.
    kn = [(r, c, r + dr, c + dc)
          for r in range(n) for c in range(n) for dr, dc in moves
          if 0 <= r + dr < n and 0 <= c + dc < n]
    cells = n * n
    structure = structure_block({
        # domain: the numbers 0..cells-1.
        "domain": range(cells),
        # Row: the rows 0..n-1.
        "Row": range(n),
        # Col: the columns 0..n-1.
        "Col": range(n),
        # Val: the move numbers 0..cells-1.
        "Val": range(cells),
        # Next(k, k+1): the move after move k.
        "Next": [(k, k + 1) for k in range(cells - 1)],
        # KN: see above (knight moves on the board).
        "KN": kn,
    })
    return """
invocabulary { Row/1 Col/1 Val/1 Next/2 KN/4 }
outvocabulary { x/3 Rk/2 }
theory {
    // Each square has exactly one move number.
    ! r [Row(r)] : ! c [Col(c)] : ? k [Val(k)] : x(r, c, k).
    ! r [Row(r)] : ! c [Col(c)] : ! k [Val(k)] : ! j [Val(j) & k ~= j] : ~x(r, c, k) | ~x(r, c, j).
    // Each move number is on exactly one square (helper Rk gives its row).
    ! k [Val(k)] : ? r [Row(r)] : Rk(r, k).
    ! k [Val(k)] : ! r [Row(r)] : ? c [Col(c)] : x(r, c, k) | ~Rk(r, k).
    ! k [Val(k)] : ! r [Row(r)] : ! c [Col(c)] : ! s [Row(s)] : ! t [Col(t) & (r ~= s | c ~= t)] : ~x(r, c, k) | ~x(s, t, k).
    // Move k+1 is a knight's move from the square of move k.
    ! k : ! j [Next(k, j)] : ! r [Row(r)] : ! c [Col(c)] : ? s [Row(s)] : ? t [KN(r, c, s, t)] : x(s, t, j) | ~x(r, c, k).
    // The square of move j is a knight's move from the square of the move before it.
    ! j [Val(j)] : ! k [Next(k, j)] : ! s [Row(s)] : ! t [Col(t)] : ? r [Row(r)] : ? c [KN(r, c, s, t)] : x(r, c, k) | ~x(s, t, j).
}
""" + structure
