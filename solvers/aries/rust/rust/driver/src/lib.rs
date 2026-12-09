//! Driver library for the DCP-Bench `aries_rust` integration.
//!
//! A submission is a single Rust file that is `include!`d into a binary crate
//! alongside this library. It defines
//!
//! ```ignore
//! fn build(inst: &Instance, model: &mut Model) -> Outputs
//! ```
//!
//! and nothing else is required of it. `run` reads the evaluator request from
//! stdin, calls `build`, solves, and writes the JSONL runner protocol to stdout:
//! zero or more `solution` records followed by exactly one `status` record.
//!
//! **This library wraps no part of the Aries modelling API.** The `Model` a
//! submission is handed is `aries_solver::prelude::Model` itself, and constraints are
//! posted with Aries's own constructors. What lives here is the harness with
//! no framework equivalent: reading instance fields out of JSON ([`Instance`]),
//! declaring which variables are the problem's outputs ([`Outputs`]), and the
//! runner protocol ([`run`]).
//!
//! Everything a submission needs is re-exported from [`prelude`], which the
//! generated binary glob-imports before the submission source.

pub use aries_solver;
pub use serde_json;

use std::collections::HashSet;
use std::io::Read;
use std::time::Duration;
use std::time::Instant;

use aries_solver::prelude::*;
use serde_json::Map;
use serde_json::Value;
use serde_json::json;

// ---------------------------------------------------------------------------
// Instance
// ---------------------------------------------------------------------------

/// The JSON instance the evaluator supplied, with typed accessors.
///
/// Every accessor panics with the offending key and the value it found rather
/// than substituting a default, so a mismatch between a model and the instance
/// schema shows up as a loud failure instead of a wrong answer.
pub struct Instance {
    root: Value,
}

fn as_i32(value: &Value, what: &str) -> i32 {
    let number = value
        .as_i64()
        .unwrap_or_else(|| panic!("instance field {what}: expected an integer, found {value}"));
    i32::try_from(number)
        .unwrap_or_else(|_| panic!("instance field {what}: {number} does not fit in i32"))
}

impl Instance {
    pub fn new(root: Value) -> Instance {
        Instance { root }
    }

    /// Whether the instance carries this field at all.
    pub fn has(&self, key: &str) -> bool {
        self.root.get(key).is_some()
    }

    /// The raw JSON value of a field.
    pub fn get(&self, key: &str) -> &Value {
        self.root
            .get(key)
            .unwrap_or_else(|| panic!("instance field {key}: missing; instance has {:?}", self.keys()))
    }

    /// Every field name present, sorted.
    pub fn keys(&self) -> Vec<String> {
        match &self.root {
            Value::Object(map) => {
                let mut names: Vec<String> = map.keys().cloned().collect();
                names.sort();
                names
            }
            _ => Vec::new(),
        }
    }

    /// A scalar integer field.
    pub fn int(&self, key: &str) -> i32 {
        as_i32(self.get(key), key)
    }

    /// A scalar integer field, or `fallback` when the instance omits it.
    pub fn int_or(&self, key: &str, fallback: i32) -> i32 {
        if self.has(key) { self.int(key) } else { fallback }
    }

    /// A scalar integer field as `usize`, for sizes and counts.
    pub fn size(&self, key: &str) -> usize {
        let value = self.int(key);
        usize::try_from(value)
            .unwrap_or_else(|_| panic!("instance field {key}: {value} is not a valid size"))
    }

    /// A scalar Boolean field.
    pub fn flag(&self, key: &str) -> bool {
        let value = self.get(key);
        value
            .as_bool()
            .unwrap_or_else(|| panic!("instance field {key}: expected a Boolean, found {value}"))
    }

    /// A one-dimensional integer array.
    pub fn ints(&self, key: &str) -> Vec<i32> {
        let value = self.get(key);
        let array = value
            .as_array()
            .unwrap_or_else(|| panic!("instance field {key}: expected an array, found {value}"));
        array
            .iter()
            .enumerate()
            .map(|(i, item)| as_i32(item, &format!("{key}[{i}]")))
            .collect()
    }

