fn build(inst: &Instance, model: &mut Model) -> Outputs {
    let n = inst.int("n");
    let x = model.new_variable(0, n);
    let y = model.new_variable(0, n);
    let mut out = Outputs::new();
    out.put("x", x);
    out.put("y", y);
    if inst.flag("optimize") {
        model.enforce(geq(LinSum::zero() + x + y, n));
        let total = model.new_variable(0, 2 * n);
        model.enforce(eq(total, LinSum::zero() + x + y));
        out.minimize(total);
    } else {
        model.enforce(eq(LinSum::zero() + x + y, n));
    }
    out
}
