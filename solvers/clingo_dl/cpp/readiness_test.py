"""Readiness checks for the clingo_dl_cpp integration and its current image.

Drives the repository evaluator against real containers, prints a JSON object
mapping check name to Boolean on stdout, and exits nonzero if any check failed.
`python -m generation.readiness check --solver clingo_dl_cpp` runs this and keeps
its output as the readiness evidence.

A submission here is a C++ file whose model class adds ASP text and declares outputs and an
objective. Each submission below is built from an ASP program by `cpp()`, which wraps it in a
class that also turns the instance into facts (an instance reaches the model as JSON, so the
conversion is the submission's), and states the objective the program implies. The
`dl_*` checks cover what is particular to clingo-dl: outputs carried by difference-logic
variables, and an objective that is such a variable. The `reader_*` checks cover what the C++
interface adds: an output read by the model's own function.
"""
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from evaluation import evaluate, improving_incumbents
from evaluation.execution import image_identity, integration, run_process
from evaluation.results import EvaluationError

SOLVER = "clingo_dl_cpp"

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
# The problem's own objective, with a constant term (optimum 3 + 2n = 7) and with a negative optimum (2 - 10 = -8):
# every reported objective must be that value, not clingo's cost (negated for a #maximize).
CONSTANT_MAXIMIZING = OPTIMIZING.replace("model.minimize(x + y)", "model.maximize(3 + x + y)")
NEGATIVE_MINIMIZING = OPTIMIZING.replace("model.minimize(x + y)", "model.minimize(x + y - 10)")

GOOD = """val(0..N) :- n(N).
1 { xv(X) : val(X) } 1.
1 { yv(Y) : val(Y) } 1.
:- xv(X), yv(Y), n(N), X + Y != N.
x(X) :- xv(X).
y(Y) :- yv(Y).
#show x/1.
#show y/1.
"""
OPTIMAL = """val(0..N) :- n(N).
1 { xv(X) : val(X) } 1.
1 { yv(Y) : val(Y) } 1.
:- xv(X), yv(Y), n(N), X + Y < N.
x(X) :- xv(X).
y(Y) :- yv(Y).
#DIRECTION { X + Y : xv(X), yv(Y) }.
#show x/1.
#show y/1.
"""
# The objective's constant as a weighted element of its own.
CONSTANT_MAX = OPTIMAL.replace("#DIRECTION { X + Y", "#maximize { 3,offset ; X + Y")
NEGATIVE_MIN = OPTIMAL.replace("#DIRECTION { X + Y", "#minimize { -10,offset ; X + Y")
# Shows nothing, so the runner cannot tell what the declared outputs are.
MALFORMED = "val(0..N) :- n(N).\n1 { xv(X) : val(X) } 1.\n"
UNSATISFIABLE = "x(0).\ny(0).\n:- #true.\n#show x/1.\n#show y/1.\n"
# Pigeonhole is unsatisfiable and exponentially hard, so it exhausts any budget.
PIGEONS = """hole(1..15).
pigeon(1..16).
1 { inside(P,H) : hole(H) } 1 :- pigeon(P).
"""
SLOW = PIGEONS + ":- inside(P1,H), inside(P2,H), P1 < P2.\nx(0).\ny(2).\n#show x/1.\n#show y/1.\n"

