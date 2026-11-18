use aries_solver::prelude::*;

/// Three tasks of lengths 3, 2 and 2 share one machine; task 0 must finish before task 2 starts. Minimise the makespan.
fn main() {
    let durations = [3, 2, 2];
    let mut model = Model::new();
    // start[i] is when task i starts; every task fits in 0..=20
    let start: Vec<Var> = durations.iter().map(|_| model.new_variable(0, 20)).collect();
    // an interval bundles a start variable with a fixed duration, and has an `end`
    let tasks: Vec<Interval> = start.iter().zip(durations).map(|(&s, d)| Interval::new_fixed_duration(s, d)).collect();
    // one machine: no two tasks run at the same time
    model.enforce(no_overlap(tasks.clone()));
    // precedence: task 0 ends before task 2 starts
    model.enforce(leq(tasks[0].end, tasks[2].start));
    // makespan is the largest end time
    let makespan = model.new_variable(0, 20);
    model.enforce(eq_max(makespan, tasks.iter().map(|t| t.end)));

    let mut solver = Solver::new(model);
    match solver.minimize(makespan, SearchLimit::None) {
        Ok(Some((best, solution))) => {
            println!("Makespan: {best}");
            for (i, &s) in start.iter().enumerate() {
                println!("task {i} starts at {}", solution.eval(s).unwrap());
            }
        }
        Ok(None) => println!("infeasible"),
        Err(_) => println!("limit reached"),
    }
}
