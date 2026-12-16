# de_bruijn_sequence: a FOX model for GroundFOX from DCP Rosetta.
#
# In combinatorial mathematics, a de Bruijn sequence of order n on a size-k alphabet A is a
# cyclic sequence in which every possible length-n string on A occurs exactly once as a
# substring. Such a sequence is denoted by B(k, n) and has length k^n.
#
# Print the de Bruijn sequence (de_bruijn) of a given order on a given size alphabet as a list
# of integers.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/de_bruijn_sequence.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py de_bruijn_sequence.json --check
# Model: de_bruijn(p, d) says that the digit at position p of the cyclic sequence is d. C(l, p, c)
# is a helper: the code c (the digits read so far, as a number) of the window starting at position
# p after l steps. Data: the positions, codes, digits, levels, the cyclic shift table Ofs and the
# append table Ext (code c followed by digit d gives e). The theory chooses the digits.

from dcp_fox import structure_block


def fox(instance):
    base = instance["base"]
    n = instance["n"]
    # The sequence has base^n positions, one per length-n string.
    size = base ** n
    structure = structure_block({
        # Pos: the positions 0..size-1 of the cyclic sequence.
        "Pos": list(range(size)),
        # Code: the codes 0..size-1 (one per length-n string).
        "Code": list(range(size)),
        # Dig: the digits 0..base-1.
        "Dig": list(range(base)),
        # Lev: the steps 0..n.
        "Lev": list(range(n + 1)),
        # Top: the last step n.
        "Top": [n],
        # Nxt(l, l+1): the next step.
        "Nxt": [(l, l + 1) for l in range(n)],
        # Ofs(l, p, q): q is the position l steps after p, wrapping around the cycle.
        "Ofs": [(l, p, (p + l) % size) for l in range(n) for p in range(size)],
        # Ext(c, d, e): appending digit d to code c gives code e (only if e is a valid code).
        "Ext": [(c, d, c * base + d) for c in range(size) for d in range(base) if c * base + d < size],
    })
    return """
invocabulary { Pos/1 Code/1 Dig/1 Lev/1 Top/1 Nxt/2 Ofs/3 Ext/3 }
outvocabulary { de_bruijn/2 C/3 }
theory {
    // Each position of the sequence holds exactly one digit.
    ! p [Pos(p)] : ? d [Dig(d)] : de_bruijn(p, d).
    ! p [Pos(p)] : ! d [Dig(d)] : ! e [Dig(e) & ~(d = e)] : ~de_bruijn(p, d) | ~de_bruijn(p, e).

    // Each window (read cyclically from its position) gets a code, built one digit per step.
    ! p [Pos(p)] : C(0, p, 0).
    ! l [Lev(l)] : ! p [Pos(p)] : ! c [Code(c)] : ! e [Code(e) & ~(c = e)] : ~C(l, p, c) | ~C(l, p, e).
    ! l [Lev(l)] : ! j [Nxt(l, j)] : ! p [Pos(p)] : ! q [Ofs(l, p, q)] : ! d [Dig(d)] : ! c [Code(c)] : ! e [Ext(c, d, e)] : ~C(l, p, c) | ~de_bruijn(q, d) | C(j, p, e).

    // In the final level every code occurs at most once, so every length-n string occurs once.
    ! t [Top(t)] : ! c [Code(c)] : ! p [Pos(p)] : ! q [Pos(q) & ~(p = q)] : ~C(t, p, c) | ~C(t, q, c).
}
""" + structure