    /// A two-dimensional integer array, row-major and not required to be square.
    pub fn matrix(&self, key: &str) -> Vec<Vec<i32>> {
        let value = self.get(key);
        let rows = value
            .as_array()
            .unwrap_or_else(|| panic!("instance field {key}: expected an array of arrays, found {value}"));
        rows.iter()
            .enumerate()
            .map(|(r, row)| {
                let cells = row.as_array().unwrap_or_else(|| {
                    panic!("instance field {key}[{r}]: expected an array, found {row}")
                });
                cells
                    .iter()
                    .enumerate()
                    .map(|(cx, cell)| as_i32(cell, &format!("{key}[{r}][{cx}]")))
                    .collect()
            })
            .collect()
    }

    /// A three-dimensional integer array.
    pub fn cube(&self, key: &str) -> Vec<Vec<Vec<i32>>> {
        let value = self.get(key);
        let planes = value
            .as_array()
            .unwrap_or_else(|| panic!("instance field {key}: expected a 3-D array, found {value}"));
        planes
            .iter()
            .enumerate()
            .map(|(p, plane)| {
                let rows = plane.as_array().unwrap_or_else(|| {
                    panic!("instance field {key}[{p}]: expected an array, found {plane}")
                });
                rows.iter()
                    .enumerate()
                    .map(|(r, row)| {
                        let cells = row.as_array().unwrap_or_else(|| {
                            panic!("instance field {key}[{p}][{r}]: expected an array, found {row}")
                        });
                        cells
                            .iter()
                            .enumerate()
                            .map(|(cx, cell)| as_i32(cell, &format!("{key}[{p}][{r}][{cx}]")))
                            .collect()
                    })
                    .collect()
            })
            .collect()
    }

    /// A one-dimensional array of strings.
    pub fn strings(&self, key: &str) -> Vec<String> {
        let value = self.get(key);
        let array = value
            .as_array()
            .unwrap_or_else(|| panic!("instance field {key}: expected an array, found {value}"));
        array
            .iter()
            .enumerate()
            .map(|(i, item)| {
                item.as_str()
                    .unwrap_or_else(|| panic!("instance field {key}[{i}]: expected a string, found {item}"))
                    .to_string()
            })
            .collect()
    }

    /// A one-dimensional array of Booleans.
    pub fn flags(&self, key: &str) -> Vec<bool> {
        let value = self.get(key);
        let array = value
            .as_array()
            .unwrap_or_else(|| panic!("instance field {key}: expected an array, found {value}"));
        array
            .iter()
            .enumerate()
            .map(|(i, item)| {
                item.as_bool()
                    .unwrap_or_else(|| panic!("instance field {key}[{i}]: expected a Boolean, found {item}"))
            })
            .collect()
    }

    /// The length of an array field.
    pub fn len(&self, key: &str) -> usize {
        let value = self.get(key);
        value
            .as_array()
            .unwrap_or_else(|| panic!("instance field {key}: expected an array, found {value}"))
            .len()
    }
}

// ---------------------------------------------------------------------------
// Declared outputs
// ---------------------------------------------------------------------------

/// One declared output, or a nested array of them.
pub enum Node {
    Int(Var),
    Bool(Lit),
    /// A value the instance already fixes; emitted verbatim.
    ConstInt(i32),
    ConstBool(bool),
    List(Vec<Node>),
}

/// Anything a model can hand to [`Outputs::put`].
pub trait IntoNode {
    fn node(self) -> Node;
}

impl IntoNode for Var {
    fn node(self) -> Node {
        Node::Int(self)
    }
}

impl IntoNode for Lit {
    fn node(self) -> Node {
        Node::Bool(self)
    }
}

impl IntoNode for i32 {
    fn node(self) -> Node {
        Node::ConstInt(self)
    }
}

impl IntoNode for bool {
    fn node(self) -> Node {
        Node::ConstBool(self)
    }
}

impl IntoNode for Node {
    fn node(self) -> Node {
        self
    }
}

