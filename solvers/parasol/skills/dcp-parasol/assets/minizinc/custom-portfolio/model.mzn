% Choose 3 of 6 items to maximise the total value, with a weight limit.
array[1..6] of int: weight = [4, 3, 5, 2, 6, 3];
array[1..6] of int: value = [8, 5, 9, 3, 11, 6];
array[1..6] of var bool: take;
constraint sum(i in 1..6)(bool2int(take[i])) = 3;
constraint sum(i in 1..6)(weight[i] * bool2int(take[i])) <= 12;
var int: total = sum(i in 1..6)(value[i] * bool2int(take[i]));
solve maximize total;