# ---------------------------------------------------------------------------
# Difference logic. The reference: x <= y, y >= n, both in 0..2n; the optimum of
# minimising y is n, reached by n + 1 values of x, and maximising y gives 2n.
DL_REFERENCE = '''
# Data
n = 2
# End of data
import cpmpy as cp
import json
x = cp.intvar(0, 2 * n, name="x")
y = cp.intvar(0, 2 * n, name="y")
model = cp.Model(x <= y, y >= n)
model.minimize(y)
model.solve()
solution = {"x": int(x.value()), "y": int(y.value())}
print(json.dumps(solution))
'''
DL_MAXIMIZING = DL_REFERENCE.replace("model.minimize", "model.maximize")
DL_ONLY_Y = DL_REFERENCE.replace('{"x": int(x.value()), "y": int(y.value())}', '{"y": int(y.value())}')
DL = """&diff { 0 - x } <= 0. &diff { x - 0 } <= 2*N :- n(N).
&diff { 0 - y } <= -N :- n(N). &diff { y - 0 } <= 2*N :- n(N).
&diff { x - y } <= 0.
DIRECTION_variable(y).
"""
DL_MIN = DL.replace("DIRECTION", "minimize")
DL_MAX = DL.replace("DIRECTION", "maximize")
# dl_step_one: the search reaches y = n + 1 first (the choice atom b is false by default), so a runner whose
# bound on the objective skips one value reports n + 1 as the optimum.
DL_STEP = """{ b }.
&diff { 0 - x } <= 0. &diff { x - 0 } <= 2*N :- n(N).
&diff { 0 - y } <= -N-1 :- n(N), not b.
&diff { 0 - y } <= -N :- n(N), b.
&diff { y - 0 } <= 2*N :- n(N).
&diff { x - y } <= 0.
minimize_variable(y).
"""
DL_STEP_REFERENCE = DL_REFERENCE
# dl_objective_values: the objective variable z sits 3 above y (maximised, optimum 2n + 3) or 10 below it
# (minimised, optimum n - 10 < 0).
DL_CONSTANT_MAXIMIZING = DL_MAXIMIZING.replace("model.maximize(y)", "model.maximize(3 + y)")
DL_NEGATIVE_MINIMIZING = DL_REFERENCE.replace("model.minimize(y)", "model.minimize(y - 10)")
DL_CONSTANT = DL_MAX.replace("maximize_variable(y).", "&diff { z - y } = 3.\nmaximize_variable(z).")
DL_NEGATIVE = DL_MIN.replace("minimize_variable(y).", "&diff { z - y } = -10.\nminimize_variable(z).")
# A scheduling model: three jobs on one machine, with the makespan as the objective and the start times as
# difference-logic outputs.
SCHEDULE_REFERENCE = '''
# Data
durations = [2, 3, 4]
# End of data
import cpmpy as cp
import json
start = cp.intvar(0, 20, shape=3, name="start")
makespan = cp.intvar(0, 20, name="makespan")
model = cp.Model([cp.NoOverlap(start, durations, start + durations)],
                 [start[i] + durations[i] <= makespan for i in range(3)])
model.minimize(makespan)
model.solve()
solution = {"start": start.value().tolist(), "makespan": int(makespan.value())}
print(json.dumps(solution))
'''
SCHEDULE = """job(0..2).
{ before(X,Y) } :- job(X), job(Y), X < Y.
before(Y,X) :- job(X), job(Y), X < Y, not before(X,Y).
&diff { start(X) - start(Y) } <= -D :- before(X,Y), durations(X,D).
&diff { 0 - start(J) } <= 0 :- job(J).
&diff { start(J) - makespan } <= -D :- durations(J,D).
&diff { makespan - 0 } <= 20.
minimize_variable(makespan).
"""

# A field whose name starts with an underscore and then a capital. clingo reads
# `_N` as a variable, so the runner carries it as `_n`.
UNDERSCORED_REFERENCE = '''
# Data
_N = 2
# End of data
import cpmpy as cp
import json
x = cp.intvar(0, _N, name="x")
y = cp.intvar(0, _N, name="y")
model = cp.Model(x + y == _N)
model.solve()
solution = {"x": int(x.value()), "y": y.value()}
print(json.dumps(solution))
'''
UNDERSCORED = GOOD.replace("val(0..N) :- n(N).", "val(0..N) :- _n(N).").replace(
    ":- xv(X), yv(Y), n(N),", ":- xv(X), yv(Y), _n(N),")

# Strings, read character by character: the length of each word and the
# alphabet position of its last letter. Only the *_char facts carry that.
STRINGS_REFERENCE = '''
# Data
alphabet = "ABEKNOXY"
words = ["BAKE", "ONYX", "AXE"]
# End of data
import cpmpy as cp
import json
letters = cp.intvar(0, 20, shape=len(words), name="letters")
last = cp.intvar(0, len(alphabet) - 1, shape=len(words), name="last")
model = cp.Model([letters[w] == len(word) for w, word in enumerate(words)],
                 [last[w] == alphabet.index(word[-1]) for w, word in enumerate(words)])
model.solve()
solution = {"letters": letters.value().tolist(), "last": last.value().tolist()}
print(json.dumps(solution))
'''
STRINGS = """letters(W,N) :- words(W,_), N = #count { P : words_char(W,P,_) }.
last(W,L) :- words_char(W,P,C), not words_char(W,P+1,_), alphabet_char(L,C).
#show letters/2.
#show last/2.
"""
# The model spells the strings out itself: one fact per character, as a C++ model would.
SPELLING = r"""
    for (const char* field : {"alphabet", "words"}) {
      const json& value = instance.at(field);
      std::vector<std::string> list = value.is_string() ? std::vector<std::string>{value.get<std::string>()}
                                                        : value.get<std::vector<std::string>>();
      for (size_t k = 0; k < list.size(); ++k)
        for (size_t p = 0; p < list[k].size(); ++p)
          program(std::string(field) + "_char(" + (value.is_string() ? "" : std::to_string(k) + ",") +
                  std::to_string(p) + ",\"" + list[k][p] + "\").");
    }
"""

