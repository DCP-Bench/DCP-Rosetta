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

// Enumerate every order of three tasks on one machine when a must come before c.
static const char *PROGRAM = R"(
dur(a,2). dur(b,3). dur(c,1).

% One of the two orders for each pair; a cycle (a, b, c, a) is refused by the difference constraints.
1 { first(X,Y); first(Y,X) } 1 :- dur(X,_), dur(Y,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), dur(X,D).
&diff { 0 - start(T) } <= 0 :- dur(T,_).

% a comes before c.
:- first(c,a).

#show first/2.
)";

int main() {
    Theory theory;
    Control ctl{{"0"}};                                      // all models
    check(clingodl_register(theory.thy, ctl.to_c()));
    add(ctl, theory.thy, PROGRAM);
    ctl.ground({{"base", {}}});
    check(clingodl_prepare(theory.thy, ctl.to_c()));

    Handler handler{theory.thy};
    std::vector<std::string> orders;
    SolveResult result;
    {
        auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);
        for (auto &model : handle) {
            auto start = assignment(theory.thy, model);
            std::string order;
            for (std::string t : {"a", "b", "c"}) order += t;
            std::sort(order.begin(), order.end(), [&](char x, char y) {
                return start["start(" + std::string(1, x) + ")"] < start["start(" + std::string(1, y) + ")"];
            });
            orders.push_back(order);
        }
        result = handle.get();
    }
    std::sort(orders.begin(), orders.end());
    for (auto const &order : orders) std::cout << order << "\n";
    std::cout << std::boolalpha << "Orders: " << orders.size() << "\nExhausted: " << result.is_exhausted() << "\n";
}
