# Efficient modelling evidence: docplex_cplex

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

- Linear first: aux variables for abs/min/max verified earlier (nv > declared) in evidence file; linear rows = docs (Model.sum/add_constraints).
- Tight bounds/LP: general MILP knowledge; no new construct.
- Big-M vs indicator: big-M disjunction + add_equivalence + one-hot run in scratch_docplex_cplex/t.py via podman run --rm --network=none --entrypoint python3 -v $D:/w:Z localhost/dcp-eval/docplex_cplex:v1 /w/t.py -> "52.0 2.0 0 0 0" (correct). Weaker-relaxation claim from CPLEX docs on indicator constraints (not run).
- One-hot, symmetry, implied: verified in evidence file.

## Claims check
Run: claims_docplex_cplex/t.py in image, LP export inspected.
- add_constraints/sum give plain rows: confirmed (LP export rows c1..c2).
- abs/min/max add aux variables and constraints: confirmed, but rewritten with exact form: abs -> extra vars + SOS1 (s1: S1), min -> binaries + indicator constraints (lc3, lc4).
- Big-M row stays in the LP: rewritten to "is an ordinary row" (confirmed c2 in LP export).
- indicator/equivalence become indicator constraints without M: confirmed (lc1 `b = 1 -> ...`, lc2 `c = 1 <-> ...`).
- "weaker relaxation": dropped (not verified).
- One-hot sparse linear link, tight bounds, symmetry, implied: no internals claims (plain linear rows/bounds).
Totals: confirmed 3, rewritten 2, dropped 1.

## Earlier evidence (r20 Modelling section, replaced)

# docplex_cplex sources
- Domains, Structure, Symmetry, Implied: old section (83dcfc909) idioms; accepted models use add_constraints (98/159), model.min (38), add_indicator (16). Verified: scratch t.py (one-hot + x==sum(v*y), all-different sums, x[i]<=x[i+1]-1, tour with add_indicator and o[0]==0) ran: "15.0 [1, 2, 3, 4] 1 [0, 2, 1] nv 46 nc 45".
- Lookups: add_equivalence(z, a+b==2) verified in t.py (z=1 when a=b=1); product via two add_indicator verified in t2.py (pr=5 with u=5,z=1).
- Disjunctions: add_indicator with active_value=1/0 verified in t2.py (makespan 5, s1=0,s2=3,b=1).
- Size: r19 w0 lead: 5/7 failures were model-size rejections (558-3009 vars/consts incl. auxiliaries); stated generically as a size lever. model.max/abs verified in t.py (mx==m.max(x), d==m.abs(...)); they create auxiliaries (nv 46 > declared vars).
- Command: podman run --rm --network=none --entrypoint python3 -v scratch:/w:Z localhost/dcp-eval/docplex_cplex:v1 /w/t.py

## Fix pass
- Tour: added bounded order vars `o[i]` in [0, n-1] (idiom was missing bounds); product `pr` bounded; symmetry changed from strict `x[i] <= x[i+1]-1` to `<=` (ties allowed), strict only if values must differ; dropped "large domain: keep x[i] alone" and shortened Implied wording to fit 1100 chars. No performance claims were present.
- Verified: combined program fix_docplex_cplex/t.py (tour with bounded o + indicators, one-hot alldiff with strict order, add_equivalence AND, product via two indicators, disjunction+makespan) via `podman run --rm --network=none --entrypoint python3 -v $PWD:/w:Z localhost/dcp-eval/docplex_cplex:v1 /w/t.py` -> "10.0 [0, 1.0, 2.0, 3.0] [0, 1, 2] 5.0 3.0 0" (tour cost 5 + makespan 5, correct). The `<=` ordering is a relaxation of the verified strict form; not separately run.
- Final trim kept the one-hot sum==1 (needed for completeness); final wc -m checked.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
