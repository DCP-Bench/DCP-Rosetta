# dinner: a FOX model for GroundFOX from DCP Rosetta.
#
# My son came to me the other day and said, 'Dad, I need help with a math problem.' The
# problem went like this:
#
# * We're going out to dinner taking 1-6 grandparents, 1-10 parents and/or 1-40 children *
# Grandparents cost $3 for dinner, parents $2 and children $0.50 * There must be 20 total
# people at dinner and it must cost $20 * How many grandparents, parents and children are
# going to dinner?
#
# Print the number of grandparents, parents and children going to dinner (grandparents,
# parents, children).
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/dinner.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py dinner.json --check
# Model: grandparents(g), parents(p) and children(c) say how many of each go to dinner.
# Data: the allowed counts (1-6, 1-10, 1-40), the table Tot of triples with 20 people, and the
# table Cost of triples costing $20. The theory chooses the three counts.

# dinner: a FOX model for GroundFOX from DCP Rosetta.

from dcp_fox import structure_block


def fox(instance):
    # Money in cents: grandparent 300, parent 200, child 50; total cost $20.
    G = range(1, 7)
    P = range(1, 11)
    C = range(1, 41)
    structure = structure_block({
        # G, P, C: the allowed counts of grandparents (1-6), parents (1-10) and children (1-40).
        "G": G,
        "P": P,
        "C": C,
        # Tot(g, p, c): g + p + c = 20, the party has 20 people.
        "Tot": [(g, p, c) for g in G for p in P for c in C if g + p + c == 20],
        # Cost(g, p, c): 300g + 200p + 50c = 2000 cents, the bill is $20.
        "Cost": [(g, p, c) for g in G for p in P for c in C if 300 * g + 200 * p + 50 * c == 2000],
    })
    return """
invocabulary { G/1 P/1 C/1 Tot/3 Cost/3 }
outvocabulary { grandparents/1 parents/1 children/1 }
theory {
    // There is exactly one number of grandparents, of parents and of children.
    ? g [G(g)] : grandparents(g).
    ! g [G(g)] : ! h [G(h) & g ~= h] : ~grandparents(g) | ~grandparents(h).
    ? p [P(p)] : parents(p).
    ! p [P(p)] : ! q [P(q) & p ~= q] : ~parents(p) | ~parents(q).
    ? c [C(c)] : children(c).
    ! c [C(c)] : ! d [C(d) & c ~= d] : ~children(c) | ~children(d).
    // The total number of people is 20.
    ! g [G(g)] : ! p [P(p)] : ! c [C(c) & ~Tot(g, p, c)] : ~grandparents(g) | ~parents(p) | ~children(c).
    // The total cost is $20.
    ! g [G(g)] : ! p [P(p)] : ! c [C(c) & ~Cost(g, p, c)] : ~grandparents(g) | ~parents(p) | ~children(c).
}
""" + structure
