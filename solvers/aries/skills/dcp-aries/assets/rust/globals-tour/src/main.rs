use std::sync::Arc;

use aries_solver::lang::constraints::{Cumulative, Element, Pulse, Table};
use aries_solver::prelude::*;

/// One small model that uses the global constraints and the reified forms, each checked by an assert.
fn main() {
    let mut model = Model::new();

    // element: result = array[index], with a 0-based index. Each option is (selector literal, value)
    let array = [10, 20, 30, 40];
    let index = model.new_variable(0, 3);
    let result = model.new_variable(0, 50);
    let mut element = Element::new();
    for (i, &value) in array.iter().enumerate() {
        element.add_option(model.reify(eq(index, i as IntCst)), value);
    }
    element.enforce_eq(LinTerm::from(result), &mut model);
    model.enforce(eq(result, 30));

    // table: (x, y) must be one of the listed rows
    let (x, y) = (model.new_variable(0, 5), model.new_variable(0, 5));
    let mut table = Table::new(2);
    table.push_line(&[1, 4]);
    table.push_line(&[2, 5]);
    table.push_line(&[3, 3]);
    model.enforce(in_table([x, y], Arc::new(table)));
    model.enforce(gt(x, 1));
    model.enforce(lt(y, 5));

    // product, minimum, allowed values
    let (a, b, product) = (model.new_variable(2, 4), model.new_variable(3, 5), model.new_variable(0, 100));
    model.enforce(eq_mul(product, a, b));
    model.enforce(eq(product, 12));
    let smallest = model.new_variable(0, 5);
    model.enforce(eq_min(smallest, [a, b]));
    let odd = model.new_variable(0, 9);
    model.enforce(has_value_in(odd, [1, 3, 5, 7, 9]));
    model.enforce(gt(odd, 5));

    // reification: `big` is true exactly when product >= 10; implies / or take literals; bool2int counts them
    let big = model.reify(geq(product, 10));
    let flag = model.new_variable(0, 1).geq(1);
    model.enforce(implies(big, flag));
    model.enforce(or([!flag, big]));
    let flags = [big, flag, model.reify(geq(a, 3))];
    let counted = flags.iter().fold(LinSum::zero(), |sum, &l| sum + bool2int(l, &mut model));
    let how_many = counted.reify([], &mut model);

    // cumulative: two tasks of length 2 and demand 2 on a resource of capacity 3 cannot overlap
    let (s1, s2) = (model.new_variable(0, 4), model.new_variable(0, 4));
    let pulse = |s: Var| Pulse { present: Lit::TRUE, start: s.into(), end: (s + 2).into(), consumption: 2 };
    model.enforce(Cumulative::new(3, vec![pulse(s1), pulse(s2)]));
    model.enforce(eq(s1, 0));

    let mut solver = Solver::new(model);
    let solution = solver.solve(SearchLimit::None).unwrap().expect("satisfiable");
    let value = |v: Var| solution.eval(v).unwrap();
    assert_eq!(value(index), 2);
    assert!(matches!((value(x), value(y)), (2, 5) | (3, 3)) && value(y) < 5);
    assert_eq!(value(product), 12);
    assert_eq!(value(smallest), value(a).min(value(b)));
    assert_eq!(value(odd) % 2, 1);
    assert_eq!(solution.eval(big), Some(true));
    assert!(solution.eval(how_many).unwrap() >= 2);
    assert!(value(s2) >= 2);
    println!("all checks passed");
}
