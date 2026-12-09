"""Readiness checks for the aries_rust integration and its current image.

Drives the repository evaluator against real containers, prints a JSON object
mapping check name to Boolean on stdout, and exits nonzero if any check failed.
`python -m generation.readiness check --solver aries_rust` runs this and keeps
its output as the readiness evidence.

A submission is one Rust file defining `build`, spliced into a binary that the
image compiles against a prebuilt driver library, so this integration also has
to prove that a submission which does not compile is reported as
`compilation_error` rather than as some downstream failure. Every check below
pays a real `rustc` invocation.

Checks worth a word on what they actually assert. `malformed_output` uses a
submission that writes junk on stdout: the driver owns that stream for the JSONL
protocol, so anything a model prints there corrupts it, and the evaluator has to
reject the run rather than parse around it. `timeout_cleanup` uses an
unsatisfiable pigeonhole rather than a sleep, so it also exercises the path where
Aries itself is still searching when the budget runs out. `native_api` guards
the design of this integration: the handle a submission is given is
`aries_solver`'s own `Model`, and constraints are posted through Aries's own
constructors rather than a wrapper of ours. `error_detail` makes Aries itself
panic (a domain beyond its bounds) and requires its message in the result.
"""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from evaluation import evaluate, improving_incumbents
from evaluation.execution import image_identity
from evaluation.results import EvaluationError

SOLVER = "aries_rust"

# A tiny trusted reference, kept here so this script does not depend on the
# test suite. n=2 gives x+y==2 exactly three solutions.
REFERENCE = '''
# Data
n = 2
optimize = False
# End of data
import cpmpy as cp
import json
x = cp.intvar(0, n, name="x")
y = cp.intvar(0, n, name="y")
model = cp.Model(x + y >= n if optimize else x + y == n)
if optimize:
    model.minimize(x + y)
model.solve()
solution = {"x": int(x.value()), "y": y.value()}
print(json.dumps(solution))
'''
OPTIMIZING = REFERENCE.replace("optimize = False", "optimize = True")
MAXIMIZING = OPTIMIZING.replace("model.minimize", "model.maximize")

HEAD = "fn build(inst: &Instance, model: &mut Model) -> Outputs {\n"
TAIL = "}\n"
DECLARE = ("    let n = inst.int(\"n\");\n"
           "    let x = model.new_variable(0, n);\n"
           "    let y = model.new_variable(0, n);\n")
EXPORT = ("    let mut out = Outputs::new();\n"
          "    out.put(\"x\", x);\n"
          "    out.put(\"y\", y);\n")

GOOD = (HEAD + DECLARE
        + "    model.enforce(eq(LinSum::zero() + x + y, n));\n"
        + EXPORT + "    out\n" + TAIL)
# `n` is a maximum here, so the objective has room to move in both directions.
OPTIMAL = (HEAD + DECLARE
           + "    model.enforce(geq(LinSum::zero() + x + y, n));\n"
           + "    let total = model.new_variable(0, 2 * n);\n"
           + "    model.enforce(eq(total, LinSum::zero() + x + y));\n"
           + EXPORT + "    out.DIRECTION(total);\n    out\n" + TAIL)
# Compiles and solves, then corrupts the protocol stream the driver owns.
MALFORMED = (HEAD + DECLARE
             + "    model.enforce(eq(LinSum::zero() + x + y, n));\n"
             + "    println!(\"this is not a protocol record\");\n"
             + EXPORT + "    out\n" + TAIL)
UNSATISFIABLE = (HEAD + DECLARE
                 + "    model.enforce(eq(x, 0));\n"
                 + "    model.enforce(eq(x, 1));\n"
                 + EXPORT + "    out\n" + TAIL)
# 40 pigeons into 39 holes: genuinely unsatisfiable and slow enough that a
# two-second budget expires inside Aries's search.
SLOW = (HEAD + DECLARE
        + "    model.enforce(eq(LinSum::zero() + x + y, n));\n"
        + "    let birds: Vec<Var> = (0..40).map(|_| model.new_variable(0, 38)).collect();\n"
        + "    model.enforce(all_different(birds));\n"
        + EXPORT + "    out\n" + TAIL)