ISOLATION_PROBE = """import os, socket
probe = socket.socket(); probe.settimeout(0.5)
assert os.getuid() != 0, "container runs as root"
assert sorted(os.listdir("/input")) == ["model.cpp", "request.json"], "unexpected /input"
assert not os.path.exists("/dataset"), "dataset is visible to the candidate"
assert probe.connect_ex(("1.1.1.1", 443)) != 0, "network reachable"
try:
    open("/input/written", "w"); raise AssertionError("input is writable")
except OSError:
    pass
print("isolated")
"""

# ---------------------------------------------------------------------------
# Bug-class checks (readiness level 2).

# optimization_timeout: the reference is easy (minimise x, optimum n); the submission adds a soft
# pigeonhole to its objective, so clingo finds improving models fast but cannot prove the optimum within the
# budget (no placement without a shared hole exists, which is exponentially hard to refute). A correct runner
# emits nothing; a runner that leaks its unproven incumbent fails the check.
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
UNPROVABLE = PIGEONS + """1 { xv(X) : X = N..10 } 1 :- n(N).
x(X) :- xv(X).
#minimize { 1000*X,x : xv(X) ; 1,P1,P2 : inside(P1,H), inside(P2,H), P1 < P2 }.
#show x/1.
"""
# optimum_enumeration: a compound objective (a sum) with ten optimal solutions.
SUM_REFERENCE = """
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
SUM = """1 { xv(I,V) : V = 0..2 } 1 :- I = 0..3.
:- n(N), #sum { V,I : xv(I,V) } < N.
#minimize { V,I : xv(I,V) }.
x(I,V) :- xv(I,V).
#show x/2.
"""
# output_shapes: a three-level integer array and a Boolean matrix are carried; the 30000000002 scalar is beyond
# clingo's 32-bit integers, which wrap without a word, so the runner refuses it (CONTRACT.md documents the limit).
SHAPES_REFERENCE = """
# Data
n = 2
# End of data
import cpmpy as cp
import json
cube = cp.intvar(0, 10, shape=(2, 2, 2), name="cube")
grid = cp.boolvar(shape=(2, 2), name="grid")
model = cp.Model([cube[i, j, k] == i + j + k + n for i in range(2) for j in range(2) for k in range(2)],
                 [grid[i, j] == (i == j) for i in range(2) for j in range(2)])
model.solve()
solution = {"cube": cube.value().tolist(), "grid": grid.value().tolist()}
print(json.dumps(solution))
"""
SHAPES = """cube(I,J,K,I+J+K+N) :- I = 0..1, J = 0..1, K = 0..1, n(N).
grid(I,J,true) :- I = 0..1, J = 0..1, I == J.
grid(I,J,0) :- I = 0..1, J = 0..1, I != J.
#show cube/4.
#show grid/3.
"""
WIDE_REFERENCE = SHAPES_REFERENCE.replace(
    'model.solve()', 'big = cp.intvar(0, 40000000000, name="big")\nmodel += big == 30000000000 + n\nmodel.solve()').replace(
    '"grid": grid.value().tolist()}', '"grid": grid.value().tolist(), "big": int(big.value())}')
WIDE_LITERAL = SHAPES + "big(30000000002).\n#show big/1.\n"
# instance_shapes: ragged rows, rows of mixed types, an unused string field and name/note keys, on two
# instances with different shapes.
SHAPED_REFERENCE = """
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
SHAPED_INSTANCE = {"n": 3, "rows": [[4, 5, 6], [], [1]], "mixed": [[3, "c"]], "label": "it's \"second\"\\",
                   "name": "readiness", "note": "ragged rows, mixed rows, an unused string"}