impl<T: IntoNode> IntoNode for Vec<T> {
    fn node(self) -> Node {
        Node::List(self.into_iter().map(IntoNode::node).collect())
    }
}

impl<T: IntoNode + Copy> IntoNode for &[T] {
    fn node(self) -> Node {
        Node::List(self.iter().map(|v| (*v).node()).collect())
    }
}

impl<T: IntoNode + Copy> IntoNode for &Vec<T> {
    fn node(self) -> Node {
        Node::List(self.iter().map(|v| (*v).node()).collect())
    }
}

/// Which way an objective is optimised.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Dir {
    Min,
    Max,
}

/// What a submission returns: the declared outputs, and an optional objective.
pub struct Outputs {
    outputs: Vec<(String, Node)>,
    objective: Option<(Dir, LinTerm)>,
}

impl Default for Outputs {
    fn default() -> Outputs {
        Outputs::new()
    }
}

/// The value of one output leaf in a solution: an integer, or a Boolean as 0/1. `None` for a constant leaf.
type Leaf = Option<i32>;

impl Outputs {
    pub fn new() -> Outputs {
        Outputs {
            outputs: Vec::new(),
            objective: None,
        }
    }

    /// Declare one output under the name the problem brief gives it.
    ///
    /// Panics on a repeated name; the brief never declares the same output twice.
    pub fn put(&mut self, name: &str, value: impl IntoNode) -> &mut Outputs {
        assert!(
            !self.outputs.iter().any(|(existing, _)| existing == name),
            "output {name} was declared twice"
        );
        self.outputs.push((name.to_string(), value.node()));
        self
    }

    /// Minimise this expression (a `Var`, or a linear term such as `x * 3`). The runner only reports success once
    /// Aries has *proven* the value optimal.
    pub fn minimize(&mut self, objective: impl Into<LinTerm>) -> &mut Outputs {
        self.objective = Some((Dir::Min, objective.into()));
        self
    }

    /// Maximise this expression, under the same proof requirement as [`Outputs::minimize`].
    pub fn maximize(&mut self, objective: impl Into<LinTerm>) -> &mut Outputs {
        self.objective = Some((Dir::Max, objective.into()));
        self
    }

    fn leaves(&self) -> Vec<&Node> {
        fn walk<'a>(node: &'a Node, out: &mut Vec<&'a Node>) {
            match node {
                Node::List(items) => items.iter().for_each(|item| walk(item, out)),
                leaf => out.push(leaf),
            }
        }
        let mut out = Vec::new();
        for (_, node) in &self.outputs {
            walk(node, &mut out);
        }
        out
    }

    fn value(node: &Node, solution: &Solution) -> Value {
        match node {
            Node::Int(v) => json!(
                solution
                    .eval(*v)
                    .unwrap_or_else(|| panic!("output variable {v:?} is absent from the solution"))
            ),
            Node::Bool(l) => json!(
                solution
                    .eval(*l)
                    .unwrap_or_else(|| panic!("output literal {l:?} is absent from the solution"))
            ),
            Node::ConstInt(v) => json!(v),
            Node::ConstBool(b) => json!(b),
            Node::List(items) => Value::Array(items.iter().map(|i| Self::value(i, solution)).collect()),
        }
    }

    fn render(&self, solution: &Solution) -> Value {
        let mut map = Map::new();
        for (name, node) in &self.outputs {
            let _ = map.insert(name.clone(), Self::value(node, solution));
        }
        Value::Object(map)
    }

    /// The values of the non-constant leaves, in order: what makes two solutions distinct to the evaluator.
    fn key(&self, solution: &Solution) -> Vec<Leaf> {
        self.leaves()
            .into_iter()
            .map(|leaf| match leaf {
                Node::Int(v) => solution.eval(*v),
                Node::Bool(l) => solution.eval(*l).map(i32::from),
                _ => None,
            })
            .collect()
    }

    /// A clause that rules out exactly the declared-output values of `solution`,
    /// so the next solve has to differ somewhere a declared output can see.
    ///
    /// Blocking on the declared outputs rather than on the full assignment is
    /// what makes consecutive solutions *distinct as the evaluator sees them*;
    /// two full assignments often agree on every declared output.
    fn blocking_clause(&self, solution: &Solution) -> Vec<Lit> {
        let mut clause = Vec::new();
        for leaf in self.leaves() {
            match leaf {
                Node::Int(v) => {
                    if let Some(value) = solution.eval(*v) {
                        clause.push(Lit::lt(*v, value));
                        clause.push(Lit::gt(*v, value));
                    }
                }
                Node::Bool(l) => match solution.eval(*l) {
                    Some(true) => clause.push(!*l),
                    Some(false) => clause.push(*l),
                    None => {}
                },
                _ => {}
            }
        }
        clause
    }
}

