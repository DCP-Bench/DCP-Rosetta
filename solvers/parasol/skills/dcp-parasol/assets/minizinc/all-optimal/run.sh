#!/bin/sh
# Parasol cannot enumerate. All optimal solutions take two steps: the portfolio proves the optimum, then
# MiniZinc's own default solver lists every solution of the model pinned at it.
set -e
best=$(minizinc --solver org.psp.parasol -p 4 model.mzn | sed -n 's/^_objective = \(.*\);$/\1/p' | tail -1)
echo "optimum: $best"
sed "s/^solve .*/constraint objective = $best;\nsolve satisfy;/" model.mzn > pinned.mzn
minizinc --solver gecode -a pinned.mzn | tee all.txt
echo "optimal solutions: $(grep -c '^pick' all.txt)"
