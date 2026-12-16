# finding_celebrities: a FOX model for GroundFOX from DCP Rosetta.
#
# Given a list of people at a party and for each person the list of people they know at the
# party, we want to find the celebrities at the party. A celebrity is a person that everybody
# at the party knows but that only knows other celebrities. At least one celebrity is present
# at the party.
#
# Print whether each person is a celebrity or not (celebrities) as 0/1 values, with the same
# order as the input data.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/finding_celebrities.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py finding_celebrities.json --check
# Model: celebrities(p, b) says that person p is a celebrity (b = 1) or not (b = 0).
# Data: the persons, the values 0 and 1, and the tables Ne (x does not know p) and Kn (p knows q),
# both read from the party's acquaintance matrix. The theory chooses the celebrities.

from dcp_fox import structure_block


def fox(instance):
    g = instance["graph"]
    n = len(g)
    persons = list(range(n))
    # Ne: x does not know p (x != p), so p cannot be a celebrity.
    not_known = [(x, p) for p in persons for x in persons if x != p and g[x][p] == 0]
    # Kn: p knows q (q != p), so if p is a celebrity then q must be one.
    knows = [(p, q) for p in persons for q in persons if p != q and g[p][q] == 1]
    structure = structure_block({
        # domain: 0..max(n, 2).
        "domain": list(range(max(n, 2) + 1)),
        # Per: the persons 0..n-1 in the input order.
        "Per": persons,
        # Bool: the values 0 and 1.
        "Bool": [0, 1],
        "Ne": not_known,
        "Kn": knows,
    })
    return """
invocabulary { Per/1 Bool/1 Ne/2 Kn/2 }
outvocabulary { celebrities/2 }
theory {
    // Each person is a celebrity (1) or not (0).
    ! p [Per(p)] : ? b [Bool(b)] : celebrities(p, b).
    ! p [Per(p)] : ! b [Bool(b)] : ! c [Bool(c) & b ~= c] : ~celebrities(p, b) | ~celebrities(p, c).
    // A person whom somebody does not know cannot be a celebrity.
    ! p [Per(p)] : ! x [Ne(x, p)] : ~celebrities(p, 1).
    // A celebrity knows only celebrities.
    ! p [Per(p)] : ! q [Kn(p, q)] : ~celebrities(p, 1) | celebrities(q, 1).
    // At least one celebrity is present.
    ? p [Per(p)] : celebrities(p, 1).
}
""" + structure
