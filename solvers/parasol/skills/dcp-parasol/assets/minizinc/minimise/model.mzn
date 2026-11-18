% Minimum vertex cover: the fewest nodes that touch every edge of a 6-node graph.
set of int: Node = 1..6;
array[int, 1..2] of Node: edge = [| 1, 2 | 1, 3 | 2, 4 | 3, 4 | 4, 5 | 5, 6 |];

% pick[v] is true when node v is in the cover.
array[Node] of var bool: pick;
constraint forall(e in index_set_1of2(edge))(pick[edge[e, 1]] \/ pick[edge[e, 2]]);

var int: size = sum(v in Node)(bool2int(pick[v]));
solve minimize size;
