"""Satisfy: pay exactly 50 with 3, 5 and 7 coins, using at most 10 coins."""
import optalcp as cp

model = cp.Model()
coins = {value: model.int_var(0, 10, name=f"c{value}") for value in (3, 5, 7)}
model.enforce(coins[3] * 3 + coins[5] * 5 + coins[7] * 7 == 50)
model.enforce(coins[3] + coins[5] + coins[7] <= 10)
# No objective: OptalCP treats this as a satisfaction problem.
result = model.solve({"timeLimit": 30, "nbWorkers": 1, "searchType": "FDS", "printLog": False})

if result.solution is None:
    # Without a solution, proof says whether none exists or the time ran out.
    print("No solution" if result.proof else "No answer within the time limit")
else:
    counts = {value: result.solution.get_value(coin) for value, coin in coins.items()}
    print("Coins:", counts)
    print("Total value:", sum(value * count for value, count in counts.items()))
