# csplib_001_car_sequencing: a FOX model for GroundFOX from DCP Rosetta.
#
# A number of cars are to be produced; they are not identical, because different options are
# available as variants on the basic model. The assembly line has different stations which
# install the various options (air-conditioning, sunroof, etc.). These stations have been
# designed to handle at most a certain percentage of the cars passing along the assembly line.
# Furthermore, the cars requiring a certain option must not be bunched together, otherwise the
# station will not be able to cope. Consequently, the cars must be arranged in a sequence so
# that the capacity of each station is never exceeded. For instance, if a particular station
# can only cope with at most half of the cars passing along the line, the sequence must be
# built so that at most 1 car in any 2 requires that option.
#
# Print the sequence of car types in the assembly line (sequence); each car type is
# represented by a number starting from 0.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/csplib_001_car_sequencing.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py csplib_001_car_sequencing.json --check
# Model: sequence(p, c) puts car type c in slot p, and hasopt(p, k) says slot p needs option k.
# tal(c, l, t) and wc(k, s, p, t) are helper counters (how many cars of type c, and how many cars
# needing option k, are in the slots so far). Data: the demands, the options each type needs,
# and the window limits. The theory chooses the sequence.

# csplib_001_car_sequencing: a FOX model for GroundFOX from DCP Rosetta.

from dcp_fox import structure_block


