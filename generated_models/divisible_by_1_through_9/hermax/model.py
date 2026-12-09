# divisible_by_1_through_9: a hermax (Python) model from DCP Rosetta.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/divisible_by_1_through_9.html
# Run it (after `pip install hermax`) with:
#   python divisible_by_1_through_9.py

from hermax.model import Model


def create_model(instance):
    """Find a ten-digit number that uses each of the digits 0 to 9 exactly once, and where
    the number formed by its first n digits is divisible by n, for n = 1 to 10."""
    # The problem fixes the number of digits at ten; the instance carries no data.
    n_digits = 10

    m = Model()

    # digit[i] is the i-th digit of the number, counted from the left (digit[0] is the leading digit)
    digit = m.int_vector("digit", n_digits, 0, 9)

    # Each of the digits 0 to 9 is used exactly once.
    m &= digit.all_different()
    # The number has ten digits, so its leading digit must be nonzero. This is already enforced:
    # divisibility by 10 forces digit[9] == 0, and all_different then keeps 0 out of digit[0].

    for n in range(2, n_digits + 1):
        # Only digits with nonzero place weights modulo n affect the remainder.
        terms = [(pow(10, n - 1 - j, n), digit[j]) for j in range(n)]
        terms = [(weight, d) for weight, d in terms if weight]
        remainder = 0
        for k, (weight, d) in enumerate(terms):
            if k == len(terms) - 1:
                if k == 0:
                    m &= m.table([d], allowed= [(v,) for v in range(10) if weight * v % n == 0])
                else:
                    m &= m.table([remainder, d], allowed= [(r, v) for r in range(n) for v in range(10)
                                                 if (r + weight * v) % n == 0])
            else:
                next_remainder = m.int(f"remainder_{n}_{k}", 0, n - 1)
                if k == 0:
                    m &= m.table([d, next_remainder], allowed= [(v, weight * v % n) for v in range(10)])
                else:
                    m &= m.table([remainder, d, next_remainder], allowed=
                                 [(r, v, (r + weight * v) % n) for r in range(n) for v in range(10)])
                remainder = next_remainder

    # This is a satisfaction problem: no objective is posted.
    return m, {"digits": digit}


if __name__ == "__main__":
    model, outputs = create_model({})
    result = model.solve()

    if result.ok:  # optimum, sat, or a best solution found before a time limit
        for name, output in outputs.items():
            print(name, "=", result[output])
    else:
        print("No solution:", result.status)
