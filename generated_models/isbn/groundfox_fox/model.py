# isbn: a FOX model for GroundFOX from DCP Rosetta.
#
# ISBN-13 Validation and Check Digit Calculation.
#
# Problem: An ISBN-13 (International Standard Book Number) is a 13-digit number where the last
# digit is a check digit calculated from the first 12 digits. The check digit is calculated as
# follows:
#
# 1. Multiply the first 12 digits alternately by 1 and 3 (starting with 1). 2. Sum the
# products. 3. The check digit is (10 - (sum % 10)) % 10.
#
# Given a list of 13 integers representing an ISBN-13, where -1 represents an unknown digit,
# find the values of the unknown digits such that the resulting number is a valid ISBN-13. An
# ISBN-13 must start with 978 or 979.
#
# Print the complete valid isbn (isbn) as a list of integers.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/isbn.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py isbn.json --check
# Model: isbn(i, d) says that digit d is at position i of the 13-digit number. st(i, s) is a helper:
# the running weighted sum (mod 10) after position i. Data: the known digits (Fix), the start
# positions (Zero, One, Two), the last position and the step table Step (weight 1 or 3 by parity).
# The theory fills in the unknown digits.

from dcp_fox import structure_block


def fox(instance):
    isbn = instance["isbn_init"]
    n = len(isbn)
    # Known digits of the instance (-1 marks an unknown digit).
    fix = [(i, d) for i, d in enumerate(isbn) if d >= 0]
    # Running check sum mod 10: weight 1 at even positions, 3 at odd positions.
    step = []
    for i in range(n):
        w = 1 if i % 2 == 0 else 3
        for s in range(10):
            for d in range(10):
                step.append((i, s, d, (s + w * d) % 10))
    structure = structure_block({
        # domain: 0..max(n, 10).
        "domain": list(range(max(n, 10) + 1)),
        # Pos: the positions 0..n-1 of the number.
        "Pos": list(range(n)),
        # Dig: the digits 0..9.
        "Dig": list(range(10)),
        # Zero: the first position 0.
        "Zero": [0],
        # One: position 1.
        "One": [1],
        # Two: position 2.
        "Two": [2],
        # Last: the final position n-1.
        "Last": [n - 1],
        # Init: the running sum 0 before any digit.
        "Init": [0],
        # Prev(i-1, i): the position before i.
        "Prev": [(i - 1, i) for i in range(1, n)],
        # Fix(i, d): position i is given the digit d.
        "Fix": fix,
        # Step(i, s, d, t): digit d at position i moves the running sum s to t = (s + weight * d) mod 10.
        "Step": step,
    })
    return """
invocabulary { Pos/1 Dig/1 Zero/1 One/1 Two/1 Last/1 Init/1 Prev/2 Fix/2 Step/4 }
outvocabulary { isbn/2 st/2 }
theory {
    // Each position holds exactly one digit, and the known digits stay as given.
    ! i [Pos(i)] : ? d [Dig(d)] : isbn(i, d).
    ! i [Pos(i)] : ! d [Dig(d)] : ! e [Dig(e) & d ~= e] : ~isbn(i, d) | ~isbn(i, e).
    ! i [Pos(i)] : ! d [Fix(i, d)] : isbn(i, d).

    // The number starts with 978 or 979: digits 9, 7, then 8 or 9.
    ! i [Zero(i)] : isbn(i, 9).
    ! i [One(i)] : isbn(i, 7).
    ! i [Two(i)] : isbn(i, 8) | isbn(i, 9).

    // Check sum: the running weighted sum (helper st) starts at 0 and is updated by each digit.
    ! i [Pos(i)] : ? s [Dig(s)] : st(i, s).
    ! i [Pos(i)] : ! s [Dig(s)] : ! t [Dig(t) & s ~= t] : ~st(i, s) | ~st(i, t).
    ! i [Zero(i)] : ! s [Init(s)] : ! d [Dig(d)] : ! t [Step(i, s, d, t)] : ~isbn(i, d) | st(i, t).
    ! p [Pos(p)] : ! i [Prev(p, i)] : ! s [Dig(s)] : ! d [Dig(d)] : ! t [Step(i, s, d, t)] : ~st(p, s) | ~isbn(i, d) | st(i, t).
    // The check sum over all 13 digits is 0 mod 10, which makes the number valid.
    ! i [Last(i)] : ! s [Init(s)] : st(i, s).
}
""" + structure
