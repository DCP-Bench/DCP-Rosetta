# circling_squares: a hermax (Python) model from DCP Rosetta.
#   https://dcp-bench.github.io/DCP-Rosetta/problems/circling_squares.html
# Run it (after `pip install hermax`) with:
#   python circling_squares.py

from hermax.model import Model


def create_model(instance):
    """Circling the squares (Dudeney): place ten different whole numbers A, B, C, D, E, F, G, H, I, K
    round a circle so that the squares of any two adjacent numbers add up to the squares of the two
    numbers diametrically opposite them. A = 16, B = 2, F = 8 and G = 14 are given; find the other six.
    Fractions are not allowed and no number needs more than two figures, so every number is 1..99."""
    # The puzzle is fixed by its statement, so the instance carries no data (its field list is empty).
    # The squares around the circle, in order; the opposite of square p is square p + 5.
    circle = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "K"]
    # The four numbers the statement places as examples.
    given = {"A": 16, "B": 2, "F": 8, "G": 14}

    m = Model()

    # x[name] is the number placed in that square: a given square is fixed, the others are 1..99
    x = {name: m.int(name, given[name], given[name]) if name in given else m.int(name, 1, 99)
         for name in circle}

    # Every square holds a different number.
    m &= m.vector([x[name] for name in circle]).all_different()

    # square[name] is the square of the number in that square (`x * x` is not allowed between two
    # variables, `m.product` gives an integer equal to it).
    square = {name: m.product(x[name], x[name]) for name in circle}

    # Circle constraint, one per pair of adjacent squares: the sum of the squares of the two adjacent
    # numbers equals the sum of the squares of the two numbers opposite them. The five equations are
    # A,B against F,G; B,C against G,H; C,D against H,I; D,E against I,K; E,F against K,A.
    for p in range(5):
        a, b = circle[p], circle[(p + 1) % 10]
        c, d = circle[(p + 5) % 10], circle[(p + 6) % 10]
        m &= (square[a] + square[b] == square[c] + square[d])

    # Satisfaction problem: no objective.
    return m, {name: x[name] for name in circle}


if __name__ == "__main__":
    model, outputs = create_model({})
    result = model.solve()

    if result.ok:  # optimum, sat, or a best solution found before a time limit
        for name, output in outputs.items():
            print(name, "=", result[output])
    else:
        print("No solution:", result.status)