UNCOMPILABLE = "this is not Rust\n"

# Aries has no zero-scale trap of Pumpkin's kind: a zero weight is an ordinary term. This submission posts sums with
# zero weights, a sum whose weights are all zero, and an objective written as a scaled term, and must be accepted,
# which is what the modelling skill tells models they may rely on.
ZERO_COEFFICIENTS = (
    HEAD + DECLARE
    + "    let pad = model.new_variable(0, 5);\n"
    + "    let weights = [1, 1, 0];\n"
    + "    let vars = [x, y, pad];\n"
    + "    let mut sum = LinSum::zero();\n"
    + "    for (w, v) in weights.iter().zip(vars) {\n"
    + "        sum += v * *w;\n"
    + "    }\n"
    + "    model.enforce(eq(sum, n));\n"
    + "    let mut nothing = LinSum::zero();\n"
    + "    for v in vars {\n"
    + "        nothing += v * 0;\n"
    + "    }\n"
    + "    model.enforce(leq(nothing, 0));\n"
    + EXPORT + "    out\n" + TAIL)

# Rust can inspect its own container, so this check runs through the real
# submission path. A failed probe panics, which the driver reports as an
# execution error, so the check only passes when every probe held.
ISOLATED = r'''fn build(inst: &Instance, model: &mut Model) -> Outputs {
    use std::collections::BTreeSet;
    use std::net::TcpStream;
    use std::time::Duration;

    // Effective uid: /proc/self/status reports it without an extra crate.
    let status = std::fs::read_to_string("/proc/self/status").expect("cannot read /proc/self/status");
    let uid_line = status
        .lines()
        .find(|line| line.starts_with("Uid:"))
        .expect("no Uid line in /proc/self/status");
    let uid: u32 = uid_line.split_whitespace().nth(1).unwrap().parse().unwrap();
    assert_ne!(uid, 0, "container runs as root");

    assert!(!std::path::Path::new("/dataset").exists(), "dataset is visible to the candidate");

    let entries: BTreeSet<String> = std::fs::read_dir("/input")
        .expect("cannot list /input")
        .map(|entry| entry.unwrap().file_name().to_string_lossy().into_owned())
        .collect();
    let expected: BTreeSet<String> =
        ["model.rs".to_string(), "request.json".to_string()].into_iter().collect();
    assert_eq!(entries, expected, "unexpected /input");

    assert!(std::fs::write("/input/written", b"x").is_err(), "input is writable");

    let address: std::net::SocketAddr = "1.1.1.1:443".parse().expect("address");
    let reachable = TcpStream::connect_timeout(&address, Duration::from_millis(500)).is_ok();
    assert!(!reachable, "network reachable");

    let n = inst.int("n");
    let x = model.new_variable(0, n);
    let y = model.new_variable(0, n);
    model.enforce(eq(LinSum::zero() + x + y, n));
    let mut out = Outputs::new();
    out.put("x", x);
    out.put("y", y);
    out
}
'''

# The driver must hand over Aries's own Model and wrap none of its modelling API.
NATIVE = r'''fn build(inst: &Instance, model: &mut Model) -> Outputs {
    // The handle a submission is given is aries_solver's own Model. This binding
    // would not typecheck against a wrapper.
    let checked: &mut aries_solver::model::Model<String> = model;

    let n = inst.int("n");
    let x: aries_solver::core::Var = checked.new_variable(0, n);
    let y = checked.new_variable(0, n);
    // Posted through Aries's own constraint constructors, by their full paths.
    checked.enforce(aries_solver::lang::expr::eq(LinSum::zero() + x + y, n));
    let spare: Vec<Var> = (0..3).map(|_| checked.new_variable(1, 3)).collect();
    checked.enforce(aries_solver::lang::expr::all_different(spare));

    let mut out = Outputs::new();
    out.put("x", x);
    out.put("y", y);
    out
}
'''


