% Three variables that must differ, over two values: no solution exists.
array[1..3] of var 1..2: x;
constraint forall(i, j in 1..3 where i < j)(x[i] != x[j]);
solve satisfy;
