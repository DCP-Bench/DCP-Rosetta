#include "dcp.h"

class Model : public dcp::Model {
 public:
  explicit Model(const json& instance) {
    int n = instance.at("n");
    bool optimize = instance.at("optimize");
    program("n(" + std::to_string(n) + ").");
    program(R"(
val(0..N) :- n(N).
1 { xv(X) : val(X) } 1.
1 { yv(Y) : val(Y) } 1.

% The outputs are difference-logic variables, fixed to the chosen values.
&diff { x - 0 } = X :- xv(X).
&diff { y - 0 } = Y :- yv(Y).
)");
    if (optimize) {
      // The sum is at least n, and minimised.
      program(":- xv(X), yv(Y), n(N), X + Y < N.");
      program("#minimize { X + Y : xv(X), yv(Y) }.");
      minimize_cost();
    } else {
      program(":- xv(X), yv(Y), n(N), X + Y != N.");
    }
    output("x");
    output("y");
  }
};
DCP_MODEL(Model)
