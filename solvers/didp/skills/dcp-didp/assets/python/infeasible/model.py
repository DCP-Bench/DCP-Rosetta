"""Infeasible: an even number of unit steps cannot sum to an odd target. Shows how
didppy reports a proven infeasible model."""
import didppy as dp

model = dp.Model()
position = model.add_int_var(target=0)
model.add_transition(dp.Transition(name="step two", cost=1 + dp.IntExpr.state_cost(),
                                   preconditions=[position < 7], effects=[(position, position + 2)]))
model.add_base_case([position == 7])
model.add_dual_bound(0)

solution = dp.CABS(model, quiet=True).search()
print("Infeasible:", solution.is_infeasible, "cost:", solution.cost)
