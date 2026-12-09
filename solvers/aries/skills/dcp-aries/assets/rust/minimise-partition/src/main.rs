use aries_solver::prelude::*;

/// Split the numbers 3, 1, 4, 1, 5, 9, 2, 6 into two groups whose sums are as close as possible.
fn main() {
    let numbers = [3, 1, 4, 1, 5, 9, 2, 6];
    let total: IntCst = numbers.iter().sum();

    let mut model = Model::new();
    // in_a[i] is 1 when number i goes into group A, 0 for group B
    let in_a: Vec<Var> = numbers.iter().map(|_| model.new_variable(0, 1)).collect();
    let mut sum_a = LinSum::zero();
    for (&number, &var) in numbers.iter().zip(&in_a) {
        sum_a += var * number;
    }
    // gap = sum(A) - sum(B) = 2 * sum(A) - total
    let gap = model.new_variable(-total, total);
    model.enforce(eq(gap, sum_a * 2 - total));
    // difference = |gap|. There is no abs constraint: bound it below by gap and -gap, and minimising makes it tight
    let difference = model.new_variable(0, total);
    model.enforce(geq(difference, gap));
    model.enforce(geq(difference, -LinSum::from(LinTerm::from(gap))));

    let mut solver = Solver::new(model);
    match solver.minimize(difference, SearchLimit::None) {
        Ok(Some((best, solution))) => {
            println!("Difference: {best}");
            let group_a: Vec<IntCst> =
                numbers.iter().zip(&in_a).filter(|(_, v)| solution.eval(**v) == Some(1)).map(|(n, _)| *n).collect();
            println!("group A: {group_a:?}");
        }
        Ok(None) => println!("infeasible"),
        Err(_) => println!("limit reached"),
    }
}