// ---------------------------------------------------------------------------
// Runner protocol
// ---------------------------------------------------------------------------

fn emit(record: Value) {
    println!("{record}");
}

/// An improving solution of the optimisation search (anytime evidence, not a result): its objective and the
/// seconds since the search started, flushed at once so a run cut off at its limit keeps it.
fn incumbent(objective: i32, search_start: Instant) {
    use std::io::Write;
    emit(json!({"type": "incumbent", "objective": objective, "seconds": search_start.elapsed().as_secs_f64()}));
    let _ = std::io::stdout().flush();
}

/// Nanoseconds the submission took to build the model (posting into the solver), for benchmarking.
static BUILD_NANOS: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
/// Nanoseconds from `run`'s start until the request was read, and when `run` started (benchmarking).
static READ_NANOS: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
static RUN_START: std::sync::OnceLock<Instant> = std::sync::OnceLock::new();

fn status(kind: &str, detail: &str, seconds: f64) {
    let build = BUILD_NANOS.load(std::sync::atomic::Ordering::Relaxed) as f64 / 1e9;
    let read = READ_NANOS.load(std::sync::atomic::Ordering::Relaxed) as f64 / 1e9;
    let main = RUN_START.get().map_or(0.0, |start| start.elapsed().as_secs_f64());
    emit(json!({"type": "status", "status": kind, "detail": detail, "solve_seconds": seconds, "build_seconds": build,
               "read_seconds": read, "main_seconds": main}));
}

struct Budget {
    started: Instant,
    total: f64,
}

impl Budget {
    /// The search limit: what is left of the budget, as an absolute deadline.
    fn limit(&self) -> SearchLimit {
        SearchLimit::Deadline(self.started + Duration::from_secs_f64(self.total.max(0.0)))
    }

    fn spent(&self) -> f64 {
        self.started.elapsed().as_secs_f64()
    }
}

