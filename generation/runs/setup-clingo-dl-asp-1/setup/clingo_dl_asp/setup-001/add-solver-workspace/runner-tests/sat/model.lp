&diff { x - 0 } <= 2. &diff { 0 - x } <= 0.
{ a }.
a(A) :- a, A = 1.
a(A) :- not a, A = 0.
#show a/1.
