# parasol_minizinc: how this integration realises the submission contract

Read [the submission contract](../../CONTRACT.md) first; this file only says how a MiniZinc model run on
Parasol-e expresses it. Runner: [run.py](run.py), which reshapes the instance and then drives
`minizinc --solver org.psp.parasol` through `main("minizinc")` in [runner/runtime.py](../../../runner/runtime.py).
The submission is the same kind of file as for `minizinc_gecode` (see [its contract](../../minizinc/minizinc/CONTRACT.md)),
and a model written for one runs on the other unchanged; the differences are below.

## Submission file

One MiniZinc file, `model.mzn`. It may use the MiniZinc standard library (`include "globals.mzn";` and the
like); no other file of yours is staged, so it cannot `include` one.

## Entrypoint

There is no function: the runner loads the whole file as a MiniZinc model, binds the instance as data, and
reads three items from it:

- one parameter declaration per instance field it uses, with no value assigned
  (`int: n;`, `array[int] of int: demand;`);
- one solve item: `solve satisfy;`, or `solve minimize objective;` / `solve maximize objective;`
  (see [Objective](#objective));
- one `output` item (see [Outputs](#outputs)).

## Instance

Every JSON field is assigned as MiniZinc data under its own name, through a JSON data
file given to MiniZinc. A field the model does not declare
is ignored; a declared parameter the instance lacks is a MiniZinc error. Integers bind to
`int`, Booleans to `bool`, strings to `string`, floats to `float`. Every array is indexed
from **1**: declare `array[int] of ...`, `array[int,int] of ...` (or use
`index_set`/`index_set_1of2`), never `0..n-1`. Fields MiniZinc cannot take as they are
are reshaped by `run.py`:

1. **Accepted as is** (a scalar, or a rectangular array of one scalar type): bound
   unchanged. If it is a nonempty list of lists, `<field>_len` (each row's length,
   `array[int] of int`) is also bound, unless an instance field already has that name.
2. **Ragged list of rows** whose items share one shape and one scalar type: `<field>` is
   bound padded to the longest row with `0`, `false`, `0.0` or `""`, plus `<field>_len`.
   Rows of equal-shape arrays gain one dimension (`[[[0,3],[1,2]],[[1,4]]]` binds as
   `array[int,int,int]`, padded with `[0,0]`). Padding can equal a real value, so read
   row `i` only up to `<field>_len[i]`.
3. **Equal-length rows whose columns differ in type** (strings beside numbers, scalars
   beside arrays): one array per column, `<field>_1`, `<field>_2`, ..., numbered from 1;
   `<field>` itself is **not** bound. Each column then binds by rule 1 or 2 (not split
   again). `[["Epic",1,30],["Chain 1",1,6]]` gives `movies_1` (strings), `movies_2`,
   `movies_3` (ints).
4. Anything else ragged or mixed, or a generated name that clashes with an instance field
   or another generated name, is refused: status `error` naming the field, before the
   model runs.

Declare `<field>_len` whenever a field is ragged in any instance of the problem: rule 1
binds it for an instance whose rows happen to be equal, so the same model runs on both.
Iterate a padded field row by row up to its length, never over the padded width:

```minizinc
array[int,int] of int: rules;
array[int] of int: rules_len;
constraint forall(i in index_set_1of2(rules), j in 1..rules_len[i])(x[rules[i,j]] > 0);
```

## Outputs

The `output` item must print **exactly one JSON object**, keyed by the declared output names, as for
`minizinc_gecode`: the runner parses the printed text with a strict JSON parser (duplicate keys and non-finite
numbers are rejected), so any other text in the output item fails the run. `show(x)` of an `int` or `bool`
prints valid JSON; for a one-dimensional array `show` prints `[1, 2, 3]`; for arrays of two or more dimensions
use `showJSON(g)`, which nests (`show(g)` flattens it).

Parasol itself never runs the `output` item: it prints the assignments of the model's variables. The runner
hands the proven solution back to MiniZinc as data and has MiniZinc print the `output` item over it, with
Gecode, or with CP-SAT when the model's integers outgrow Gecode's 32 bits. Variables the model declares
with a defining expression (`var int: t = ...;`) need no special treatment, since MiniZinc recomputes them.
If MiniZinc refuses the portfolio's solution the run is `error` (`MiniZinc did not accept Parasol's solution`).
Values beyond 32 bits are carried (tested with a value of 3·10^10).

## Objective

Declare an integer variable named exactly `objective`, tie it to the objective expression, and write the solve
item **alone on its own line, unannotated**, exactly as for `minizinc_gecode`:

```minizinc
var int: objective = sum(i in 1..n)(cost[i] * x[i]);
solve minimize objective;
```

The objective is the problem's own value: do not scale, offset or negate it. The runner reports the value
Parasol prints as `_objective`, which is the value of the solve item's expression, direction and constant
included. The runner does not rewrite the solve item (there is no enumeration), so annotations on it are
allowed; they steer only the portfolio members that honour them.

## Solving

- Parasol-e is the portfolio of its upstream `challenge-eligible` release: the `svc-ek1` selector, the static
  schedule `ek1.csv` (CP-SAT, Dexter, Pumpkin, Choco, Gurobi, Picat and Yuck, one core each), no bound sharing,
  CP-SAT as backup. The runner passes only `-p`, the cores it finds: the lower of the container's affinity
  and its CPU quota (`--cpus`). The portfolio is designed for 8; evaluate with `--cpus 8` to compare with
  its Challenge results. With the default of 1 CPU its seven solvers share one core.
- The runner first asks MiniZinc alone for the model's interface (`minizinc --model-interface-only`): a model
  or data error is reported then, as `error` with MiniZinc's own message, and the objective's direction is
  read from it.
- A satisfaction model returns Parasol's first solution. An optimisation reports each improving solution of
  the portfolio as an `incumbent` record (strictly better each time) and returns the final solution only
  once a solver has proven the optimum (`==========`); no solution record is sent before. `UNSATISFIABLE` is
  `unsat`. Parasol ending without a verdict (a failed model, every solver crashing) is `error` with the last
  lines of its stderr.
- **No enumeration**: Parasol cannot list solutions, so the integration declares `"enumeration": false` and
  a request for more than one solution is `unsupported_capability`.
- The time budget is `execution_timeout` from the start of the run. Parasol has no time limit of its own;
  a timer around the whole run ends its process group (Parasol and every solver it started) and the result
  is `timeout`, with no solution if the optimum was not proven.

## Compilation

No separate step: every solver of the portfolio gets its own flattening inside the execution budget.
`compilation_timeout` does not apply.

## Environment

Image `dcp-eval/parasol_minizinc:v1`, built on upstream's `parasol-challenge-eligible:1.6.1` (Parasol 1.6.1,
MiniZinc 2.9.7, OR-Tools CP-SAT 9.15, Gurobi 13 library, Picat 3.9.4, Yuck, Pumpkin 0.2.2, Dexter, Choco 6.0.1,
Gecode 6.3.0, Chuffed, HiGHS and SCIP, Python 3.13 for the runner), pinned by digest. `minizinc` and `parasol`
are in `/usr/local/bin`; the working directory is `/app`, where Parasol finds its static schedules. The
evaluator runs the container with no network, a read-only root file system, user 65534, `HOME=/tmp`, a 512 MiB
writable `/tmp` and `/input` read-only, 2 GiB of memory by default (all seven solvers share it, so memory-hungry
models can end as `memory_limit`).

Gurobi is one member of the portfolio and the image's only licensed part. The evaluator binds a Gurobi
licence (a token-server client file at `/run/licence/gurobi.lic`, `GRB_LICENSE_FILE` set) when the machine has
one configured. Without it that member prints `No Gurobi license found` and the other six solvers run on, so
results then come from the portfolio minus Gurobi, and carry `licence: size-limited`.

## Traps

- **The `output` item is not what Parasol prints.** Any model written for `minizinc_gecode` works; the
  output item is evaluated by MiniZinc on the final solution, not by the solvers that found it.
- **Several members and little CPU**: the schedule starts seven solvers, so on one core each runs slowly and a
  hard instance may time out where eight cores would solve it.
- **Unproven optima are never reported** (`timeout`), however good the incumbents.

## Skeleton

The frame of a submission, the same as for [minizinc_gecode](../../minizinc/minizinc/CONTRACT.md#skeleton);
the model goes where the comment says. A complete submission is the pilot fixture
[tests/fixtures/model.mzn](../../../tests/fixtures/model.mzn).

```minizinc
% <problem>: <what the problem is>.
int: n;                              % <what the field holds>
array[1..n] of var 1..n: x;          % <the declared output>

% ... the model: constraints, and for an optimisation the objective's expression

var int: objective = <the problem's objective>;  % an optimisation only
solve minimize objective;            % or maximize; a satisfaction problem: solve satisfy;
output ["{\"x\": ", showJSON(x), "}"];  % one JSON object, every declared output
```
