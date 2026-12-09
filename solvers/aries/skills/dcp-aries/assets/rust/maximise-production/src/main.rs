use aries_solver::prelude::*;

/// Maximise the profit 3x + 2y of two products under two resource limits.
fn main() {
    let mut model = Model::new();
    // x, y: units made of each product
    let x = model.new_variable(0, 10);
    let y = model.new_variable(0, 10);
    // machine time: x + y <= 4, assembly time: x + 3y <= 6
    model.enforce((LinSum::zero() + x + y).leq(4));
    model.enforce((LinSum::zero() + x + y * 3).leq(6));
    // an objective must be a single variable (or a scaled one): `reify` turns the sum into one
    let profit = (LinSum::zero() + x * 3 + y * 2).reify([], &mut model);

    let mut solver = Solver::new(model);
    match solver.maximize(profit, SearchLimit::None) {
        Ok(Some((best, solution))) => {
            println!("Objective: {best}");
            println!("x = {}, y = {}", solution.eval(x).unwrap(), solution.eval(y).unwrap());
        }
        Ok(None) => println!("infeasible"),
        Err(_) => println!("limit reached, optimum not proven"),
    }
}