SHAPED = """rowsum(S) :- S = #sum { V,I,J : rows(I,J,V) }.
total(T) :- n(N), rowsum(S), T = N + S.
key(K) :- K = #sum { V,I : mixed(I,0,V) }.
:- not label(_).
#show total/1.
#show key/1.
"""
# error_detail: clingo-dl rejects a constraint it cannot normalise; the evaluator must report execution_error
# with its own message, not a timeout or a bare exit code.
FAILING = "&diff { x - y } <= foo(1).\n" + GOOD
# stray_stdout: clingo itself is chatty here (an info for a #max over nothing, a warning for an undefined
# atom); the protocol stream must survive it.
CHATTY = GOOD + "late(N) :- N = #max { E : nothing(E) }.\n:- undefined_atom.\n"
# auxiliary_free_distinct: a free auxiliary choice must not repeat output solutions.
AUXILIARY = GOOD + "1 { spare(S) : S = 0..5 } 1.\n"
# large_model: 3000 Booleans in one sum, reported as an output.
LARGE_REFERENCE = """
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
LARGE = """{ on(I) } :- I = 0..2999.
count(C) :- C = #count { I : on(I) }.
:- count(C), n(N), C != N.
b(I,true) :- on(I).
b(I,false) :- I = 0..2999, not on(I).
#show count/1.
#show b/2.
"""



# ---------------------------------------------------------------------------
# From an ASP program to a C++ submission.

TEMPLATE = r"""#include "dcp.h"
#include <cctype>
#include <cstdio>
#include <iostream>

namespace {
std::string Lowered(std::string key) {
  size_t lead = key.find_first_not_of('_');
  if (lead != std::string::npos) key[lead] = static_cast<char>(std::tolower(static_cast<unsigned char>(key[lead])));
  return key;
}
// name(index, ..., value). for every leaf of an instance field
void Emit(std::string& out, const std::string& name, const json& value, const std::string& indices) {
  if (value.is_array()) {
    for (size_t k = 0; k < value.size(); ++k) Emit(out, name, value[k], indices + std::to_string(k) + ",");
  } else if (value.is_boolean()) {
    out += name + "(" + indices + (value.get<bool>() ? "true" : "false") + "). ";
  } else if (value.is_string()) {
    out += name + "(" + indices + value.dump() + "). ";
  } else if (value.is_number_integer()) {
    out += name + "(" + indices + std::to_string(value.get<long long>()) + "). ";
  }
}
}  // namespace

class M : public dcp::Model {
 public:
  explicit M(const json& instance) {
@@BODY@@
    std::string facts;
    for (const auto& item : instance.items()) Emit(facts, Lowered(item.key()), item.value(), "");
    program(facts);
    program(R"ASP(@@PROGRAM@@)ASP");
@@OBJECTIVE@@
@@OUTPUTS@@
  }
};
DCP_MODEL(M)
"""


def cpp(program, outputs, body="", spelled=False, readers=()):
    """The ASP `program` as a C++ submission declaring `outputs`. The objective is the one the program states: a
    fact `minimize_variable(V).` / `maximize_variable(V).` (taken out of the text) or a #minimize / #maximize."""
    objective = ""
    found = re.search(r"^(minimize|maximize)_variable\((.*)\)\.$", program, re.MULTILINE)
    if found:
        objective = f'{found.group(1)}_variable("{found.group(2)}");'
        program = program.replace(found.group(0), "")
    else:
        statement = re.search(r"#(minimize|maximize)", program)
        if statement:
            objective = f"{statement.group(1)}_cost();"
    lines = "\n    ".join(f'output("{name}");' for name in outputs)
    lines += "".join(f"\n    {reader}" for reader in readers)
    return (TEMPLATE.replace("@@BODY@@", (SPELLING if spelled else "") + body)
            .replace("@@PROGRAM@@", program).replace("@@OBJECTIVE@@", objective).replace("@@OUTPUTS@@", lines))

