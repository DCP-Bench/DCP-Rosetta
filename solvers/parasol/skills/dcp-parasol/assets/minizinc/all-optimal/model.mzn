% Choose 2 of 4 tasks at the least total cost: several pairs tie at the optimum.
array[1..4] of int: cost = [2, 1, 1, 1];
array[1..4] of var bool: pick;
constraint sum(i in 1..4)(bool2int(pick[i])) = 2;
var int: objective = sum(i in 1..4)(cost[i] * bool2int(pick[i]));
solve minimize objective;
