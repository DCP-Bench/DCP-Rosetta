use aries_solver::prelude::*;

/// Colour a 5-cycle with a chord so that neighbours differ, using as few colours as possible.
fn main() {
    let edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0), (0, 2)];
    let n = 5;

    let mut model = Model::new();
    // colour[v] is the colour of vertex v, numbered from 0
    let colour: Vec<Var> = (0..n).map(|_| model.new_variable(0, n as IntCst - 1)).collect();
    for &(u, v) in &edges {
        model.enforce(neq(colour[u], colour[v]));
    }
    // top is the largest colour used, so the number of colours is top + 1
    let top = model.new_variable(0, n as IntCst - 1);
    model.enforce(eq_max(top, colour.iter().copied()));

    let mut solver = Solver::new(model);
    match solver.minimize(top + 1, SearchLimit::None) {
        Ok(Some((colours, solution))) => {
            println!("Colours: {colours}");
            let assignment: Vec<IntCst> = colour.iter().map(|&c| solution.eval(c).unwrap()).collect();
            println!("assignment: {assignment:?}");
        }
        Ok(None) => println!("infeasible"),
        Err(_) => println!("limit reached"),
    }
}
