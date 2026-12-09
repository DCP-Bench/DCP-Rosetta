use aries_solver::prelude::*;

/// Every way to make 10 from coins of 1, 2 and 5, counting each kind of coin.
fn main() {
    let mut model = Model::new();
    // count[i] is how many coins of value values[i] are used
    let values = [1, 2, 5];
    let count: Vec<Var> = values.iter().map(|_| model.new_variable(0, 10)).collect();

    // the coins add up to 10
    let total: LinSum = values.iter().zip(&count).map(|(&value, &n)| n * value).sum();
    model.enforce(total.eq(10));

    // `enumerate` blocks each assignment of the listed variables, so list exactly the ones you report
    let mut solver = Solver::new(model);
    let solutions = solver.enumerate(&count, SearchLimit::None).expect("no search limit, never interrupted");
    for s in &solutions {
        println!("1x{} 2x{} 5x{}", s[0], s[1], s[2]);
    }
    println!("total solutions: {}", solutions.len());
}
