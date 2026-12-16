# initials_queue: a FOX model for GroundFOX from DCP Rosetta.
#
# I noticed something weird about names of the first 10 people in the queue for a Maths
# lecture.
#
# Each of them had initials which were an alphabetically ordered pair of distinct letters from
# the first five letters of the alphabet (A,B,C,D,E)! None of the people had the same initials
# as any other and no-one shared a letter with the person in front of them. Mathematician BE
# was at the front of the queue with CD right behind, while BD was right at the end of the
# queue. Can you use this information to work out the initials of the ten people in the queue,
# starting from the front?
#
# Print the queue (queue) of the initials as a list of 10 lists of 2 integers ranging from 0
# to 4, representing A to E.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/initials_queue.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py initials_queue.json --check
# Model: queue(p, k, v) says that person p (0 = front of the queue) has letter v (0 = A .. 4 = E)
# as initial k (k = 0 first initial, 1 second). Data: the people, letters, initial positions, the
# next-person pairs, and NoLt (letter pairs not in alphabetical order). The theory chooses the
# initials, and the clues of the statement are fixed in the theory.

"""initials_queue: a FOX model for GroundFOX from DCP Rosetta.

queue(p, k, v): person p (0-based, front of queue is 0) has letter v (0=A .. 4=E) at
position k (0 = first initial, 1 = second). Initials are ordered pairs a < b.
"""

from dcp_fox import structure_block


def fox(instance):
    n = 10
    structure = structure_block({
        # Person: the ten people 0..9 (0 = front of the queue).
        "Person": range(n),
        # Letter: the letters 0..4 (A to E).
        "Letter": range(5),
        # Pos: the two initial positions 0 (first) and 1 (second).
        "Pos": range(2),
        # Next(p, p+1): the person behind p.
        "Next": [(p, p + 1) for p in range(n - 1)],
        # NoLt(a, b): b is not after a in the alphabet (so (a, b) is not an allowed initial pair).
        "NoLt": [(a, b) for a in range(5) for b in range(5) if not a < b],
    })
    return """
invocabulary { Person/1 Letter/1 Pos/1 Next/2 NoLt/2 }
outvocabulary { queue/3 }
theory {
    // Each person has one letter for each initial.
    ! p [Person(p)] : ! k [Pos(k)] : ? v [Letter(v)] : queue(p, k, v).
    ! p [Person(p)] : ! k [Pos(k)] : ! v [Letter(v)] : ! w [Letter(w) & v ~= w] : ~queue(p, k, v) | ~queue(p, k, w).
    // The two initials are in alphabetical order, with two distinct letters.
    ! p [Person(p)] : ! a [Letter(a)] : ! b [NoLt(a, b)] : ~queue(p, 0, a) | ~queue(p, 1, b).
    // No two people have the same initials.
    ! p [Person(p)] : ! q [Person(q) & p ~= q] : ! a [Letter(a)] : ! b [Letter(b)] : ~queue(p, 0, a) | ~queue(p, 1, b) | ~queue(q, 0, a) | ~queue(q, 1, b).
    // Neighbours in the queue share no letter.
    ! p [Person(p)] : ! q [Next(p, q)] : ! k [Pos(k)] : ! l [Pos(l)] : ! v [Letter(v)] : ~queue(p, k, v) | ~queue(q, l, v).
    // Clues: BE at the front (person 0), CD right behind (person 1), BD at the end (person 9).
    ! u [u = 0] : queue(0, 0, 1).
    ! u [u = 0] : queue(0, 1, 4).
    ! u [u = 1] : queue(1, 0, 2).
    ! u [u = 1] : queue(1, 1, 3).
    ! u [u = 9] : queue(9, 0, 1).
    ! u [u = 9] : queue(9, 1, 3).
}
""" + structure
