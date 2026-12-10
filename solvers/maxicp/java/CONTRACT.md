# maxicp_java: how this runner realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how MaxiCP in Java expresses it.
Runner: [run.py](run.py), which compiles the submission with `javac` and runs the driver
[java/dcp/Main.java](java/dcp/Main.java), which owns the search, the optimum proof, the enumeration and the
protocol. The helpers are [java/dcp/Model.java](java/dcp/Model.java) (the solver a submission builds into),
[java/dcp/Outputs.java](java/dcp/Outputs.java) and [java/dcp/Instance.java](java/dcp/Instance.java). A
standalone MaxiCP program has its own `main` and search; a submission has neither, and this file describes the
submission form only.

## Submission file

One Java file, `model.java`, staged as `Submission.java` (javac needs a public class in a file of its name).
It declares **`public class Submission`**, has no `main`, and imports what it uses: `org.maxicp.*` (the raw API:
`CPFactory`, `CPIntVar`, `CPBoolVar`, `CPIntervalVar`, the constraint factories), `dcp.Instance`, `dcp.Model`,
`dcp.Outputs`, and `com.google.gson.*` for raw JSON via `inst.raw`. The class path holds MaxiCP 0.0.3, Gson 2.11.0
and the driver, nothing else. A submission posts constraints; it does not create a search, read or write files,
or print to the protocol.

## Entrypoint

```java
public static void build(Instance inst, Model m, Outputs out)
```

The driver calls it once, by reflection, with a fresh `Model`. Anything thrown from it is an `execution_error`
with the message and the top of the stack, except an `InconsistencyException`, which means a constraint is
refuted at the root: the instance is then `unsat`.

`Model` is the driver's own class ([java/dcp/Model.java](java/dcp/Model.java)), not a MaxiCP one. It holds the
solver and registers the variables the search branches on:

