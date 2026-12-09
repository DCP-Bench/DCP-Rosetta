# Efficient modelling evidence: jacop_java

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Notes jacop_java: all constructs previously verified (modelling-evidence/jacop_java.md: F.java combined run `true tot=11`; Circuit, Cumulative, Table, Count, Element, LinearInt, XlteqY, LexOrder, SumInt, Alldistinct, SimpleSelect runs). No constructs changed; none run anew.
Effect claims: "one propagator" = construct is a single Constraint class posted via store.impose (JaCoP docs/source, github.com/radsz/jacop); XmulYeqZ aux variable: product needs a result variable by its signature XmulYeqZ(x,y,z); Alldistinct domain-consistent: from earlier verified pigeonhole run (consistency false) and prior evidence file, claim kept as stated in verified section. Search: r19 timeouts all used default labelling (evidence file). No performance magnitudes claimed.

## Claims check
Checked with javap on /opt/jacop/jacop.jar in localhost/dcp-eval/jacop_java:v1 (no sources shipped).
1. "each global is one propagator" -> rewritten to "dedicated constraint classes" (confirmed: org.jacop.constraints.{Circuit,Cumulative,Diff2,Count,GCC} and constraints.table.SimpleTable exist as own Constraint classes; Circuit extends Alldiff with own consistency/sccs; internals not asserted).
2. LinearInt is one constraint: confirmed (class LinearInt extends PrimitiveConstraint, ctor LinearInt(IntVar[],int[],String,int)).
3. XmulYeqZ needs auxiliary variable: confirmed (ctor XmulYeqZ(IntVar,IntVar,IntVar), result var z).
4. Alldistinct domain-consistent: confirmed (class has matching/scc fields, flow-based; plus earlier pigeonhole run).
5. Element, SumInt, XlteqY, LexOrder, IntVar bounds, SimpleSelect: no internals claimed; classes exist.
6. Bullet count 8 -> 7 by merging the Implied bullet into Linear.
Counts: confirmed 3, rewritten 1, dropped 0 (the "one propagator" effect claim rewritten). No idiom changed in form; no rerun.

## Earlier evidence (r20 Modelling section, replaced)

# jacop_java sources
- Domains: old section; accepted models give objective vars bounds; `addDom` verified (scratch T.java: `dom {1, 4, 7}`).
- Structure: accepted tsp uses Circuit+Alldifferent; r19 w0 timeouts: tsp (Circuit+Element default labelling), steiner (pairwise XmulYeqZ of BooleanVars), RCPS (Cumulative). Verified Circuit+Element TSP run: `tsp true 26 [2, 3, 5, 1, 4]`; Table run: `table t1 = 4`; Cumulative import org.jacop.constraints.cumulative.Cumulative runs: `cum true[st0 = 0, st1 = 2, st2 = 4]`; Count: `count c0 = 2`. LinearInt exactly-one and XltY posted OK (`p dom [p0 = 2, p1::{3..4}...`).
- Lookups: Element 1-based verified `E3 idx1 -> 10`, `E4(-1) idx0 -> 10` (r19: card's old "0" shift claim was wrong); Element over constants `q=10` (idx 2 with -1 shift). Broken_weights timeout used n*m XmulYeqZ.
- Symmetry: XltY verified; LexOrder: `lex [b0 = 2, b1::{1..2}]` (x <=lex y), strict form `LexOrder(c,d,true)` equal rows -> consistency false.
- Implied: old section; SumInt used in 29 accepted models.
- Search: r19 timeouts all default labelling; accepted tsp uses rank vars with SmallestDomain/IndomainMin; SimpleSelect TSP and SmallestMin starts verified in T.java.

## Fix pass
- XltY -> `XlteqY(a[i], a[i+1])` for interchangeable variables (strict order wrongly forbids ties); XltY kept only for must-differ. Verified fix_jacop_java/F.java, G.java: chain XlteqY over x in 1..2 with z0=2 -> `true [z0 = 2, z1 = 2, z2 = 2]`.
- Lookups: index bound claim verified (G.java after consistency): `Element(idx -5..20, {10,20,30}, q)` -> `idx::{1..3} q::{10, 20, 30}`; constants product `Element(k,{7,14,21},y)` -> `y::{7, 14, 21}`.
- Implied: vague "Alldistinct over Alldifferent when pruning matters" (unevidenced performance claim) -> "`Alldistinct(vars)` for all-different (domain-consistent)"; pigeonhole 3 vars in 1..2 -> consistency false.
- Combined program F.java (Circuit+Element per row+SumInt total+LinearInt exactly-one+XlteqY+Alldistinct+SimpleSelect SmallestDomain/IndomainMin, labeling minimising tot): `true tot=11 [s0 = 2, s1 = 3, s2 = 4, s3 = 1]` (brute-force optimum 11). Domains bullet wording "also for the objective" (shortened only).
Command: podman run --rm --network=none --entrypoint sh -v fix_jacop_java:/w:Z localhost/dcp-eval/jacop_java:v1 -c 'cd /w && javac -cp /opt/jacop/jacop.jar F.java; java -cp /opt/jacop/jacop.jar:. F'

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
