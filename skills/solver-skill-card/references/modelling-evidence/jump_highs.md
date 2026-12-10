# Efficient modelling evidence: jump_highs

Every construct in the card's Efficient modelling section was run in the solver's image; every claim about what a construct becomes inside the engine was checked against the installed library (source, headers, docstrings or exported models) and rewritten or dropped when it could not be confirmed.

Claims: LP-based branch and cut / big-M strength: general MIP knowledge (HiGHS docs). Bridging of MOI.AllDifferent, indicator: run scratch_jump_highs/e.jl in localhost/dcp-eval/jump_highs:v1: model with one-hot, AllDifferent, `b => {}` solved OPTIMAL 8.0; MOI.supports_constraint(HiGHS, AllDifferent / Indicator) = false (so bridged). MOI.Table bridging: stated by JuMP/MOI bridge docs (not rerun). Linear forms, disjunction, symmetry, implied: verified in modelling-evidence/jump_highs.md.

## Claims check
1. "MOI.AllDifferent not native: bridged to binaries": confirmed. MOI.supports_constraint(HiGHS, AllDifferent)=false; MOI src Bridges/Constraint/bridges/AllDifferentToCountDistinctBridge.jl (AllDifferent -> CountDistinct) then CountDistinctToMILPBridge.jl (MILP). Run claims_jump_highs/c.jl: OPTIMAL 7.0.
2. "MOI.Table not native: bridged to binaries": confirmed. supports_constraint(HiGHS, Table{Float64})=false; TableToMILPBridge.jl creates ZeroOne z_j, sum z=1, sum t_ij z_j = x_i. Same run.
3. "b => {e <= k} bridged to a big-M row from variable bounds": confirmed. IndicatorToMILPBridge.jl: slack M = set.lower - bounds (get_bounds of the function), indicator must be binary. Same run.
4. Linear forms (AND/max/abs) "plain LP rows": confirmed, they are ordinary linear constraints (no internals claim).
5. Smaller M gives stronger LP / implied rows tighten relaxation: general MIP fact, no engine-internal claim; kept.
Totals: 5 confirmed (3 internals), 0 rewritten, 0 dropped.

## Earlier evidence (r20 Modelling section, replaced)

# jump_highs sources
All verified in localhost/dcp-eval/jump_highs:v1 with `julia /w/t.jl` (scratch_jump_highs/t.jl), output lines "1 OPTIMAL 20", "2 7", "3 5.0 3.0", "4 2.0", "5 21", "6 [1.0, 3.0, 5.0]".
- Domains/one-hot, all-different: old card section; r19 w0 lead: magic_hexagon timeout with bridged `MOI.AllDifferent`; rcps timeout from loose horizon. Test 1 (one-hot + element + sum<=1) optimal.
- Tour: tsp timeout with MTZ (r19 w0); form with `o[1]==1` and i,j>=2 checked in test 5 (4-node tour, 21 = correct optimum).
- Lookups: products/max/abs, test 3 (pr=5.0, d=3.0 correct) ; test 4 shows `b => {}` works, but big_bang2 timed out with 36 indicators (r19 w0), hence disjunction bullet.
- Disjunctions: test 2 (makespan 7 = 3+4).
- Symmetry/implied: test 6 (strict ordering plus sum gives [1,3,5]); style from accepted pulp_cbc pilot.

## Fix pass
Verified with `podman run --rm --network=none --entrypoint julia -v fix_jump_highs:/w:Z localhost/dcp-eval/jump_highs:v1 /w/t.jl`; output: "1 OPTIMAL 6.0 [4.0, 3.0, 2.0]", "2 1.0 5.0 3.0 5.0", "3 7.0", "4 21.0", "5 [2.0, 2.0, 2.0]" (all correct).
Changes: dropped "stronger than" claim (now only states MOI.AllDifferent is bridged); tour order vars bounded `1 <= o[i] <= n`; declared Bin for `b`/`y`/`go`; table cost sum fully indexed; abs form notes it is for minimised `d`; `u` bounded in product; M defined as latest end time; symmetry changed from strict `- 1` to `<=` (ties allowed); order/start variables added to bounds bullet.

2026-12-09: the example now builds the model in a function (C++/Java: a function taking the solver or store; Prolog/Picat: a predicate) from its data, then solves and prints. Run in its dcp-eval image: `22 [0, 1, 1]`.
