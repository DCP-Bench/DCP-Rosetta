include "globals.mzn";
% 8 queens: q[r] is the column of the queen in row r.
int: n = 8;
array[1..n] of var 1..n: q;
constraint all_different(q);
constraint all_different([q[r] + r | r in 1..n]);
constraint all_different([q[r] - r | r in 1..n]);
solve satisfy;
