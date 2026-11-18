use aries_solver::prelude::*;

/// Two whole numbers in 0..=5 that add up to 11 do not exist.
fn main() {
    let mut model = Model::new();
    let x = model.new_variable(0, 5);
    let y = model.new_variable(0, 5);
    model.enforce(eq(LinSum::zero() + x + y, 11));

    let mut solver = Solver::new(model);
    match solver.solve(SearchLimit::None) {
        Ok(Some(solution)) => println!("x = {}, y = {}", solution.eval(x).unwrap(), solution.eval(y).unwrap()),
        Ok(None) => println!("no solution"), // proven infeasible
        Err(_) => println!("limit reached"),  // only possible with a SearchLimit
    }
}
