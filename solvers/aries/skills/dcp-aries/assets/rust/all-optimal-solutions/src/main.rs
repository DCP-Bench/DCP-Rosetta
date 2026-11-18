use aries_solver::prelude::*;

/// A 0/1 knapsack with ties: items of weight 1..=5 whose value equals their weight, capacity 5.
/// First prove the optimum, then list every selection that reaches it.
fn problem(weights: &[IntCst], values: &[IntCst], capacity: IntCst) -> (Model, Vec<Var>, LinTerm) {
    let mut model = Model::new();
    // take[i] is 1 when item i is packed
    let take: Vec<Var> = weights.iter().map(|_| model.new_variable(0, 1)).collect();
    let (mut weight, mut value) = (LinSum::zero(), LinSum::zero());
    for i in 0..weights.len() {
        weight += take[i] * weights[i];
        value += take[i] * values[i];
    }
    model.enforce(weight.leq(capacity));
    let value = value.reify([], &mut model);
    (model, take, value)
}

fn main() {
    let (weights, values, capacity) = ([1, 2, 3, 4, 5], [1, 2, 3, 4, 5], 5);

    // 1. optimise; the solver is then unusable for further enumeration (it holds assumptions on the objective)
    let (model, _, value) = problem(&weights, &values, capacity);
    let (best, _) = Solver::new(model).maximize(value, SearchLimit::None).unwrap().expect("feasible");
    println!("Optimum: {best}");

    // 2. rebuild the model, pin the objective to the optimum, and enumerate over the decision variables
    let (mut model, take, value) = problem(&weights, &values, capacity);
    model.enforce(eq(value, best));
    let solutions = Solver::new(model).enumerate(&take, SearchLimit::None).unwrap();
    for s in &solutions {
        println!("take {s:?}");
    }
    println!("optimal solutions: {}", solutions.len());
}
