# session3_people_in_a_room: a FOX model for GroundFOX from DCP Rosetta.
#
# There are 13 people. 4 of them are male. They randomly enter a room one at a time. Find a
# way that the males and females enter so that the ratio of females to males in the room at
# any one time is no greater than 7/3?
#
# Print the sequence of people entering the room (sequence), as a list of booleans, where 0
# represents male and 1 represents female.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/session3_people_in_a_room.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py session3_people_in_a_room.json --check
# Model: sequence(i, b) says that the i-th person to enter is female (b = 1) or male (b = 0).
# S(k, f) is a helper running count: after k entries there are f females. Data: the 13 positions,
# the counts, the table Bad of (entries, females) pairs whose ratio is above 7/3, and the target of
# 9 females (13 people, 4 of them male). The theory chooses the order.

from dcp_fox import structure_block


def fox(instance):
    n = 13          # people
    females = 9     # 13 people, 4 males
    size = n + 1
    # Prefix of length k with f females and k - f males: f/m <= 7/3  <=>  10 f <= 7 k.
    # Bad(k, f): the prefix of length k with f females has a female/male ratio above 7/3.
    bad = [(k, f) for k in range(size) for f in range(size) if 10 * f > 7 * k]
    structure = structure_block({
        # domain: 0..size.
        "domain": range(size + 1),
        # Pos: the 13 entry positions 0..12.
        "Pos": range(n),
        # Bit: the values 0 (male) and 1 (female).
        "Bit": [0, 1],
        # Ks: the prefix lengths 0..13.
        "Ks": range(size),
        # Fv: the female counts 0..13.
        "Fv": range(size),
        # Step(k, k+1): the prefix after k entries is the one after entry k+1.
        "Step": [(k, k + 1) for k in range(n)],
        # Succ(f, f+1): one more female.
        "Succ": [(f, f + 1) for f in range(size - 1)],
        # Bad: see above.
        "Bad": bad,
        # Last: the full room, after 13 entries.
        "Last": [n],
        # Target: the 9 females in the full room.
        "Target": [females],
    })
    return """
invocabulary { Pos/1 Bit/1 Ks/1 Fv/1 Step/2 Succ/2 Bad/2 Last/1 Target/1 }
outvocabulary { sequence/2 S/2 }
theory {
    // Each entry is male (0) or female (1).
    ! i [Pos(i)] : ? b [Bit(b)] : sequence(i, b).
    ! i [Pos(i)] : ! b [Bit(b)] : ! c [Bit(c) & b ~= c] : ~sequence(i, b) | ~sequence(i, c).

    // The running count of females starts at zero and takes one value at each step.
    ! u [u = 0] : S(0, 0).
    ! k [Ks(k)] : ? f [Fv(f)] : S(k, f).
    ! k [Ks(k)] : ! f [Fv(f)] : ! g [Fv(g) & f ~= g] : ~S(k, f) | ~S(k, g).

    // At no time is the ratio of females to males above 7/3.
    ! k [Ks(k)] : ! f [Bad(k, f)] : ~S(k, f).

    // A female entry raises the count by one; a male entry keeps it.
    ! k [Ks(k)] : ! j [Step(k, j)] : ! f [Fv(f)] : ! g [Succ(f, g)] : ~S(k, f) | ~sequence(k, 1) | S(j, g).
    ! k [Ks(k)] : ! j [Step(k, j)] : ! f [Fv(f)] : ~S(k, f) | ~sequence(k, 0) | S(j, f).

    // In the end there are exactly 9 females.
    ! k [Last(k)] : ! f [Fv(f) & ~Target(f)] : ~S(k, f).
}
""" + structure
