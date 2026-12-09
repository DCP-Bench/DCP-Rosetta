val(0..N) :- n(N).
1 { xv(X) : val(X) } 1.
1 { yv(Y) : val(Y) } 1.

% The tiny reference is an equality when not optimizing and a lower bound when it is.
:- xv(X), yv(Y), n(N), optimize(false), X + Y != N.
:- xv(X), yv(Y), n(N), optimize(true), X + Y < N.

% The outputs are difference-logic variables, fixed to the chosen values.
&diff { x - 0 } = X :- xv(X).
&diff { y - 0 } = Y :- yv(Y).

#minimize { X + Y : xv(X), yv(Y), optimize(true) }.
