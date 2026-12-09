t(0..N-1) :- n(N).
% each task is on early or late shift; late costs its duration; start follows
{ late(T) } :- t(T).
&diff { start(T) - 0 } <= 5 :- t(T), not late(T).
&diff { 0 - start(T) } <= -5 :- late(T).
&diff { start(T) - 0 } <= 100 :- t(T).
&diff { 0 - start(T) } <= 0 :- t(T).
#minimize { D,T : late(T), dur(T,D) }.
#show late/1.