def fox(instance):
    demand = instance["demand"]
    at_most = instance["at_most"]
    per = instance["per_slots"]
    req = instance["requires"]
    C, K = len(demand), len(at_most)
    L = sum(demand)
    Q = max(per)
    structure = structure_block({
        # Pos: the slots 0..L-1 (L = total number of cars).
        "Pos": range(L),
        # Slot: the prefix lengths 0..L (a tally is kept after each prefix).
        "Slot": range(L + 1),
        # Last: the final prefix length L.
        "Last": [L],
        # Nxt(p, p+1): the next slot.
        "Nxt": [(p, p + 1) for p in range(L)],
        # Typ: the car types 0..C-1.
        "Typ": range(C),
        # Option: the options 0..K-1.
        "Option": range(K),
        # Req(c, k): car type c needs option k.
        "Req": [(c, k) for c in range(C) for k in range(K) if req[c][k]],
        # NReq(c, k): car type c does not need option k.
        "NReq": [(c, k) for c in range(C) for k in range(K) if not req[c][k]],
        # Dem(c, d): car type c must be built d times in total.
        "Dem": [(c, demand[c]) for c in range(C)],
        # TCnt(c, t): a tally value t of type c, from 0 up to its demand.
        # Counts of one type over the sequence, bounded by its demand.
        "TCnt": [(c, t) for c in range(C) for t in range(demand[c] + 1)],
        # TSucc(c, t, t+1): the tally of type c goes from t to t+1.
        "TSucc": [(c, t, t + 1) for c in range(C) for t in range(demand[c])],
        # Wcnt: window counter values 0..Q (Q = the largest window size).
        # Counts of an option inside one window: never exceed the largest window.
        "Wcnt": range(Q + 1),
        # Wsucc(t, t+1): the window counter goes from t to t+1.
        "Wsucc": [(t, t + 1) for t in range(Q)],
        # WStart(k, s): a window for option k starts at slot s (it has per[k] slots).
        "WStart": [(k, s) for k in range(K) for s in range(L - per[k] + 1)],
        # InW(k, s, p): slot p lies inside the window for option k that starts at slot s.
        "InW": [(k, s, p) for k in range(K) for s in range(L - per[k] + 1)
                for p in range(s, s + per[k])],
        # WEnd(k, s, e): the window for option k starting at s ends just before slot e = s + per[k].
        "WEnd": [(k, s, s + per[k]) for k in range(K) for s in range(L - per[k] + 1)],
        # Over(k, t): a window count t of option k is above its limit at_most[k].
        "Over": [(k, t) for k in range(K) for t in range(Q + 1) if t > at_most[k]],
    })
    return """
invocabulary { Pos/1 Slot/1 Last/1 Nxt/2 Typ/1 Option/1 Req/2 NReq/2 Dem/2 TCnt/2 TSucc/3 Wcnt/1 Wsucc/2 WStart/2 InW/3 WEnd/3 Over/2 }
outvocabulary { sequence/2 hasopt/2 tal/3 wc/4 }
theory {
    // Each slot holds exactly one car type.
    ! p [Pos(p)] : ? c [Typ(c)] : sequence(p, c).
    ! p [Pos(p)] : ! c [Typ(c)] : ! d [Typ(d) & c ~= d] : ~sequence(p, c) | ~sequence(p, d).

    // A slot has an option exactly when the car in it needs that option.
    ! p [Pos(p)] : ! k [Option(k)] : ! c [Typ(c) & Req(c, k)] : ~sequence(p, c) | hasopt(p, k).
    ! p [Pos(p)] : ! k [Option(k)] : ! c [Typ(c) & NReq(c, k)] : ~sequence(p, c) | ~hasopt(p, k).

    // Tally of each car type: it starts at zero and counts the cars of that type placed so far (tal).
    ! c [Typ(c)] : tal(c, 0, 0).
    ! c [Typ(c)] : ! l [Slot(l)] : ? t [TCnt(c, t)] : tal(c, l, t).
    ! c [Typ(c)] : ! p [Pos(p)] : ! q [Nxt(p, q)] : ! d [Dem(c, d)] : ~tal(c, p, d) | ~sequence(p, c).
    ! c [Typ(c)] : ! p [Pos(p)] : ! q [Nxt(p, q)] : ! t [TCnt(c, t)] : ! u [TSucc(c, t, u)] : ~tal(c, p, t) | ~sequence(p, c) | tal(c, q, u).
    ! c [Typ(c)] : ! p [Pos(p)] : ! q [Nxt(p, q)] : ! t [TCnt(c, t)] : ~tal(c, p, t) | sequence(p, c) | tal(c, q, t).
    ! c [Typ(c)] : ! p [Pos(p)] : ! q [Nxt(p, q)] : ! t [TCnt(c, t)] : ~tal(c, q, t) | sequence(p, c) | tal(c, p, t).
    ! c [Typ(c)] : ! p [Pos(p)] : ! q [Nxt(p, q)] : ! t [TCnt(c, t)] : ! u [TSucc(c, t, u)] : ~tal(c, q, u) | ~sequence(p, c) | tal(c, p, t).
    ! c [Typ(c)] : ! p [Pos(p)] : ! q [Nxt(p, q)] : ~tal(c, q, 0) | ~sequence(p, c).
    // At the end each car type has been placed exactly as many times as its demand.
    ! c [Typ(c)] : ! l [Last(l)] : ! t [TCnt(c, t) & ~Dem(c, t)] : ~tal(c, l, t).
    ! c [Typ(c)] : ! l [Last(l)] : ! d [Dem(c, d)] : tal(c, l, d).

    // Window limit: in every window of per cars, at most at_most cars need an option (wc counts them).
    ! k [Option(k)] : ! s [WStart(k, s)] : wc(k, s, s, 0).
    ! k [Option(k)] : ! s [WStart(k, s)] : ! p [InW(k, s, p)] : ? t [Wcnt(t)] : wc(k, s, p, t).
    ! k [Option(k)] : ! s [WStart(k, s)] : ! e [WEnd(k, s, e)] : ? t [Wcnt(t)] : wc(k, s, e, t).
    ! k [Option(k)] : ! s [WStart(k, s)] : ! p [InW(k, s, p)] : ! q [Nxt(p, q)] : ! t [Wcnt(t)] : ! u [Wsucc(t, u)] : ~wc(k, s, p, t) | ~hasopt(p, k) | wc(k, s, q, u).
    ! k [Option(k)] : ! s [WStart(k, s)] : ! p [InW(k, s, p)] : ! q [Nxt(p, q)] : ! t [Wcnt(t)] : ~wc(k, s, p, t) | hasopt(p, k) | wc(k, s, q, t).
    ! k [Option(k)] : ! s [WStart(k, s)] : ! p [InW(k, s, p)] : ! q [Nxt(p, q)] : ! t [Wcnt(t)] : ~wc(k, s, q, t) | hasopt(p, k) | wc(k, s, p, t).
    ! k [Option(k)] : ! s [WStart(k, s)] : ! p [InW(k, s, p)] : ! q [Nxt(p, q)] : ! t [Wcnt(t)] : ! u [Wsucc(t, u)] : ~wc(k, s, q, u) | ~hasopt(p, k) | wc(k, s, p, t).
    ! k [Option(k)] : ! s [WStart(k, s)] : ! p [InW(k, s, p)] : ! q [Nxt(p, q)] : ~wc(k, s, q, 0) | ~hasopt(p, k).
    ! k [Option(k)] : ! s [WStart(k, s)] : ! p [InW(k, s, p)] : ! t [Over(k, t)] : ~wc(k, s, p, t).
    ! k [Option(k)] : ! s [WStart(k, s)] : ! e [WEnd(k, s, e)] : ! t [Over(k, t)] : ~wc(k, s, e, t).
}
""" + structure
