#include <clingo-dl.h>
#include <clingo.hh>

#include <algorithm>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

using namespace Clingo;

// clingo-dl's C functions return false and leave the message in clingo's error state.
static void check(bool ok) {
    if (!ok) {
        char const *message = clingo_error_message();
        throw std::runtime_error(message ? message : "clingo-dl error");
    }
}

// The theory belongs to the control: create it first, register it before any program is added.
struct Theory {
    clingodl_theory_t *thy = nullptr;
    Theory() { check(clingodl_create(&thy)); }
    ~Theory() { clingodl_destroy(thy); }
};

// Add program text through the theory's rewriting; ctl.add would not know &diff.
static void add(Control &ctl, clingodl_theory_t *thy, std::string const &text) {
    AST::ProgramBuilder builder{ctl};
    AST::parse_string(text.c_str(), [&](AST::Node statement) {
        auto forward = [](clingo_ast_t *ast, void *data) -> bool {
            try {
                clingo_ast_acquire(ast);  // the reference we are handed is borrowed
                static_cast<AST::ProgramBuilder *>(data)->add(AST::Node{ast});
                return true;
            } catch (...) {
                return false;
            }
        };
        check(clingodl_rewrite_ast(thy, statement.to_c(), forward, &builder));
    });
}

// Tell the theory about each model, so that it can answer for that model's assignment.
struct Handler : SolveEventHandler {
    clingodl_theory_t *thy;
    explicit Handler(clingodl_theory_t *t) : thy(t) {}
    bool on_model(Model &model) override {
        check(clingodl_on_model(thy, model.to_c()));
        return true;
    }
};

// The value of one variable in a model, which must occur in some constraint.
static int value_of(clingodl_theory_t *thy, Model const &model, Symbol variable) {
    size_t index = 0;
    if (!clingodl_lookup_symbol(thy, variable.to_c(), &index)) throw std::runtime_error("unknown variable " + variable.to_string());
    clingodl_value_t value;
    clingodl_assignment_get_value(thy, model.thread_id(), index, &value);
    return value.int_number;
}

// A chain of three tasks must finish by a deadline: maximise how late the first one can begin.
static const char *PROGRAM = R"(
dur(1,3). dur(2,4). dur(3,2). deadline(20).      % tasks 1, 2, 3 run in this order

% A task starts after its predecessor ends, and the last one ends by the deadline.
&diff { start(T) - start(T+1) } <= -D :- dur(T,D), dur(T+1,_).
&diff { start(T) - 0 } <= H - D :- dur(T,D), not dur(T+1,_), deadline(H).

% latest is a lower bound of the first start; maximising it measures the slack.
&diff { latest - start(1) } <= 0.
&diff { 0 - latest } <= 0.

#program lower(v,b).
&diff { 0 - v } <= -b.
)";

int main() {
    Theory theory;
    Control ctl{{"1"}};
    check(clingodl_register(theory.thy, ctl.to_c()));
    add(ctl, theory.thy, PROGRAM);
    ctl.ground({{"base", {}}});

    Symbol objective = Id("latest");
    Handler handler{theory.thy};
    int best = -1;
    for (;;) {
        check(clingodl_prepare(theory.thy, ctl.to_c()));
        bool found = false;
        {
            auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);
            for (auto &model : handle) {
                best = value_of(theory.thy, model, objective);
                found = true;
            }
            handle.get();
        }
        if (!found) break;
        ctl.ground({{"lower", {objective, Number(best + 1)}}});      // demand strictly more
    }
    std::cout << "Latest start: " << best << "\n";
}
