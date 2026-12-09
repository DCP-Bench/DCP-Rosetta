# Efficient modelling evidence: pycsp3_ace

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Source for all effect claims: runs in localhost/dcp-eval/pycsp3_ace:v1, inspecting the generated XCSP3 XML (scratch_pycsp3_ace/m.py -> m.xml, m4.py -> m4.xml; run via podman --entrypoint python3).
- Native globals: m4.xml shows <allDifferent>, <cardinality>, <maximum>, <count>; m.xml shows <circuit>, <noOverlap>, <cumulative>; pairwise `b[i]!=b[j]` appears as a <group> of intension ne(%0,%1) (6 args for n=4). Output SAT / OPTIMUM 19.
- Sums: <sum> with <coeffs>; `x[0]*x[1]<=6` -> intension le(mul(..)).
- Lookups: m.xml <element> with constant <list>, <index> succ[i], <value> aux_gb[i] (auxiliary variable in objective sum). Domains of aux_gb are derived by PyCSP3.
- Tables: <extension> with <supports>.
- Symmetry: <ordered> le, <lex> le in m.xml.
- Tight domains / implied: generic, no effect claim made beyond construct (carried from verified old section).
- Finding (not in card): `cp_array(const)[succ[0]] <= 7` (element with condition) made ACE fail parsing the XML (UNKNOWN); avoided. The same without it gave OPTIMUM 19.

## Claims check
Run: claims_pycsp3_ace/m.py in localhost/dcp-eval/pycsp3_ace:v1 -> SAT, XML inspected. All claims describe the PyCSP3->XCSP3 emission (no ACE-internal claims remain).
- Globals each one XCSP3 constraint: confirmed (m4.xml/m.xml; allDifferent in claims m.xml).
- Pairwise != -> binary ne: confirmed (group of intension ne).
- Sum with coefficients -> one <sum>/<coeffs>: confirmed (claims m.xml).
- x*y, //, % -> intension trees: confirmed (le(mul), eq(div), eq(mod)). abs: dropped (abs(x0-x1)>=1 was simplified to ne, not verified as tree).
- element on constant list + aux var in sum: confirmed (m.xml, earlier run).
- Table -> extension: confirmed (earlier run).
- Increasing/LexIncreasing -> ordered/lex: confirmed (claims m.xml).
- Tight domains, implied: no internals claim.
Counts: 7 confirmed, 1 rewritten (abs dropped), 0 dropped otherwise.

## Earlier evidence (r20 Modelling section, replaced)

# pycsp3_ace modelling section: sources
- Domains: old section; accepted models use VarArray with range/set doms. Verified: `dom={0,1}`, `dom=lambda i: set(dist[i])` run (t1.py, SAT/OPTIMUM).
- Structure: r19 w0 lead: tsp failed (objective 16 vs optimum 215) with Circuit(succ) and no self-loop ban. Reproduced: 6-point instance, Circuit only gave succ [0,1,2,3,5,4], bound 8 (self-loops skip nodes); adding `succ[i] != i` gave OPTIMUM 45, succ [1,5,3,0,2,4] (t1.py); 4-node check OPTIMUM 18 [1,2,3,0] (t4.py). Cardinality/Increasing/LexIncreasing/Cumulative/NoOverlap/Maximum ran together: SAT (t2.py); Regular ran SAT (t3.py); AllDifferent+Increasing strict SAT (t5.py). Accepted-model counts: AllDifferent 57, Table 22, Cardinality 8, Circuit 2.
- Lookups: old section; cp_array per row verified in t1/t4. Table with [cnt, state] supports: t3.py SAT, `[0,0,0,1,1] 2 1`. Hypothesis from r19 lead A2 (csplib_032 failure with `s != 3 + 9*g`): Table form is unconfirmed as a fix; kept as encoding choice.
- Symmetry: old section; Increasing strict and LexIncreasing run in t2/t5.
- Implied: old section; generic.

## Fix pass
Verified all idioms combined in one model (fix_pycsp3_ace/m.py: Circuit+succ!=i, cp_array lookup, Increasing, Cardinality with range occurrences, Table, LexIncreasing with equal rows allowed, Regular(scope=,automaton=Automaton(..)), NoOverlap+Cumulative, Sum implied) via `podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z -w /w localhost/dcp-eval/pycsp3_ace:v1 m.py` -> `OPTIMUM 19`, succ [2,4,1,0,3] (tour cost checked by hand = 19).
Changes: Symmetry `Increasing(xs, strict=True)` -> non-strict `Increasing(xs)` (ties are allowed for interchangeable items; strict only if distinct); added complete forms for Regular (Automaton) and Cardinality (occurrences ranges), both run; lookup index domain note; Table supports as list of tuples; implied "for each row of a partition". No performance claims present.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
