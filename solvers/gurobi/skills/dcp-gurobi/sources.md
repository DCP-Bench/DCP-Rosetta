# Sources for `gurobi`

## Documentation

- <https://docs.gurobi.com/projects/optimizer/en/current/reference/python.html>: the Python API reference
- <https://docs.gurobi.com/projects/optimizer/en/current/reference/parameters.html>: parameters
- <https://pypi.org/project/gurobipy/>: the package and its size-limited licence

## How the card was checked

The card was written to a fixed format and verified in a Linux container with gurobipy 13.0.3 on Python 3.12:

- signatures taken from the installed library (`dir()` and docstrings), not from memory;
- the minimal example run, printing the expected optimum;
- a scratch program using every listed API form run, and non-obvious semantics checked on tiny models by enumerating their solutions;
- each claim in *Efficient modelling* about what a construct becomes inside Gurobi checked against the installed library, and dropped when it could not be confirmed.

An earlier, longer version of this skill (worked examples, references, common issues) is in
release v2026.12.0 of the catalogue that publishes it.
