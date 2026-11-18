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

// The integer assignment of a model: the variable as printed, e.g. "start(a)", to its value.
static std::map<std::string, int> assignment(clingodl_theory_t *thy, Model const &model) {
    std::map<std::string, int> values;
    size_t index = 0;
    clingodl_assignment_begin(thy, model.thread_id(), &index);
    while (clingodl_assignment_next(thy, model.thread_id(), &index)) {
        clingodl_value_t value;
        clingodl_assignment_get_value(thy, model.thread_id(), index, &value);
        values[Symbol(clingodl_get_symbol(thy, index)).to_string()] = value.int_number;
    }
    return values;
}

// The value of one variable in a model, which must occur in some constraint.
static int value_of(clingodl_theory_t *thy, Model const &model, Symbol variable) {
    size_t index = 0;
    if (!clingodl_lookup_symbol(thy, variable.to_c(), &index)) throw std::runtime_error("unknown variable " + variable.to_string());
    clingodl_value_t value;
    clingodl_assignment_get_value(thy, model.thread_id(), index, &value);
    return value.int_number;
}

// One machine, three tasks with release times: minimise the makespan, a difference-logic variable.
static const char *PROGRAM = R"(
task(a,0,3). task(b,6,2). task(c,1,4).          % task(name, release time, duration)

&diff { 0 - start(T) } <= -R :- task(T,R,_).
1 { first(X,Y); first(Y,X) } 1 :- task(X,_,_), task(Y,_,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), task(X,_,D).

% makespan is at least the end of every task; minimising it gives the earliest finish.
&diff { start(T) - makespan } <= -D :- task(T,_,D).

% A bound that is grounded later, once per improvement: makespan <= b.
#program upper(v,b).
&diff { v - 0 } <= b.
)";

int main() {
    Theory theory;
    Control ctl{{"1"}};
    check(clingodl_register(theory.thy, ctl.to_c()));
    add(ctl, theory.thy, PROGRAM);
    ctl.ground({{"base", {}}});

    // clingo-dl has no optimiser in its API: ask for any model, then demand a strictly better value.
    Symbol objective = Id("makespan");
    Handler handler{theory.thy};
    int best = -1;
    std::map<std::string, int> schedule;
    for (;;) {
        check(clingodl_prepare(theory.thy, ctl.to_c()));
        bool found = false;
        {
            auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);
            for (auto &model : handle) {
                best = value_of(theory.thy, model, objective);
                schedule = assignment(theory.thy, model);
                found = true;
            }
            handle.get();
        }
        if (!found) break;                                           // nothing better exists: best is the optimum
        ctl.ground({{"upper", {objective, Number(best - 1)}}});
    }
    std::cout << "Makespan: " << best << "\n";
    for (auto const &[name, value] : schedule)
        if (name.rfind("start", 0) == 0) std::cout << name << "=" << value << " ";
    std::cout << "\n";
}
