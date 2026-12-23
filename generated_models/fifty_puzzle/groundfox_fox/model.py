# fifty_puzzle: a FOX model for GroundFOX from DCP Rosetta.
#
# A side show is described as follows: "There were a number of little dummies which you were
# to knock over with baseballs. The man said: 'Take as many throws as you like at a cent
# apiece and stand as close as you please. Add up the numbers on all the men that you knock
# down and when the sum amounts to exactly a given target sum, neither more nor less you get a
# genuine prize.'" The numbers on the dummies are given as a list of integers.
#
# Print the dummies that are knocked over (dummies) as a list of booleans.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/fifty_puzzle.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py fifty_puzzle.json --check
# Model: dummies(i, b) says that dummy i is knocked over (b = 1) or not (b = 0). S(l, s) is a
# helper: the running sum after the first l dummies, shifted by lo (the sum of the negative values)
# so that every shifted sum is at least 0. Data: the dummy numbers, the target, and the shifted
# sum tables (Sm, Start, AddI, SNe). The theory chooses which dummies fall.

"""fifty_puzzle: a FOX model for GroundFOX from DCP Rosetta.

dummies(i, b): dummy i is knocked over (b = 1) or not (b = 0). The chosen values must
sum to target_sum. FOX has no arithmetic, so the running sum is a chain of states
S(level, s) over shifted sums s = partial sum - lo, where lo is the sum of the negative
values (data). The chain is deterministic given dummies, so the final level may only
hold the target sum.
"""

from dcp_fox import structure_block


def fox(instance):
    values = list(instance["values"])
    target = instance["target_sum"]
    n = len(values)
    lo = sum(v for v in values if v < 0)
    hi = sum(v for v in values if v > 0)
    off = -lo
    top = hi - lo
    sums = range(top + 1)
    structure = structure_block({
        # Item: the dummy indexes 0..n-1.
        "Item": range(n),
        # Level: the steps 0..n (after each dummy).
        "Level": range(n + 1),
        # First: the step 0.
        "First": [0],
        # Last: the step n (after all dummies).
        "Last": [n],
        # Next(i, i+1): the next dummy.
        "Next": [(i, i + 1) for i in range(n)],
        # Bool: the values 0 and 1.
        "Bool": [0, 1],
        # Sm: the shifted running sums 0..top (top = hi - lo).
        "Sm": list(sums),
        # Start: the shifted zero, off = -lo.
        "Start": [off],
        # SNe: every shifted sum except the shifted target.
        "SNe": [s for s in sums if s != target + off],
        # AddI(i, s, r): shifted sum s plus dummy i's number gives the shifted sum r (within range).
        "AddI": [(i, s, s + values[i]) for i in range(n) for s in sums if 0 <= s + values[i] <= top],
    })
    return """
invocabulary { Item/1 Level/1 First/1 Last/1 Next/2 Bool/1 Sm/1 Start/1 SNe/1 AddI/3 }
outvocabulary { dummies/2 S/2 }
theory {
    // Each dummy is knocked over (1) or not (0).
    ! i [Item(i)] : ? b [Bool(b)] : dummies(i, b).
    ! i [Item(i)] : ! b [Bool(b)] : ! c [Bool(c) & b ~= c] : ~dummies(i, b) | ~dummies(i, c).

    // The running sum starts at zero (shifted).
    ! l [First(l)] : ! s [Start(s)] : S(l, s).
    // A dummy that is not knocked over keeps the running sum.
    ! i [Item(i)] : ! j [Next(i, j)] : ! s [Sm(s)] : ~S(i, s) | dummies(i, 1) | S(j, s).
    // A dummy that is knocked over adds its number to the running sum.
    ! i [Item(i)] : ! j [Next(i, j)] : ! s [Sm(s)] : ! r [AddI(i, s, r)] : ~S(i, s) | ~dummies(i, 1) | S(j, r).
    // At the end the running sum is exactly the target sum.
    ! l [Last(l)] : ! s [SNe(s)] : ~S(l, s).
}
""" + structure
