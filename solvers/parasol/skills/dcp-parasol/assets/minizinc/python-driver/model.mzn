% 0/1 knapsack: the most valuable items that fit the capacity.
int: capacity = 15;
array[1..5] of int: weight = [12, 2, 1, 4, 1];
array[1..5] of int: value = [4, 2, 1, 10, 2];

% take[i] is true when item i is packed.
array[1..5] of var bool: take;
constraint sum(i in 1..5)(weight[i] * bool2int(take[i])) <= capacity;

var int: total = sum(i in 1..5)(value[i] * bool2int(take[i]));
solve maximize total;
