# broken_weights: a FOX model for GroundFOX from DCP Rosetta.
#
# A merchant had a measuring weight that broke into a number of pieces as the result of a
# fall. When the pieces were subsequently weighed, it was found that the weight of each piece
# was a whole number of pounds and that the pieces could be used to weigh every integral
# weight between 1 and the total weight. What were the weights of the pieces?
#
# Note that since this was a 17th-century merchant, he of course used a balance scale to weigh
# things. So, for example, he could use a 1-pound weight and a 4-pound weight to weigh a
# 3-pound object, by placing the 3-pound object and 1-pound weight on one side of the scale,
# and the 4-pound weight on the other side.
#
# Print the weights of the pieces (weights) as a list of integers.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/broken_weights.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py broken_weights.json --check
# Model: weights(i, v) gives piece i the weight v. Tot and R are helper chains (the running total
# and the reachable scale offsets), and Ap records the placement that makes a weight reachable.
# Data: the piece, value, step and offset tables built in structure(). The theory chooses the weights.

"""broken_weights: a FOX model for GroundFOX from DCP Rosetta.

weights(i, v): piece i (0 .. n-1) weighs v in 1..m, and the pieces sum to m (the total
weight). Tot is a deterministic chain over the pieces: it forces the total to be m.
R(l, r): sum r - m is reachable as a signed sum (-1, 0 or +1 per piece) of the first l pieces,
with offset m. R is exact: R(l+1, r) holds only with a witness Ap(l, r, mv) for a move mv
(piece l on the left or on the right, value v = mv or mv - m) from a source state that R
reaches. Every target t in 1..m must be reachable after all n pieces.
"""

from dcp_fox import structure_block


def fox(instance):
    n = instance["n"]
    m = instance["m"]
    # Hand-derived bound: offsets run from -m to +m, so shifted sums run over 0..2m.
    top = 2 * m
    # Dst(s, mv, r): a move mv takes offset s to offset r (mv <= m: add weight mv on the left;
    # mv > m: subtract weight mv - m on the right); only if r stays in 0..2m.
    dst = []
    for s in range(top + 1):
        for mv in range(1, top + 1):
            v = mv if mv <= m else mv - m
            r = s + v if mv <= m else s - v
            if 0 <= r <= top:
                dst.append((s, mv, r))
    # Src(r, mv, s): the same move seen backwards, from the reached offset r to its source s.
    src = [(r, mv, s) for (s, mv, r) in dst]
    has_src = {(r, mv) for (r, mv, _) in src}
    # NoSrc(r, mv): offset r cannot be reached by move mv from any offset.
    nosrc = [(r, mv) for r in range(top + 1) for mv in range(1, top + 1) if (r, mv) not in has_src]
    structure = structure_block({
        # Piece: the piece indexes 0..n-1.
        "Piece": range(n),
        # Nx(l, l+1): the next piece after piece l.
        "Nx": [(l, l + 1) for l in range(n)],
        # Zero: the first piece index 0.
        "Zero": [0],
        # Last: the index n (after all pieces).
        "Last": [n],
        # Sm: the shifted scale offsets 0..2m.
        "Sm": range(top + 1),
        # Val: the possible piece weights 1..m (a piece cannot weigh more than the total).
        "Val": range(1, m + 1),
        # Start: the shifted offset m, which is the empty scale (offset 0).
        "Start": [m],
        # Fin: the shifted offsets m+1..2m, i.e. the positive weights 1..m.
        "Fin": range(m + 1, top + 1),
        # Mv: the move codes 1..2m (1..m: piece on the left; m+1..2m: piece on the right).
        "Mv": range(1, top + 1),
        # MvV(mv, v): move mv uses a piece of weight v (v = mv, or mv - m for right-side moves).
        "MvV": [(mv, mv if mv <= m else mv - m) for mv in range(1, top + 1)],
        # Src: see above, the backward form of Dst.
        "Src": src,
        # Dst: see above, the forward form of a move.
        "Dst": dst,
        # NoSrc: (offset, move) pairs that no offset can reach.
        "NoSrc": nosrc,
        # TSm: the running total 0..n*m (hand-derived: n pieces of at most m pounds).
        "TSm": range(n * m + 1),
        # TAdd(s, v, r): running total s plus piece weight v gives r (not above n*m).
        "TAdd": [(s, v, s + v) for s in range(n * m + 1) for v in range(1, m + 1) if s + v <= n * m],
        # TSNe: every running total except m (used to force the final total to be m).
        "TSNe": [s for s in range(n * m + 1) if s != m],
    })
    return """
invocabulary { Piece/1 Nx/2 Zero/1 Last/1 Sm/1 Val/1 Start/1 Fin/1 Mv/1 MvV/2 Src/3 Dst/3 NoSrc/2
               TSm/1 TAdd/3 TSNe/1 }
outvocabulary { weights/2 Tot/2 R/2 Ap/3 }
theory {
    // Each piece has exactly one weight, a whole number of pounds from 1 to m.
    ! i [Piece(i)] : ? v [Val(v)] : weights(i, v).
    ! i [Piece(i)] : ! v [Val(v)] : ! w [Val(w) & v ~= w] : ~weights(i, v) | ~weights(i, w).

    // The pieces add up to the total weight m (Tot is the running total of the pieces).
    ! u [u = 0] : Tot(0, 0).
    ! i [Piece(i)] : ! j [Nx(i, j)] : ! s [TSm(s)] : ! v [Val(v)] : ! r [TAdd(s, v, r)] : ~Tot(i, s) | ~weights(i, v) | Tot(j, r).
    ! l [Last(l)] : ! s [TSNe(s)] : ~Tot(l, s).

    // R: a scale offset (shifted by m) is reachable after the first l pieces. Before any piece it is m.
    ! l [Zero(l)] : ! u [Start(u)] : R(l, u).
    ! l [Zero(l)] : ! r [Sm(r) & ~Start(r)] : ~R(l, r).

    // A reachable offset stays reachable when the next piece is left out, or the next piece is placed.
    ! l : ! lp [Nx(l, lp)] : ! r [Sm(r)] : ~R(l, r) | R(lp, r).
    ! l : ! lp [Nx(l, lp)] : ! r [Sm(r)] : ? mv [Mv(mv)] : Ap(l, r, mv) | R(l, r) | ~R(lp, r).

    // A placement (Ap) needs a reachable source offset and the matching piece weight.
    ! l [Piece(l)] : ! r [Sm(r)] : ! mv [Mv(mv)] : ! s [Src(r, mv, s)] : ~Ap(l, r, mv) | R(l, s).
    ! l [Piece(l)] : ! r [Sm(r)] : ! mv [Mv(mv)] : ! v [MvV(mv, v)] : ~Ap(l, r, mv) | weights(l, v).
    ! l [Piece(l)] : ! r [Sm(r)] : ! mv [NoSrc(r, mv)] : ~Ap(l, r, mv).
    ! l [Piece(l)] : ! s [Sm(s)] : ! mv [Mv(mv)] : ! v [MvV(mv, v)] : ! r [Dst(s, mv, r)] : ~R(l, s) | ~weights(l, v) | Ap(l, r, mv).

    // Every weight from 1 to m must be reachable on the scale after all pieces.
    ! l [Last(l)] : ! r [Fin(r)] : R(l, r).
}
""" + structure