def isolation(temp):
    """Drive the image under the evaluator's container flags, without a submission."""
    staging = temp / "isolation"
    staging.mkdir()
    (staging / "model.cpp").write_text("// nothing\n", encoding="utf-8")
    (staging / "request.json").write_text("{}", encoding="utf-8")
    staging.chmod(0o755)
    for path in staging.iterdir():
        path.chmod(0o644)
    code, out, err = run_process([
        "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
        "--user=65534:65534", "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--pids-limit=128", "--log-driver=none", "--memory", "2048m", "--memory-swap", "2048m",
        "--cpus", "1", "--tmpfs", "/tmp:rw,exec,nosuid,size=536870912,mode=1777",
        "--mount", f"type=bind,source={staging},target=/input,readonly",
        "--workdir=/tmp", "--env=HOME=/tmp", "--entrypoint", "python",
        integration(SOLVER)["image"], "-c", ISOLATION_PROBE], 120)
    if code:
        print(err[-400:], file=sys.stderr)
    return code == 0 and "isolated" in out


XY = ["x", "y"]
# A reader returns the JSON itself, so a 64-bit number is an output although no 32-bit variable could hold it.
BIG_READER = 'int n = instance.at("n"); output("big", [n](const dcp::Solution&) { return json(30000000000LL + n); });'
CHATTER = 'std::cout << "chatter from the model\\n"; std::printf("and from printf\\n");'