# ---------------------------------------------------------------------------
# Bug-class checks (readiness level 2). The trusted references below are the
# cpmpy_python ones, copied verbatim; each submission is this integration's own
# Rust form of the same model.
EASY_MIN = """
# Data
n = 2
# End of data
import cpmpy as cp
import json
x = cp.intvar(0, 10, name="x")
model = cp.Model(x >= n)
model.minimize(x)
model.solve()
solution = {"x": int(x.value())}
print(json.dumps(solution))
"""

STEP_REF = EASY_MIN.replace("x >= n", "x >= n - 1")

SUM_REF = """
# Data
n = 2
# End of data
import cpmpy as cp
import json
x = cp.intvar(0, 2, shape=4, name="x")
model = cp.Model(cp.sum(x) >= n)
model.minimize(cp.sum(x))
model.solve()
solution = {"x": x.value().tolist()}
print(json.dumps(solution))
"""

SHAPES_REF = """
# Data
n = 2
# End of data
import cpmpy as cp
import json
cube = cp.intvar(0, 10, shape=(2, 2, 2), name="cube")
grid = cp.boolvar(shape=(2, 2), name="grid")
big = cp.intvar(0, 40000000000, name="big")
model = cp.Model([cube[i, j, k] == i + j + k + n for i in range(2) for j in range(2) for k in range(2)],
                 [grid[i, j] == (i == j) for i in range(2) for j in range(2)],
                 big == 30000000000 + n)
model.solve()
solution = {"cube": cube.value().tolist(), "grid": grid.value().tolist(), "big": int(big.value())}
print(json.dumps(solution))
"""

SHAPED_REF = """
# Data
n = 2
rows = [[1], [2, 3]]
mixed = [[1, "a"], [2, "b"]]
label = "first"
# End of data
import cpmpy as cp
import json
total = cp.intvar(0, 1000, name="total")
key = cp.intvar(0, 1000, name="key")
model = cp.Model(total == n + sum(sum(row) for row in rows), key == sum(row[0] for row in mixed))
model.solve()
solution = {"total": int(total.value()), "key": int(key.value())}
print(json.dumps(solution))
"""

SHAPED_INSTANCE = {"n": 3, "rows": [[4, 5, 6], [], [1]], "mixed": [[3, "c"]], "label": "second",
                   "name": "readiness", "note": "ragged rows, mixed rows, an unused string"}

LARGE_REF = """
# Data
n = 1500
# End of data
import cpmpy as cp
import json
b = cp.boolvar(shape=3000, name="b")
count = cp.intvar(0, 3000, name="count")
model = cp.Model(count == cp.sum(b), count == n)
model.solve()
solution = {"b": b.value().tolist(), "count": int(count.value())}
print(json.dumps(solution))
"""

# optimization_timeout: the submission adds an unrelated hard part to its objective, so Aries finds
# solutions at once but cannot prove the optimum in 3 s. Forty even weights and an odd target: a subset
# can never hit the target, so the gap is at least 1, but only an exhaustive search establishes that
# (the incumbents reach the optimum in under a second and the proof does not finish in 40 s). A Golomb
# ruler does not serve here: Aries's default search finds no ruler of even 6 marks within seconds, so no
# solution would be in hand when the budget runs out.
UNPROVABLE = """fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let x = model.new_variable(0, 10);
    model.enforce(geq(x, n));
    let mut seed: i64 = 12345;
    let weights: Vec<i32> = (0..40)
        .map(|_| {
            seed = (seed * 1103515245 + 12345) % 2147483648;
            2 * (100_000 + (seed % 900_000) as i32)
        })
        .collect();
    let picks: Vec<Var> = weights.iter().map(|_| model.new_variable(0, 1)).collect();
    let mut sum = LinSum::zero();
    for (w, p) in weights.iter().zip(&picks) {
        sum += *p * *w;
    }
    let half = weights.iter().sum::<i32>() / 2;
    let target = if half % 2 == 0 { half + 1 } else { half };
    let gap = model.new_variable(0, 100_000_000);
    model.enforce(geq(gap, sum.clone() - target));
    model.enforce(geq(gap, target - sum));
    let total = model.new_variable(0, 100_000_010);
    model.enforce(eq(total, LinSum::zero() + x + gap));
    let mut out = Outputs::new();
    out.put("x", x);
    out.minimize(total);
    out
}
"""

