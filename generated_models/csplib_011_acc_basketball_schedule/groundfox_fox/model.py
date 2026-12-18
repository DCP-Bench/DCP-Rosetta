# csplib_011_acc_basketball_schedule: a FOX model for GroundFOX from DCP Rosetta.
#
# The problem is finding a timetable for the 1997/98 Atlantic Coast Conference (ACC) in
# basketball.
#
# The 9 basketball teams in the tournament are Clemson (Clem), Duke (Duke), Florida State
# (FSU), Georgia Tech (GT), Maryland (UMD), North Carolina (UNC), North Carolina State (NCSt),
# Virginia (UVA), and Wake Forest (Wake). The problem is to determine a double round-robin
# schedule for these 9 teams subject to some additional constraints. In a double round-robin,
# each team plays each other, once at home, once away. The schedule is to be played over 18
# dates. The first and all subsequent odd dates are weekday fixtures. The second and all
# subsequent even dates are weekend fixtures. There are nine other sets of constraints.
#
# 1. Mirroring. The dates are grouped into pairs (r1, r2), such that each team will get to
# play against the same team in dates r1 and r2. Such a grouping is called a mirroring scheme.
# Nemhauser and Trick use the mirroring scheme {(1, 8), (2, 9), (3, 12), (4, 13), (5, 14), (6,
# 15), (7, 16), (10, 17), (11, 18)}. A team playing at home on one date of a pair plays away
# on the other.
#
# 2. No Two Final Aways. No team can play away on both last dates.
#
# 3. Home/Away/Bye Pattern Constraints. No team may have more than two away matches in a row.
# No team may have more than two home matches in a row. No team may have more than three away
# matches or byes in a row. No team may have more than four home matches or byes in a row.
#
# 4. Weekend Pattern. Of the weekends, each team plays four at home, four away, and one bye.
#
# 5. First Weekends. Each team must have home matches or byes at least on two of the first
# five weekends.
#
# 6. Rival Matches. Every team except FSU has a traditional rival. The rival pairs are Duke-
# UNC, Clem-GT, NCSt-Wake, and UMD-UVA. In the last date, every team except FSU plays against
# its rival, unless it plays against FSU or has a bye.
#
# 7. Constrained Matches. The following pairings must occur at least once in dates 11 to 18:
# Wake-UNC, Wake-Duke, GT-UNC, and GT-Duke.
#
# 8. Opponent Sequence Constraints. No team plays in two consecutive dates away against UNC
# and Duke. No team plays in three consecutive dates against UNC, Duke and Wake (independent
# of home/away).
#
# 9. Other Constraints. UNC plays its rival Duke in the last date, and in date 11. UNC plays
# Clem in the second date. Duke has a bye in date 16. Wake does not play home in date 17. Wake
# has a bye in the first date. Clem, Duke, UMD and Wake do not play away in the last date.
# Clem, FSU, GT and Wake do not play away in the first date. Neither FSU nor NCSt have a bye
# in the last date. UNC does not have a bye in the first date.
#
# Print the match configuration (config) as a list of lists, where each inner list represents
# a day and contains the teams playing on that day; config[d,i] == j means that team i plays
# against team j on day d, and config[d,i] == i means that team i has a bye. Teams are
# numbered from 0 in the order listed above. Also print whether each team is playing home -0-,
# away -2-, or has a bye -1- (where); e.g. where[d,i] == 0 means that team i plays at home on
# day d.
#
# The theory is grounded by GroundFOX into CNF with a CertiFOX proof (checked by checkfox) and
# solved by a SAT solver; fox(instance) returns the FOX text for an instance.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/csplib_011_acc_basketball_schedule.html
# Run (groundfox from https://gitlab.kuleuven.be/krr/software/groundfox-checkfox, pip install python-sat):
#   python dcp_fox.py model.py csplib_011_acc_basketball_schedule.json --check
# Model: config(d, i, v) says team i plays team v on date d (v = i means a bye); where(d, i, w)
# says home (0), bye (1) or away (2); HM(d, i, j) says team i hosts team j. CH and CA are helper
# counters of home and away weekend games. Data: teams, dates, windows, counters, mirror pairs,
# rivals and the rule-9 pins (MUST, AVOID). The theory chooses the schedule.

