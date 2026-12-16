# building_blocks: a FOX model for GroundFOX from DCP Rosetta.
#
# Each of a number of alphabet blocks has a single letter of the alphabet on each of its
# sides. In all, the blocks contain every letter but Q and Z. By arranging the blocks in
# various ways, you can spell all of the words in a given list, using each block for at most
# one letter of a word, so the letters of a word are all on different blocks. Each letter is
# on exactly one block, and each block has the same given number of sides. Can you figure out
# how the letters are arranged on the blocks?
#
# Print the solution as a list of num_letters numbers representing at which block each letter
# of the given alphabet is placed (dice), between 0 and num_blocks-1.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/building_blocks.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py building_blocks.json --check
# Model: dice(l, b) says that letter l is on block b. S(c, i, j) is a helper running count: among
# the letters up to i (in alphabet order), j are on block c. Data: the letters, blocks, levels,
# the cap K (sides per block), the alphabet-order steps and the pairs of letters that share a word.
# The theory chooses the placement.

from dcp_fox import structure_block


def fox(instance):
    alphabet = instance["alphabet"]
    L = instance["num_letters"]
    B = instance["num_blocks"]
    K = instance["num_sides"]
    index = {ch: i for i, ch in enumerate(alphabet)}
    # Letters that share a word must lie on different blocks.
    conf = set()
    for word in instance["words_str"]:
        letters = sorted({index[ch] for ch in word if ch in index})
        for a in letters:
            for b in letters:
                if a != b:
                    conf.add((a, b))
    # Each block carries at most num_sides letters: sequential-counter relations.
    # Hand-chosen bound: large enough for the letter, block and side counts (and at least 2).
    N = max(L, B, K, 2)
    structure = structure_block({
        # domain: the numbers used by the counter, 0..N.
        "domain": list(range(N + 1)),
        # Let: the letter indexes 0..L-1, in alphabet order.
        "Let": list(range(L)),
        # Blk: the block indexes 0..B-1.
        "Blk": list(range(B)),
        # Lev: the counter levels 1..K.
        "Lev": list(range(1, K + 1)),
        # Cap: the level K, the most letters a block can hold.
        "Cap": [K],
        # Nxt(i, i+1): the next letter in alphabet order.
        "Nxt": [(i, i + 1) for i in range(L - 1)],
        # Succ(q, q+1): the counter level after q.
        "Succ": [(q, q + 1) for q in range(1, K)],
        # Conf(a, b): letters a and b appear in a common word (so they need different blocks).
        "Conf": sorted(conf),
    })
    return """
invocabulary { Let/1 Blk/1 Lev/1 Cap/1 Nxt/2 Succ/2 Conf/2 }
outvocabulary { dice/2 S/3 }
theory {
    // Each letter is on exactly one block.
    ! l [Let(l)] : ? b [Blk(b)] : dice(l, b).
    ! l [Let(l)] : ! b [Blk(b)] : ! c [Blk(c) & b ~= c] : ~dice(l, b) | ~dice(l, c).

    // Letters that are in the same word are on different blocks.
    ! a [Let(a)] : ! b [Conf(a, b)] : ! c [Blk(c)] : ~dice(a, c) | ~dice(b, c).

    // Each block has at most num_sides letters: a running count of its letters, in alphabet order.
    ! c [Blk(c)] : ! i [Let(i)] : ~dice(i, c) | S(c, i, 1).
    ! c [Blk(c)] : ! p [Let(p)] : ! i [Nxt(p, i)] : ! j [Lev(j)] : ~S(c, p, j) | S(c, i, j).
    ! c [Blk(c)] : ! p [Let(p)] : ! i [Nxt(p, i)] : ! q [Lev(q)] : ! j [Succ(q, j)] : ~dice(i, c) | ~S(c, p, q) | S(c, i, j).
    ! c [Blk(c)] : ! p [Let(p)] : ! i [Nxt(p, i)] : ! k [Cap(k)] : ~dice(i, c) | ~S(c, p, k).
}
""" + structure