# minimization_step_one: x = n - 1 is the optimum, and x = n is one above it. The helper
# h = n - x is created after x, and Aries's default search tries h = 0 first, which puts
# x = n as the first improving solution (checked: objectives 2, then the optimum 1).
# A runner that stopped at its first solution would emit n and fail.
STEP_RS = """fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let x = model.new_variable(n - 1, n);
    let h = model.new_variable(0, 1);
    model.enforce(eq(LinSum::zero() + x + h, n));
    let mut out = Outputs::new();
    out.put("x", x);
    out.minimize(x);
    out
}
"""

# incumbents_maximize: x in {n - 1, n}, maximised; Aries tries the lower value first (checked: the
# incumbents are n - 1, then n), so the incumbents must rise to the optimum n.
STEP_MAX_REF = EASY_MIN.replace("x >= n", "(x >= n - 1) & (x <= n)").replace("model.minimize", "model.maximize")
STEP_MAX_RS = """fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let x = model.new_variable(n - 1, n);
    let mut out = Outputs::new();
    out.put("x", x);
    out.maximize(x);
    out
}
"""
# objective_values: every reported objective must be the problem's own value. A maximisation whose objective has
# a constant term (3 + x + y under x + y <= n, optimum 5) and a minimisation with a negative optimum (x - y - 3,
# optimum -5).
OBJECTIVE_REF = """
# Data
n = 2
# End of data
import cpmpy as cp
import json
x = cp.intvar(0, n, name="x")
y = cp.intvar(0, n, name="y")
model = cp.Model(x + y <= n)
model.DIRECTION(EXPRESSION)
model.solve()
solution = {"x": int(x.value()), "y": int(y.value())}
print(json.dumps(solution))
"""
CONSTANT_MAX_REF = OBJECTIVE_REF.replace("DIRECTION", "maximize").replace("EXPRESSION", "3 + x + y")
NEGATIVE_MIN_REF = OBJECTIVE_REF.replace("DIRECTION", "minimize").replace("EXPRESSION", "x - y - 3")


def objective_model(expression, direction):
    # obj is tied to x and y by obj == expression, with x + y <= n.
    return (HEAD + DECLARE
            + "    model.enforce(leq(LinSum::zero() + x + y, n));\n"
            + "    let obj = model.new_variable(-10, 10);\n"
            + f"    model.enforce(eq(obj, {expression}));\n"
            + EXPORT + f"    out.{direction}(obj);\n    out\n" + TAIL)


CONSTANT_MAX = objective_model("LinSum::zero() + x + y + 3", "maximize")
NEGATIVE_MIN = objective_model("LinSum::zero() + x - y - 3", "minimize")

# linterm_objective: the objective is declared as a scaled term with a constant, not as a variable
# (minimise 3 * x + 2 over x >= n; optimum 3 * n + 2, with the reported objective that value).
LINTERM_REF = EASY_MIN.replace("model.minimize(x)", "model.minimize(3 * x + 2)")
LINTERM_RS = """fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let x = model.new_variable(0, 10);
    model.enforce(geq(x, n));
    let mut out = Outputs::new();
    out.put("x", x);
    out.minimize(x * 3 + 2);
    out
}
"""

# optimum_enumeration: four values in 0..2 with a sum of at least n; ten optimal tuples.
SUM_RS = """fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let x: Vec<Var> = (0..4).map(|_| model.new_variable(0, 2)).collect();
    let total = model.new_variable(0, 8);
    let sum: LinSum = x.iter().copied().sum();
    model.enforce(geq(sum.clone(), n));
    model.enforce(eq(total, sum));
    let mut out = Outputs::new();
    out.put("x", x);
    out.minimize(total);
    out
}
"""

