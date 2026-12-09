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

// Every order of three tasks on one machine that achieves the minimal makespan.
static const char *PROGRAM = R"(
task(a,0,2). task(b,0,2). task(c,5,2).          % task(name, release time, duration)

&diff { 0 - start(T) } <= -R :- task(T,R,_).
1 { first(X,Y); first(Y,X) } 1 :- task(X,_,_), task(Y,_,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), task(X,_,D).
&diff { start(T) - makespan } <= -D :- task(T,_,D).

% Bounds on one variable that can be switched off again, so the optimum can be pinned afterwards.
#program bound(kind,v,b).
#external bound(kind,v,b).
&diff { v - 0 } <= b :- bound(upper,v,b).
&diff { 0 - v } <= -b :- bound(lower,v,b).

#show first/2.
)";

int main() {
    Theory theory;
    Control ctl{{"1"}};
    check(clingodl_register(theory.thy, ctl.to_c()));
    add(ctl, theory.thy, PROGRAM);
    ctl.ground({{"base", {}}});
    Symbol objective = Id("makespan");
    Handler handler{theory.thy};

    // Switch the bound "kind <= / >= value" on (grounding it the first time) or off.
    auto bound = [&](char const *kind, int value, bool on) {
        std::vector<Symbol> arguments{Id(kind), objective, Number(value)};
        if (on) ctl.ground({{"bound", arguments}});
        ctl.assign_external(Function("bound", arguments), on ? TruthValue::True : TruthValue::False);
    };

    // 1. Prove the optimum: demand strictly better until unsatisfiable.
    int best = -1, limit = 0;
    bool limited = false;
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
        if (limited) bound("upper", limit, false);                  // replace the previous bound
        limit = best - 1;
        limited = true;
        bound("upper", limit, true);
    }

    // 2. Pin the optimum (remove the last bound, fix makespan = best) and list every order.
    bound("upper", limit, false);
    bound("upper", best, true);
    bound("lower", best, true);
    ctl.configuration()["solve.models"] = "0";
    check(clingodl_prepare(theory.thy, ctl.to_c()));
    std::vector<std::string> orders;
    {
        auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);
        for (auto &model : handle) {
            auto start = assignment(theory.thy, model);
            std::string order = "abc";
            std::sort(order.begin(), order.end(), [&](char x, char y) {
                return start["start(" + std::string(1, x) + ")"] < start["start(" + std::string(1, y) + ")"];
            });
            orders.push_back(order);
        }
        handle.get();
    }
    std::sort(orders.begin(), orders.end());
    std::cout << "Makespan: " << best << "\n";
    for (auto const &order : orders) std::cout << order << "\n";
    std::cout << "Optimal orders: " << orders.size() << "\n";
}