"""csplib_011_acc_basketball_schedule: a FOX model for GroundFOX from DCP Rosetta.

Teams 0..8 (Clem, Duke, FSU, GT, UMD, UNC, NCSt, UVA, Wake), dates 0..17 (0-based).
config(d, i, v): team i on date d plays team v (v = i is a bye).
where(d, i, w): w = 0 home, 1 bye, 2 away.
HM(d, i, j): team i hosts team j on date d (defines the double round robin).
CH / CA: deterministic counters of home / away weekend games per team.
Odd 0-based dates are weekends. Data relations (windows, mirror pairs, rivals, counts,
the fixed pins of rule 9 as allowed tuples) come from the structure; the constraints are
quantified sentences over them.
"""
from itertools import combinations
from dcp_fox import structure_block


MIRROR_PAIRS = [(0, 7), (1, 8), (2, 11), (3, 12), (4, 13), (5, 14), (6, 15), (9, 16), (10, 17)]

# Rule 9 pins as allowed tuples (0-based): config(d, i, v) must hold; where(d, i, w) must not.
MUST = [(17, 5, 1), (10, 5, 1), (1, 5, 0), (15, 1, 1), (0, 8, 8)]
AVOID = [(16, 8, 0), (17, 0, 2), (17, 1, 2), (17, 4, 2), (17, 8, 2), (0, 0, 2), (0, 2, 2),
         (0, 3, 2), (0, 8, 2), (17, 2, 1), (17, 6, 1), (0, 5, 1)]


