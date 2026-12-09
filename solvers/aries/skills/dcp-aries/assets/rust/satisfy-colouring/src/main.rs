use aries_solver::prelude::*;
use serde_json::Value;

/// Colour the vertices of a graph read from a JSON file with a given number of colours, neighbours differing.
fn main() {
    // the instance file is the first argument
    let path = std::env::args().nth(1).unwrap_or_else(|| "data.json".to_string());
    let data: Value = serde_json::from_str(&std::fs::read_to_string(path).expect("cannot read the instance")).unwrap();
    let colours = data["colours"].as_i64().unwrap() as IntCst;
    // edges[i] = [u, v]: the vertices are numbered from 0, and their number is taken from the edges
    let edges: Vec<(usize, usize)> = data["edges"]
        .as_array()
        .unwrap()
        .iter()
        .map(|e| (e[0].as_u64().unwrap() as usize, e[1].as_u64().unwrap() as usize))
        .collect();
    let n = edges.iter().map(|&(u, v)| u.max(v)).max().map_or(0, |m| m + 1);

    let mut model = Model::new();
    // colour[v] is the colour of vertex v, in 0..colours
    let colour: Vec<Var> = (0..n).map(|_| model.new_variable(0, colours - 1)).collect();
    for &(u, v) in &edges {
        model.enforce(neq(colour[u], colour[v]));
    }

    let mut solver = Solver::new(model);
    match solver.solve(SearchLimit::None) {
        Ok(Some(solution)) => {
            let assignment: Vec<IntCst> = colour.iter().map(|&c| solution.eval(c).unwrap()).collect();
            println!("coloured: {assignment:?}");
        }
        Ok(None) => println!("no colouring"),
        Err(_) => println!("limit reached"),
    }
}
