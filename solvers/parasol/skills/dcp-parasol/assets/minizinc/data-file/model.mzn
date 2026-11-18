% Assign each of n jobs to one of m machines to balance the load: minimise the busiest machine.
int: n;
int: m;
array[1..n] of int: duration;

array[1..n] of var 1..m: machine;
var int: busiest = max(k in 1..m)(sum(j in 1..n)(duration[j] * bool2int(machine[j] = k)));
solve minimize busiest;