- `m.cp()`: the `CPSolver`, for `CPFactory` constructors and `m.cp().post(...)`;
- `m.intVar(lo, hi)`, `m.intVarArray(n, lo, hi)`, `m.boolVar()`, `m.boolVarArray(n)`: decision variables,
  registered for branching (see [Solving](#solving));
- `m.minimize(x)` / `m.maximize(x)`: the objective (see [Objective](#objective)).

A variable made with `CPFactory` directly (`makeIntVar(m.cp(), lo, hi)`) is not registered: the search branches on
it only when it is an output. Make every decision variable through `m`.

## Instance

`inst` wraps the instance JSON; values reach the model unchanged, arrays 0-based as in the JSON:

- scalars: `getInt`, `getLong`, `getBool`, `getDouble`, `getString`;
- lists: `getIntArray`, `getLongArray`, `getBoolArray`, `getStringArray`;
- nested: `getIntMatrix` (rows may be ragged), `getInt3`;
- `has(key)`, and `raw(key)` for any other shape as a Gson `JsonElement`.

JSON Booleans read as 0/1 where an int is asked for. `getInt` refuses values outside the `int` range (use
`getLong`). Extra keys such as `name` and `note` are present and can be ignored.

## Outputs

`out.put("name", value)` once for each declared name, and no others. A value is a `CPIntVar` (a `CPBoolVar`
is written as 0 or 1), an `int`, `long` or `boolean` constant, or any nesting of Java arrays and `List`s of these
(`CPIntVar[]`, `CPIntVar[][][]`, `CPBoolVar[][]`, `List.of(...)`). A view is an output too. A number beyond the `int` range goes through `out.putDigits("name", CPIntVar[] digits, 10)`, most
significant digit first. A repeated name throws. Every output is fixed by the search, so every output is a
value of the solution.

Shapes follow each instance's own data. The driver calls `build` once per instance, so an output whose description
ties its length to the data (an array of length `n`, a matrix with `rows` rows) is built from `inst` with that
instance's size. The shapes given for a problem are those of its example instance only, so take the dimensions
from the description and check them against each instance.

## Objective

`m.minimize(x)` or `m.maximize(x)`, at most once, with `x` a `CPIntVar` (a view, an offset one included, is
fine). Absent: satisfaction. Do not bound it with a value known from elsewhere.

The driver optimises a fresh variable tied to the declared one by `eq` (`freshObjective` in
[java/dcp/Main.java](java/dcp/Main.java)), so an offset view as objective is safe.

State the problem's own objective, in the brief's direction. The driver reports the fresh variable's value,
which equals the declared objective's (MaxiCP optimises it in the declared direction, with no negated copy), as
the `objective` of every solution and of every `incumbent`.

## Solving

- **Branching:** the driver searches with `firstFailBinary` over every variable made with `m.intVar`,
  `m.intVarArray`, `m.boolVar`, `m.boolVarArray` (in registration order), then over every output, then over the
  declared objective and its fresh variable (`build` and `run` in [java/dcp/Main.java](java/dcp/Main.java)). A
  solution fixes all of them, so every posted constraint has been checked. One thread.
- **Variable order:** one `firstFailBinary` over that list (Main.java, `branching`) picks the unfixed variable
  with the smallest domain; equal sizes go to the earlier one in the list, that is, registration order
  (`minDomVariableSelector`, tested directly).
- **Optimisation:** `optimize` with the bound tightened at each improving solution. The last solution is the
  optimum only when the search is `completed`; a search stopped by the deadline is `timeout` ("Candidate optimum was not proven") with no
  `solution` record, but its best solution is repeated as a final `incumbent` with its objective and the
  declared outputs as `values` (also when the request did not ask for `incumbent_values`), checked as an
  improving solution and not accepted as an answer. A completed search with no solution is `unsat`. Otherwise the
  driver posts `objective == optimum` at the root and enumerates optima (below). Each improving solution is
  reported as an `incumbent` (objective, seconds since the model was built; the declared outputs as `values` when
  the request says `incumbent_values`).
- **Enumeration:** each solution is followed by a no-good on the declared output variables (constants excluded),
  so solutions are distinct on the outputs, and the search starts again from the root. Under the limit, the
  end of the search gives `complete` (or `unsat` with no solution at all). With no output variable, one
  solution is reported and the status is `complete`.
- **Time:** the budget counts from JVM start, and the driver searches until it is spent (at least 0.1 s) and then reports,
  so the status is its own. A deadline stop is `timeout`. `run.py` kills a JVM that outlives the budget by 15 s.
- **Protocol:** solutions are written after the search ends, in one batch, followed by one status.

## Compilation

`javac -encoding UTF-8 -nowarn` (heap 512 MB) against the class path above, within the compilation timeout.
Any javac error is `compilation_error`; the messages are on stderr.

## Environment

Image `dcp-eval/maxicp_java:v1`: `eclipse-temurin:21-jdk-noble` (digest pinned in the Dockerfile) plus Python
3.12 for the runner. Jars at `/opt/java/maxicp.jar` (MaxiCP 0.0.3 from Maven Central, sha256 `904df52a…90d6`,
MIT), `/opt/java/gson.jar` (Gson 2.11.0, sha256 `57928d6e…78b`) and `/opt/java/dcp.jar` (the driver). The JVM
runs with the serial collector, one processor, `-Xss256m` and a heap of the run's memory limit less 640 MB (the 256 MB stack and 384 MB for the rest of the JVM and the runner: `-Xmx5504m` at 6144 MB, `-Xmx1408m` at 2048 MB); an exhausted heap is an `execution_error`
with `OutOfMemoryError` in the detail. Inside the container: no network, a read-only filesystem except `/tmp`,
unprivileged, under the container's memory limit. No licence key or edition limits.

## Traps

- **Variables made with `CPFactory` directly are not branched on** (only outputs and the objective are). Use
  `m.intVar` and the other `Model` methods for every decision variable. Interval variables are not registered:
  make a task's `start` (and `end`, if it matters) an output.
- **Printing** is harmless: the driver points `System.out` at stderr and writes the protocol itself.
- **An exception in `build`**, such as `InvalidParameterException` from an empty domain, is `execution_error`
  with the Java message in `detail`.
- **Domains count against the heap** (sized from the memory limit, see Environment): a model over very large domains can exhaust it, an
  `execution_error` with `OutOfMemoryError` in the detail.

## Skeleton

The frame of a submission; the model goes where the comment says. A complete submission is the pilot fixture
[tests/fixtures/model_maxicp_java.java](../../../tests/fixtures/model_maxicp_java.java).

```java
import org.maxicp.cp.engine.core.CPIntVar;
import static org.maxicp.cp.CPFactory.*;
import dcp.Instance;
import dcp.Model;
import dcp.Outputs;

// <What the problem is.>
public class Submission {
  public static void build(Instance inst, Model m, Outputs out) {
    int n = inst.getInt("n");                // <what the field holds>
    CPIntVar[] x = m.intVarArray(n, 0, n - 1);  // <the declared output>

    // ... the model: constraints with m.cp().post(...), every decision variable made through m,
    // and for an optimisation m.minimize(objective) or m.maximize(objective)

    out.put("x", x);
  }
}
```

### From a standalone MaxiCP program to a submission

| Standalone program | Submission |
|---|---|
| `public static void main`, `CPSolver cp = makeSolver()` | `public static void build(Instance inst, Model m, Outputs out)`; the solver is `m.cp()` |
| data inline or read in `main` | data from `inst` |
| `makeIntVar(cp, lo, hi)`, `makeBoolVar(cp)`, `makeIntVarArray(cp, n, lo, hi)`, `makeBoolVarArray(cp, n)` | `m.intVar(lo, hi)`, `m.boolVar()`, `m.intVarArray(n, lo, hi)`, `m.boolVarArray(n)` (registered for branching) |
| `cp.post(c)` | `m.cp().post(c)` |
| `makeDfs(...)` and `search.optimize(cp.minimize(x))` / `cp.maximize(x)` | `m.minimize(x)` / `m.maximize(x)`; the driver searches |
| printing in `onSolution` | `out.put("name", v)` per declared output |

## Seed

The request may carry an optional integer `seed` (see [evaluation/README.md](../../../evaluation/README.md)). Not honoured. The driver owns the search (`Searches.firstFailBinary` over the model's decision variables, plain DFS or branch and bound), which is deterministic and has no random choice, and MaxiCP's search takes no seed, so the request's `seed` is ignored. A submission cannot change the search.