/// Entry point the generated binary calls. Reads the request on stdin, solves,
/// and writes the runner protocol on stdout.
pub fn run(build: fn(&Instance, &mut Model) -> Outputs) {
    let started = *RUN_START.get_or_init(Instant::now);
    let mut input = String::new();
    std::io::stdin()
        .read_to_string(&mut input)
        .expect("could not read the request from stdin");
    let request: Value = serde_json::from_str(&input).expect("request was not valid JSON");

    let limit = request["solution_limit"].as_u64().unwrap_or(1) as usize;
    let budget = Budget {
        started: Instant::now(),
        total: request["execution_timeout"].as_f64().unwrap_or(60.0),
    };

    let instance = Instance::new(request["instance"].clone());
    let building = Instant::now();
    READ_NANOS.store(started.elapsed().as_nanos() as u64, std::sync::atomic::Ordering::Relaxed);
    let mut model = Some(Model::new());
    let outputs = build(&instance, model.as_mut().unwrap());
    BUILD_NANOS.store(building.elapsed().as_nanos() as u64, std::sync::atomic::Ordering::Relaxed);
    let search_start = Instant::now();

    if outputs.outputs.is_empty() {
        status("error", "the model declared no outputs", budget.spent());
        return;
    }
    if let Some(declared) = request["outputs"].as_array() {
        let wanted: Vec<&str> = declared.iter().filter_map(|v| v.as_str()).collect();
        let given: Vec<&str> = outputs.outputs.iter().map(|(name, _)| name.as_str()).collect();
        if !wanted.is_empty() && wanted.iter().any(|name| !given.contains(name)) {
            eprintln!("warning: the brief declares {wanted:?} but the model declared {given:?}");
        }
    }

    // An optimisation's solution records carry the objective's value on the solution: the problem's own value,
    // since Aries neither scales nor negates the objective the model declared (also when maximising).
    let record = |values: Value, objective: Option<i32>| match objective {
        Some(value) => json!({"type": "solution", "values": values, "objective": value}),
        None => json!({"type": "solution", "values": values}),
    };

    let mut emitted = 0usize;
    let mut seen: HashSet<Vec<Leaf>> = HashSet::new();

    // Optimisation first: establish and prove the optimum, then hold the
    // objective at that value so any further solutions are optimal too.
    let mut pinned = None;
    if let Some((direction, objective)) = outputs.objective {
        let mut solver = Solver::new(model.take().unwrap());
        let on_improvement = |value: IntCst, _: &Solution| incumbent(value, search_start);
        let outcome = match direction {
            Dir::Min => solver.minimize_with_callback(objective, on_improvement, budget.limit()),
            Dir::Max => solver.maximize_with_callback(objective, on_improvement, budget.limit()),
        };
        let (best, solution) = match outcome {
            Ok(Some(found)) => found,
            Ok(None) => {
                status("unsat", "", budget.spent());
                return;
            }
            // The search was cut off: a solution may have been found but was never proven optimal.
            // Reporting it would claim an optimum the solver did not establish.
            Err(_) => {
                status("timeout", "the optimum was not proven", budget.spent());
                return;
            }
        };
        emit(record(outputs.render(&solution), Some(best)));
        emitted = 1;
        if emitted >= limit {
            status("limit", "", budget.spent());
            return;
        }
        if outputs.blocking_clause(&solution).is_empty() {
            status("complete", "", budget.spent());
            return;
        }
        let _ = seen.insert(outputs.key(&solution));
        pinned = Some(best);
    }

    // The solver that proved the optimum holds assumptions on the objective, so enumeration starts from a freshly
    // built model with the objective pinned to the optimum. Building is deterministic, so the variables match.
    let (outputs, mut solver) = match (pinned, outputs.objective) {
        (Some(best), Some((_, _))) => {
            let mut fresh = Model::new();
            let again = build(&instance, &mut fresh);
            let (_, objective) = again.objective.expect("the model declared its objective only once");
            fresh.enforce(eq(objective, best));
            (again, Solver::new(fresh))
        }
        _ => (outputs, Solver::new(model.take().unwrap())),
    };
    let objective = outputs.objective.map(|(_, term)| term);

    loop {
        let found = match solver.solve(budget.limit()) {
            Ok(found) => found,
            Err(_) => {
                status("timeout", "", budget.spent());
                return;
            }
        };
        let Some(solution) = found else {
            // Exhausted: every remaining assignment repeats a declared output tuple already emitted.
            if emitted > 0 {
                status("complete", "", budget.spent());
            } else {
                status("unsat", "", budget.spent());
            }
            return;
        };
        let clause = outputs.blocking_clause(&solution);
        if seen.insert(outputs.key(&solution)) {
            let value = objective.map(|term| solution.eval(term).expect("the objective is absent from the solution"));
            emit(record(outputs.render(&solution), value));
            emitted += 1;
            if emitted >= limit {
                status("limit", "", budget.spent());
                return;
            }
        }
        if clause.is_empty() {
            status("complete", "", budget.spent());
            return;
        }
        solver.reset_search();
        solver.enforce(or(clause));
    }
}

/// Everything a submission needs, glob-imported for it by the generated binary.
pub mod prelude {
    pub use crate::Dir;
    pub use crate::Instance;
    pub use crate::IntoNode;
    pub use crate::Node;
    pub use crate::Outputs;
    pub use crate::aries_solver;
    pub use aries_solver::prelude::*;
    pub use serde_json::Value;
    pub use serde_json::json;
}