# output_shapes: a 2x2x2 integer cube and a 2x2 Boolean grid are carried; the 30000000002 scalar is
# beyond Aries's variable bounds (+-715827882), so build refuses it. CONTRACT.md documents the limit.
SHAPES_RS = """fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let mut cube: Vec<Vec<Vec<Var>>> = Vec::new();
    for _ in 0..2 {
        let mut plane = Vec::new();
        for _ in 0..2 {
            let mut row = Vec::new();
            for _ in 0..2 {
                row.push(model.new_variable(0, 10));
            }
            plane.push(row);
        }
        cube.push(plane);
    }
    let mut grid: Vec<Vec<Lit>> = Vec::new();
    for _ in 0..2 {
        let mut row = Vec::new();
        for _ in 0..2 {
            let b: Lit = model.new_bvar("cell").into();
            row.push(b);
        }
        grid.push(row);
    }
    for i in 0..2usize {
        for j in 0..2usize {
            for k in 0..2usize {
                let rhs = (i + j + k) as i32 + n;
                model.enforce(eq(cube[i][j][k], rhs));
            }
        }
    }
    for i in 0..2usize {
        for j in 0..2usize {
            if i == j {
                model.enforce(or([grid[i][j]]));
            } else {
                model.enforce(or([!grid[i][j]]));
            }
        }
    }
    let mut out = Outputs::new();
    out.put("cube", cube);
    out.put("grid", grid);
    let big: i64 = 30_000_000_000 + n as i64;
    assert!(big <= INT_CST_MAX as i64, "output 'big' needs {big}, beyond the domain limit of Aries ({INT_CST_MAX})");
    out
}
"""

# instance_shapes: ragged rows, rows of mixed types (only the integer column is read) and
# string fields the model never reads.
SHAPED_RS = """fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let rows = inst.matrix("rows");
    let pairs = inst.get("mixed").as_array().expect("mixed is an array");
    let row_total: i32 = rows.iter().map(|row| row.iter().sum::<i32>()).sum();
    let key_total: i32 = pairs.iter().map(|row| row[0].as_i64().expect("integer") as i32).sum();
    let total = model.new_variable(0, 1000);
    let key = model.new_variable(0, 1000);
    model.enforce(eq(total, n + row_total));
    model.enforce(eq(key, key_total));
    let mut out = Outputs::new();
    out.put("total", total);
    out.put("key", key);
    out
}
"""

# error_detail: Aries itself panics. A variable whose bounds are outside Aries's range is refused by the
# library with its own message, and that message has to reach the result.
FAILING_RS = """fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let x = model.new_variable(0, n);
    let wide = model.new_variable(i32::MIN, i32::MAX);
    let mut out = Outputs::new();
    out.put("x", x);
    out.put("wide", wide);
    out
}
"""

# stray_stdout: the submission logs to stderr. Stdout is the protocol stream, so a
# println! there is the malformed_output case, not this one.
CHATTY_RS = """fn build(inst: &Instance, model: &mut Model) -> Outputs {
    eprintln!("loading the model");
    let n = inst.int("n");
    eprintln!("building for n = {}", n);
    let x = model.new_variable(0, n);
    let y = model.new_variable(0, n);
    model.enforce(eq(LinSum::zero() + x + y, n));
    let mut out = Outputs::new();
    out.put("x", x);
    out.put("y", y);
    out
}
"""

# auxiliary_free_distinct: a free variable that no declared output mentions.
AUXILIARY_RS = """fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let x = model.new_variable(0, n);
    let y = model.new_variable(0, n);
    let _spare = model.new_variable(0, 5);
    model.enforce(eq(LinSum::zero() + x + y, n));
    let mut out = Outputs::new();
    out.put("x", x);
    out.put("y", y);
    out
}
"""

# large_model: 3000 0/1 integers in one sum, reported as an output.
LARGE_RS = """fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let b: Vec<Var> = (0..3000).map(|_| model.new_variable(0, 1)).collect();
    let count = model.new_variable(0, 3000);
    let sum: LinSum = b.iter().copied().sum();
    model.enforce(eq(count, sum));
    model.enforce(eq(count, n));
    let mut out = Outputs::new();
    out.put("b", b);
    out.put("count", count);
    out
}
"""


