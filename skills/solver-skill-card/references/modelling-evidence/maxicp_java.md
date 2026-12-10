# Efficient modelling evidence: maxicp_java

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Verified run: scratch_maxicp_java/E.java (allDifferentDC, elementDC, sum(b,2), mul(bool,5)+sum) compiled and ran in image: prints "0 6" x6, 6 solutions. Other constructs verified in earlier evidence (T/U/W/X.java).
Effect claims: bullets 1,3: constraint-per-propagator is structural (one post = one constraint; reified pairs create CPBoolVar + constraint each; mul(x,y) is nonlinear product). Bullet 2: DC variants exist per javap on CPFactory (allDifferentDC, elementDC); "stronger but costlier" is general DC vs bounds knowledge, name-based, not benchmarked. Bullet 4: element index narrowing verified in W.java; Set overload verified in T.java. Bullets 5,6: old verified section.

## Claims check
Source: javap -c of /opt/java/maxicp.jar (org.maxicp.cp.CPFactory and constraint classes) in image; run claims_maxicp_java/C.java.
- allDifferent/circuit/table/among/noOverlap "one propagator each": REWRITTEN to "post dedicated global constraints". CPFactory builds AllDifferentFWC, Circuit, TableCT, Among, NoOverlap; but Circuit.post also posts AllDifferentDC and NoOverlap.post posts NoOverlapBinary/NoOverlapGlobal, so "one propagator" was wrong.
- isEq/or reified pairs add a variable and constraint per pair: confirmed (CPFactory.isEq creates IsEqual and posts it; or -> Or class).
- allDifferentDC stronger than allDifferent: confirmed by run (FWC x3 min=1, DC x3 min=3; AllDifferentDC extends AtLeastNValueDC, AllDifferent is AllDifferentFWC). Cost claim kept as "costlier per call" (general, unbenchmarked).
- elementDC domain-consistent variant of element: DROPPED. javap shows CPFactory.elementDC and element(int[],idx) both build Element1D (Element1DDC unused); run shows identical domain sizes.
- mul(b,c) keeps linear: REWRITTEN; mul(CPIntVar,int) returns CPIntVarViewMul (view, no constraint).
- sum(xs,k) one linear Sum: confirmed (CPFactory.sum -> Sum).
- mul(x,y) nonlinear: confirmed (MulVar constraint).
- Tight domains / element(row,idx) shrinks domains: element(int[],idx) makes result var in [min,max] of array with Element1D; run C.java ok. Set overload verified earlier.
Counts: confirmed 4, rewritten 2, dropped 1 (plus 2 unchanged non-internals bullets).

## Earlier evidence (r20 Modelling section, replaced)

# maxicp_java sources
- Domains: r19 lead w0 (tsp, csplib_032, multi timeouts on largest instance; A2 advice "tight bounds"); Set overload of makeIntVar listed by javap on CPFactory. Verified: scratch T.java (makeIntVar(cp, Set) for circuit successors) compiled and ran in image, "#sols : 3 completed : true".
- Structure: old section + accepted models (tsp uses circuit+element; csplib_044, big_bang2, flow_free_game failed with pairwise bool/mul decompositions per lead). among(xs, Set, n), table, circuit, noOverlap, le(sum(pulse..),cap) all run in T.java.
- Lookups: element(int[][], CPIntVar, CPIntVar) from javap and run in T.java (eq(e2,7)); implies/isEq/mul split run in U.java: output "c=21" (l=3,p=7).
- Symmetry: old section; le(x,y) verified via javap/compile (le(CPIntVar, CPIntVar)); lt used in old card.
- Implied: sum(CPIntVar[], int) constraint form run in T.java (cp.post(sum(bs, 2))); allDifferent present in accepted models (85 uses).
- Search bullet omitted: runner does search (lead note).
Commands: podman run --rm --network=none --entrypoint sh -v scratch:/w:Z localhost/dcp-eval/maxicp_java:v1 -c 'javac -cp /opt/java/maxicp.jar T.java && java -cp /opt/java/maxicp.jar:. T'

## Fix pass
Verified in image with fix_maxicp_java/W.java (element(int[],idx 0..9) -> idx narrowed 0..2; element(int[][],r 0..5,c 0..5) -> r<=1,c<=2; among(xs,Set.of(2),n) with n=makeIntVar(cp,0,xs.length) + eq(n,2); le chain + eq(x0,0); table(ys,int[][]); noOverlap(i1,i2); le(sum(pulse..),3); circuit/mul-split from T/U earlier). Output: "xs 0022 ys 01 idx 0 e 5 e2 1 ..." and "sols 108" completed. X.java: noOverlap and cumulative with two length-2 tasks: end<=3 infeasible, end<=4 ok.
Changes: among's count arg is a CPIntVar (javap), so the bare `n` was incomplete -> gave its declaration; table rows typed int[][]; noOverlap given concrete args; element index range effect stated (verified); "for each k in l's domain" bound; symmetry: "(ties allowed)" and the value-fixing is conditional on interchangeable values (eq(x[0],0) run); removed the unevidenced "a redundant allDifferent helps" claim.
Command: podman run --rm --network=none --entrypoint sh -v fix_maxicp_java:/w:Z localhost/dcp-eval/maxicp_java:v1 -c 'cd /w && javac -cp /opt/java/maxicp.jar W.java && java -cp /opt/java/maxicp.jar:. W'

2026-12-09: the example now builds the model in a function (C++: constructor) from its data, then solves and prints. Run in its dcp-eval image: `12 [false, false, true]` then `22 [false, true, true]` (javac/java -cp /opt/java/maxicp.jar).
