t(0..N-1) :- n(N).
{ before(X,Y) } :- t(X), t(Y), X < Y.
before(Y,X) :- t(X), t(Y), X < Y, not before(X,Y).
&diff { start(X) - start(Y) } <= -D :- before(X,Y), dur(X,D).
&diff { 0 - start(T) } <= 0 :- t(T).
&diff { start(T) - makespan } <= -D :- dur(T,D).
minimize_variable(makespan).