def main():
    results = {}
    with tempfile.TemporaryDirectory(prefix="dcp_readiness_") as directory:
        temp = Path(directory)

        def candidate(name, source):
            path = temp / f"{name}.rs"
            path.write_text(source, encoding="utf-8")
            return path

        def check(name, source, reference=REFERENCE, expected=None, **kwargs):
            result = evaluate(candidate(name, source), "readiness", SOLVER,
                              reference_source=reference, **kwargs)
            results[name] = result["accepted"] if expected is None else (
                not result["accepted"] and result["reason"] in expected)
            return result

        check("satisfaction", GOOD)
        check("changed_instances", GOOD, instances=[{"n": 3, "optimize": False}], instance_count=2)
        check("enumeration", GOOD, solution_limit=3)
        check("minimization", OPTIMAL.replace("DIRECTION", "minimize"), reference=OPTIMIZING)
        check("maximization", OPTIMAL.replace("DIRECTION", "maximize"), reference=MAXIMIZING)
        check("native_api", NATIVE)
        check("isolation", ISOLATED)
        check("malformed_output", MALFORMED, expected={"execution_error", "invalid_output"})
        check("empty_output", UNSATISFIABLE, expected={"no_solution"})
        check("timeout_cleanup", SLOW, expected={"execution_timeout"}, execution_timeout=2)
        check("compilation_error", UNCOMPILABLE, expected={"compilation_error"})
        check("zero_coefficients", ZERO_COEFFICIENTS)

        # Bug-class checks (readiness level 2).
        result = evaluate(candidate("optimization_timeout", UNPROVABLE), "readiness", SOLVER,
                          reference_source=EASY_MIN, execution_timeout=3)
        results["optimization_timeout"] = (result["reason"] == "execution_timeout"
                                           and all(item.get("solutions_received", 0) == 0
                                                   for item in result["instances"]))
        check("minimization_step_one", STEP_RS, reference=STEP_REF)
        # The first solution (2) is not optimal: the optimisation callback reports it, then the optimum 1.
        results["incumbents"] = improving_incumbents(check("incumbents", STEP_RS, reference=STEP_REF))
        results["incumbents_maximize"] = improving_incumbents(
            check("incumbents_maximize", STEP_MAX_RS, reference=STEP_MAX_REF), minimize=False)
        # Acceptance includes every reported objective being the reference's optimum.
        objective_max = check("objective_values", CONSTANT_MAX, reference=CONSTANT_MAX_REF)["accepted"]
        objective_min = check("objective_values", NEGATIVE_MIN, reference=NEGATIVE_MIN_REF)["accepted"]
        results["objective_values"] = objective_max and objective_min
        check("linterm_objective", LINTERM_RS, reference=LINTERM_REF)
        result = check("optimum_enumeration", SUM_RS, reference=SUM_REF, solution_limit=3)
        results["optimum_enumeration"] = result["accepted"] and result["solutions_checked"] == 3
        # The refusal of a value beyond Aries's bounds is the documented limit, raised by build as an execution_error.
        result = evaluate(candidate("output_shapes", SHAPES_RS), "readiness", SOLVER,
                          reference_source=SHAPES_REF)
        results["output_shapes"] = (result["reason"] == "execution_error"
                                    and "domain limit of Aries" in json.dumps(result))
        check("instance_shapes", SHAPED_RS, reference=SHAPED_REF, instances=[SHAPED_INSTANCE], instance_count=2)
        result = evaluate(candidate("error_detail", FAILING_RS), "readiness", SOLVER, reference_source=REFERENCE)
        results["error_detail"] = (result["reason"] == "execution_error"
                                   and "exceeds maximum values" in json.dumps(result))
        check("stray_stdout", CHATTY_RS)
        result = check("auxiliary_free_distinct", AUXILIARY_RS, solution_limit=3)
        results["auxiliary_free_distinct"] = result["accepted"] and result["solutions_checked"] == 3
        check("large_model", LARGE_RS, reference=LARGE_REF, execution_timeout=120, reference_timeout=120)

    try:
        image_identity({"id": SOLVER, "image": "dcp-eval/definitely-absent:readiness"})
        results["missing_image"] = False
    except EvaluationError as error:
        results["missing_image"] = error.reason == "infrastructure_error"

    print(json.dumps(results, sort_keys=True))
    if not all(results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