def fox(instance):
    n_days = instance["n_days"]
    n_teams = instance["n_teams"]
    days = list(range(n_days))
    weekend = [d for d in days if d % 2 == 1]
    weekday = [d for d in days if d % 2 == 0]
    fw = weekend[:5]
    structure = structure_block({
        # Team: the nine teams 0..8.
        "Team": range(n_teams),
        # Date: the dates 0..17.
        "Date": days,
        # Next(d, d+1): the following date.
        "Next": [(d, d + 1) for d in range(n_days - 1)],
        # Tri(d, d+1, d+2): three consecutive dates.
        "Tri": [(d, d + 1, d + 2) for d in range(n_days - 2)],
        # W4: four consecutive dates.
        "W4": [(d, d + 1, d + 2, d + 3) for d in range(n_days - 3)],
        # W5: five consecutive dates.
        "W5": [(d, d + 1, d + 2, d + 3, d + 4) for d in range(n_days - 4)],
        # Wkend: the weekend dates (odd 0-based dates).
        "Wkend": weekend,
        # Wkday: the weekday dates (even 0-based dates).
        "Wkday": weekday,
        # Count: the counter values 0..9.
        "Count": range(10),
        # Succ(c, c+1): the counter value after c.
        "Succ": [(c, c + 1) for c in range(9)],
        # Zero: the counter value 0 (start).
        "Zero": [0],
        # NotFour: every counter value except 4 (the required final value).
        "NotFour": [c for c in range(10) if c != 4],
        # First: the first date 0.
        "First": [0],
        # Last: the last date 17.
        "Last": [n_days - 1],
        # Fw: the first five weekend dates.
        "Fw": fw,
        # Fw4: every set of four of those five-weekend dates (combinations of four).
        "Fw4": list(combinations(fw, 4)),
        # Rival(i, r): teams i and r are rivals (both directions): Duke-UNC, Clem-GT, NCSt-Wake, UMD-UVA.
        "Rival": [(1, 5), (5, 1), (0, 3), (3, 0), (6, 8), (8, 6), (4, 7), (7, 4)],
        # FSU: the team Florida State (2).
        "FSU": [2],
        # CPair(a, b): the constrained pairings of rule 7 (Wake-UNC, Wake-Duke, GT-UNC, GT-Duke).
        "CPair": [(8, 5), (8, 1), (3, 5), (3, 1)],
        # Late: the dates 10..17 (dates 11 to 18, 1-based).
        "Late": [d for d in days if d >= 10],
        # Mir: the mirror pairs of rule 1, in both orders.
        "Mir": MIRROR_PAIRS + [(b, a) for a, b in MIRROR_PAIRS],
        # Wv: the where values 0 (home), 1 (bye), 2 (away).
        "Wv": [0, 1, 2],
        # Trio: the teams Duke (1), UNC (5) and Wake (8) of rule 8.
        "Trio": [1, 5, 8],
        # Must(d, i, v): config(d, i, v) is pinned (rule 9).
        "Must": MUST,
        # Avoid(d, i, w): where(d, i, w) is forbidden (rule 9).
        "Avoid": AVOID,
    })
    return """
invocabulary { Team/1 Date/1 Next/2 Tri/3 W4/4 W5/5 Wkend/1 Wkday/1 Count/1 Succ/2 Zero/1 NotFour/1 First/1 Last/1 Fw/1 Fw4/4 Rival/2 FSU/1 CPair/2 Late/1 Mir/2 Wv/1 Trio/1 Must/3 Avoid/3 }
outvocabulary { config/3 where/3 HM/3 CH/3 CA/3 }
theory {
    // Each team, on each date, plays exactly one opponent (itself means a bye).
    ! d [Date(d)] : ! i [Team(i)] : ? v [Team(v)] : config(d, i, v).
    ! d [Date(d)] : ! i [Team(i)] : ! v [Team(v)] : ! w [Team(w) & v ~= w] : ~config(d, i, v) | ~config(d, i, w).
    // Each team on each date is at home, away or on a bye.
    ! d [Date(d)] : ! i [Team(i)] : ? w [Wv(w)] : where(d, i, w).
    ! d [Date(d)] : ! i [Team(i)] : ! v [Wv(v)] : ! w [Wv(w) & v ~= w] : ~where(d, i, v) | ~where(d, i, w).

    // A match is hosted by one team: the home team hosts the away team, and a bye is not a match.
    ! d [Date(d)] : ! i [Team(i)] : ! j [Team(j)] : ~HM(d, i, j) | config(d, i, j).
    ! d [Date(d)] : ! i [Team(i)] : ! j [Team(j)] : ~HM(d, i, j) | where(d, i, 0).
    ! d [Date(d)] : ! i [Team(i)] : ! j [Team(j)] : ~HM(d, i, j) | where(d, j, 2).
    ! d [Date(d)] : ! i [Team(i)] : ! j [Team(j) & i ~= j] : ~config(d, i, j) | HM(d, i, j) | HM(d, j, i).
    ! d [Date(d)] : ! i [Team(i)] : ? j [Team(j)] : HM(d, i, j) | ~where(d, i, 0).
    ! d [Date(d)] : ! i [Team(i)] : ? j [Team(j)] : HM(d, j, i) | ~where(d, i, 2).
    ! d [Date(d)] : ! i [Team(i)] : ~where(d, i, 1) | config(d, i, i).
    ! d [Date(d)] : ! i [Team(i)] : ~config(d, i, i) | where(d, i, 1).
    ! d [Date(d)] : ! i [Team(i)] : ! j [Team(j)] : ~HM(d, i, j) | ~HM(d, j, i).
    // Every team hosts every other team exactly once in the double round robin.
    ! i [Team(i)] : ! j [Team(j) & i ~= j] : ? d [Date(d)] : HM(d, i, j).
    ! i [Team(i)] : ! j [Team(j) & i ~= j] : ! d [Date(d)] : ! e [Date(e) & d ~= e] : ~HM(d, i, j) | ~HM(e, i, j).

    // Mirroring (rule 1): paired dates have the same opponents, with home and away swapped.
    ! d [Date(d)] : ! s [Mir(d, s)] : ! i [Team(i)] : ! v [Team(v)] : ~config(d, i, v) | config(s, i, v).
    ! d [Date(d)] : ! s [Mir(d, s)] : ! i [Team(i)] : ~where(d, i, 0) | where(s, i, 2).
    ! d [Date(d)] : ! s [Mir(d, s)] : ! i [Team(i)] : ~where(d, i, 2) | where(s, i, 0).

    // Away and home runs (rule 3): no three away or three home dates in a row.
    ! i [Team(i)] : ! d [Date(d)] : ! e [Date(e)] : ! f [Tri(d, e, f)] : ~where(d, i, 2) | ~where(e, i, 2) | ~where(f, i, 2).
    ! i [Team(i)] : ! d [Date(d)] : ! e [Date(e)] : ! f [Tri(d, e, f)] : ~where(d, i, 0) | ~where(e, i, 0) | ~where(f, i, 0).
    // No more than three away matches or byes in a row (rule 3).
    ! i [Team(i)] : ! d [Date(d)] : ! e [Date(e)] : ! f [Date(f)] : ! g [W4(d, e, f, g)] : where(d, i, 0) | where(e, i, 0) | where(f, i, 0) | where(g, i, 0).
    // No more than four home matches or byes in a row (rule 3).
    ! i [Team(i)] : ! d [Date(d)] : ! e [Date(e)] : ! f [Date(f)] : ! g [Date(g)] : ! h [W5(d, e, f, g, h)] : where(d, i, 2) | where(e, i, 2) | where(f, i, 2) | where(g, i, 2) | where(h, i, 2).

    // Among the first five weekends, no team plays away on four of them (rule 4).
    ! i [Team(i)] : ! a [Fw(a)] : ! b [Fw(b)] : ! c [Fw(c)] : ! d [Fw4(a, b, c, d)] : ~where(a, i, 2) | ~where(b, i, 2) | ~where(c, i, 2) | ~where(d, i, 2).

    // Weekend counters (rule 4): home and away weekend games are counted from zero, and only weekends move them.
    ! i [Team(i)] : ! d [First(d)] : ! c [Zero(c)] : CH(i, d, c).
    ! i [Team(i)] : ! d [First(d)] : ! c [Zero(c)] : CA(i, d, c).
    ! i [Team(i)] : ! d [Date(d)] : ! e [Next(d, e) & Wkday(e)] : ! c [Count(c)] : ~CH(i, d, c) | CH(i, e, c).
    ! i [Team(i)] : ! d [Date(d)] : ! e [Next(d, e) & Wkday(e)] : ! c [Count(c)] : ~CA(i, d, c) | CA(i, e, c).
    // A home weekend game raises the home count by one; otherwise it stays.
    ! i [Team(i)] : ! d [Date(d)] : ! e [Next(d, e) & Wkend(e)] : ! c [Count(c)] : ! k [Succ(c, k)] : ~CH(i, d, c) | ~where(e, i, 0) | CH(i, e, k).
    ! i [Team(i)] : ! d [Date(d)] : ! e [Next(d, e) & Wkend(e)] : ! c [Count(c)] : ~CH(i, d, c) | where(e, i, 0) | CH(i, e, c).
    // An away weekend game raises the away count by one; otherwise it stays.
    ! i [Team(i)] : ! d [Date(d)] : ! e [Next(d, e) & Wkend(e)] : ! c [Count(c)] : ! k [Succ(c, k)] : ~CA(i, d, c) | ~where(e, i, 2) | CA(i, e, k).
    ! i [Team(i)] : ! d [Date(d)] : ! e [Next(d, e) & Wkend(e)] : ! c [Count(c)] : ~CA(i, d, c) | where(e, i, 2) | CA(i, e, c).
    // At the last date each team has four home and four away weekend games (count 4).
    ! i [Team(i)] : ! l [Last(l)] : ! c [NotFour(c)] : ~CH(i, l, c).
    ! i [Team(i)] : ! l [Last(l)] : ! c [NotFour(c)] : ~CA(i, l, c).

    // No team is away on both of the last two dates (rule 2).
    ! i [Team(i)] : ~where(16, i, 2) | ~where(17, i, 2).
    // In the last date, each team plays its rival unless it plays FSU or has a bye (rule 6).
    ! d [Last(d)] : ! i [Team(i)] : ! r [Rival(i, r)] : ! f [FSU(f)] : config(d, i, r) | config(d, i, f) | config(d, i, i).
    // The constrained matches (rule 7) occur at least once in dates 11 to 18.
    ! a [Team(a)] : ! b [CPair(a, b)] : ? d [Late(d)] : config(d, a, b).

    // Opponent sequences (rule 8): no team plays UNC and Duke away on two consecutive dates.
    ! i [Team(i)] : ! d [Date(d)] : ! e [Next(d, e)] : ~config(d, i, 5) | ~where(d, i, 2) | ~config(e, i, 1) | ~where(e, i, 2).
    ! i [Team(i)] : ! d [Date(d)] : ! e [Next(d, e)] : ~config(d, i, 1) | ~where(d, i, 2) | ~config(e, i, 5) | ~where(e, i, 2).

    // No team plays UNC, Duke and Wake on three consecutive dates, in any order (rule 8).
    ! i [Team(i)] : ! d [Date(d)] : ! e [Date(e)] : ! f [Tri(d, e, f)] : ! a [Trio(a)] : ! b [Trio(b) & a ~= b] : ! c [Trio(c) & a ~= c & b ~= c] : ~config(d, i, a) | ~config(e, i, b) | ~config(f, i, c).

    // Fixed pins (rule 9): these matches must hold (MUST) and these home/away/bye values are forbidden (AVOID).
    ! d [Date(d)] : ! i [Team(i)] : ! v [Must(d, i, v)] : config(d, i, v).
    ! d [Date(d)] : ! i [Team(i)] : ! w [Avoid(d, i, w)] : ~where(d, i, w).
}
""" + structure