def main():
    results = {}
    with tempfile.TemporaryDirectory(prefix="dcp_readiness_") as directory:
        temp = Path(directory)

        def candidate(name, source):
            path = temp / f"{name}.cpp"
            path.write_text(source, encoding="utf-8")
            return path

        def check(name, source, reference=REFERENCE, expected=None, **kwargs):
            result = evaluate(candidate(name, source), "readiness", SOLVER,
                              reference_source=reference, **kwargs)
            results[name] = result["accepted"] if expected is None else (
                not result["accepted"] and result["reason"] in expected)
            return result

        check("satisfaction", cpp(GOOD, XY))
        check("changed_instances", cpp(GOOD, XY), instances=[{"n": 3, "optimize": False}], instance_count=2)
        check("enumeration", cpp(GOOD, XY), solution_limit=3)
        # x+y==2 has exactly three solutions, so asking for more must come back as exhaustion.
        exhausted = check("exhausted_enumeration", cpp(GOOD, XY), solution_limit=5)
        results["exhausted_enumeration"] = (
            results["exhausted_enumeration"]
            and exhausted["instances"][0]["solutions_received"] == 3
            and exhausted["instances"][0]["runner_status"]["status"] == "complete")
        check("minimization", cpp(OPTIMAL.replace("DIRECTION", "minimize"), XY), reference=OPTIMIZING)
        check("maximization", cpp(OPTIMAL.replace("DIRECTION", "maximize"), XY), reference=MAXIMIZING)
        # Each strictly better model of the optimisation is an incumbent, ending at the optimum; a #maximize
        # cost is the negated sum, so the maximising run must report the sum itself.
        results["incumbents"] = improving_incumbents(
            check("incumbents", cpp(OPTIMAL.replace("DIRECTION", "minimize"), XY), reference=OPTIMIZING))
        results["incumbents_maximize"] = improving_incumbents(
            check("incumbents_maximize", cpp(OPTIMAL.replace("DIRECTION", "maximize"), XY), reference=MAXIMIZING),
            minimize=False)
        # Acceptance implies every reported objective (solutions and incumbents) equalled the reference's optimum.
        results["objective_values"] = (
            check("objective_values", cpp(CONSTANT_MAX, XY), reference=CONSTANT_MAXIMIZING, solution_limit=3)["accepted"]
            and check("objective_values", cpp(NEGATIVE_MIN, XY), reference=NEGATIVE_MINIMIZING,
                      solution_limit=3)["accepted"])
        check("malformed_output", cpp(MALFORMED, XY), expected={"execution_error", "invalid_output"})
        check("empty_output", cpp(UNSATISFIABLE, XY), expected={"no_solution"})
        check("timeout_cleanup", cpp(SLOW, XY), expected={"execution_timeout"}, execution_timeout=3)
        check("compilation_error", "this is not C++\n", expected={"compilation_error"})
        check("underscore_field", cpp(UNDERSCORED, XY), reference=UNDERSCORED_REFERENCE,
              instances=[{"_N": 3}], instance_count=2)
        check("string_characters", cpp(STRINGS, ["letters", "last"], spelled=True), reference=STRINGS_REFERENCE,
              instances=[{"alphabet": "ZYX", "words": ["XY", "Z", "YYZX"]}], instance_count=2)
        results["isolation"] = isolation(temp)

        # Difference logic: outputs carried by variables, and an objective that is a variable.
        check("dl_minimization", cpp(DL_MIN, XY), reference=DL_REFERENCE, solution_limit=3)
        check("dl_maximization", cpp(DL_MAX, XY), reference=DL_MAXIMIZING, solution_limit=5)
        result = check("dl_exhausted_enumeration", cpp(DL_MIN, XY), reference=DL_REFERENCE, solution_limit=9)
        results["dl_exhausted_enumeration"] = (
            results["dl_exhausted_enumeration"]
            and result["instances"][0]["solutions_received"] == 3
            and result["instances"][0]["runner_status"]["status"] == "complete")
        results["dl_incumbents"] = improving_incumbents(
            check("dl_incumbents", cpp(DL_STEP, XY), reference=DL_STEP_REFERENCE))
        results["dl_objective_values"] = (
            check("dl_objective_values", cpp(DL_CONSTANT, XY), reference=DL_CONSTANT_MAXIMIZING,
                  solution_limit=3)["accepted"]
            and check("dl_objective_values", cpp(DL_NEGATIVE, XY), reference=DL_NEGATIVE_MINIMIZING,
                      solution_limit=3)["accepted"])
        # The only output is the optimum: asking for two solutions must end at once with one and `complete`.
        result = check("dl_objective_only_output", cpp(DL_MIN, ["y"]), reference=DL_ONLY_Y, solution_limit=2)
        results["dl_objective_only_output"] = (
            result["accepted"] and result["instances"][0]["solutions_received"] == 1
            and result["instances"][0]["runner_status"]["status"] == "complete")
        check("dl_schedule", cpp(SCHEDULE, ["start", "makespan"]), reference=SCHEDULE_REFERENCE,
              instances=[{"durations": [5, 1, 2]}], instance_count=2, solution_limit=2)

        # Bug-class checks (readiness level 2).
        result = evaluate(candidate("optimization_timeout", cpp(UNPROVABLE, ["x"])), "readiness", SOLVER,
                          reference_source=EASY_MIN, execution_timeout=3)
        results["optimization_timeout"] = (result["reason"] == "execution_timeout"
                                           and all(item.get("solutions_received", 0) == 0
                                                   for item in result["instances"]))
        check("minimization_step_one", cpp(DL_STEP, XY), reference=DL_STEP_REFERENCE)
        result = check("optimum_enumeration", cpp(SUM, ["x"]), reference=SUM_REFERENCE, solution_limit=3)
        results["optimum_enumeration"] = result["accepted"] and result["solutions_checked"] == 3
        # A 64-bit output through a reader is accepted; a 32-bit-overflowing literal in the program is refused.
        shapes = check("output_shapes", cpp(SHAPES, ["cube", "grid"], readers=[BIG_READER]), reference=WIDE_REFERENCE)
        wide = evaluate(candidate("output_shapes_literal", cpp(WIDE_LITERAL, ["cube", "grid", "big"])), "readiness",
                        SOLVER, reference_source=WIDE_REFERENCE)
        results["output_shapes"] = (shapes["accepted"] and wide["reason"] == "execution_error"
                                    and "32 bits" in json.dumps(wide))
        check("instance_shapes", cpp(SHAPED, ["total", "key"]), reference=SHAPED_REFERENCE,
              instances=[SHAPED_INSTANCE], instance_count=2)
        result = evaluate(candidate("error_detail", cpp(FAILING, XY)), "readiness", SOLVER, reference_source=REFERENCE)
        results["error_detail"] = (result["reason"] == "execution_error"
                                   and "difference constraint" in json.dumps(result))
        check("stray_stdout", cpp(CHATTY, XY, body=CHATTER))
        result = check("auxiliary_free_distinct", cpp(AUXILIARY, XY), solution_limit=3)
        results["auxiliary_free_distinct"] = result["accepted"] and result["solutions_checked"] == 3
        check("large_model", cpp(LARGE, ["count", "b"]), reference=LARGE_REFERENCE, execution_timeout=120,
              reference_timeout=120)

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
