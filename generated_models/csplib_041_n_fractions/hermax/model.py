# csplib_041_n_fractions: a hermax (Python) model from DCP Rosetta.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/csplib_041_n_fractions.html
# Run it (after `pip install hermax`) with:
#   python csplib_041_n_fractions.py
from itertools import permutations

from hermax.model import Model


def create_model(instance):
    """Find nine distinct non-zero digits A, B, ..., I with A/BC + D/EF + G/HI = 1, where
    BC, EF and HI are the two-digit numbers 10*B + C, 10*E + F and 10*H + I. The statement
    gives all the data, so the instance is empty and is not read."""
    names = "ABCDEFGHI"

    # Choose the first seven digits. Clearing denominators determines HI exactly.
    rows = []
    for a, b, c, d, e, f, g in permutations(range(1, 10), 7):
        bc, ef = 10 * b + c, 10 * e + f
        denominator = bc * ef - a * ef - d * bc
        if denominator <= 0:
            continue
        hi, remainder = divmod(g * bc * ef, denominator)
        h, i = divmod(hi, 10)
        row = (a, b, c, d, e, f, g, h, i)
        if remainder == 0 and set(row) == set(range(1, 10)):
            rows.append(row)

    m = Model()

    # digits[k]: the digit (1..9) that the letter names[k] stands for
    digits = [m.int(name, 1, 9) for name in names]

    # (A, B, ..., I) is one of the allowed combinations, so the equation holds.
    m &= m.table(digits, allowed=rows)

    # No objective: the statement asks for the digits, not an optimum.
    return m, dict(zip(names, digits))


if __name__ == "__main__":
    model, outputs = create_model({})
    result = model.solve()

    if result.ok:  # optimum, sat, or a best solution found before a time limit
        for name, output in outputs.items():
            print(name, "=", result[output])
    else:
        print("No solution:", result.status)
