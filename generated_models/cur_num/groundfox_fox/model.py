# cur_num: a FOX model for GroundFOX from DCP Rosetta.
#
# The number 48 has this peculiarity, that if you add 1 to it the result is a square number,
# and if you add 1 to its half, you also get a square number.
#
# Print another number with this peculiarity (peculiar) between 1 and 10000.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/cur_num.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py cur_num.json --check
# Model: peculiar(v) says that v is the chosen number. Pre(v) is a helper marker that holds from
# the chosen number upwards, which keeps the choice to one number.
# Data: the values 1..10000, the successor pairs, the set Sq (v + 1 is a square), the set Half
# (v is even and v / 2 + 1 is a square) and Known = {48}. The theory picks one value.

from dcp_fox import structure_block


def _is_square(n):
    r = int(n ** 0.5)
    while r * r > n:
        r -= 1
    while (r + 1) * (r + 1) <= n:
        r += 1
    return r * r == n


def fox(instance):
    # Hand-chosen range: the problem asks for a number between 1 and 10000.
    top = 10000
    values = list(range(1, top + 1))
    # Sq: the values v with v + 1 a square.
    sq = [p for p in values if _is_square(p + 1)]
    # Half: the even values v with v / 2 + 1 a square.
    half = [p for p in values if p % 2 == 0 and _is_square(p // 2 + 1)]
    structure = structure_block({
        # domain: the numbers 0..top.
        "domain": range(0, top + 1),
        # Val: the candidate numbers 1..top.
        "Val": values,
        # Next(v, v+1): the following number.
        "Next": [(v, v + 1) for v in range(1, top)],
        # Sq: see above (v + 1 is a square).
        "Sq": sq,
        # Half: see above (v / 2 + 1 is a square, v even).
        "Half": half,
        # Known: the number 48, which the statement uses as the example.
        "Known": [48],
    })
    return """
invocabulary { Val/1 Next/2 Sq/1 Half/1 Known/1 }
outvocabulary { peculiar/1 Pre/1 }
theory {
    // Pick one number between 1 and 10000.
    ? v [Val(v)] : peculiar(v).
    // Its successor is a square.
    ! v [Val(v) & ~Sq(v)] : ~peculiar(v).
    // Its half plus one is a square.
    ! v [Val(v) & ~Half(v)] : ~peculiar(v).
    // The number 48 is already known, so it is not the answer.
    ! v [Known(v)] : ~peculiar(v).

    // Helper marker: from the chosen number upwards, Pre holds (so no later number is chosen).
    ! v [Val(v)] : ~peculiar(v) | Pre(v).
    ! v : ! w [Next(v, w)] : ~Pre(v) | Pre(w).
    ! v : ! w [Next(v, w)] : ~Pre(v) | ~peculiar(w).
}
""" + structure
