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

// Two tasks that cannot both fit before the deadline: the problem has no solution.
static const char *PROGRAM = R"(
task(a,4). task(b,3). deadline(6).               % task(name, duration)

&diff { 0 - start(T) } <= 0 :- task(T,_).
&diff { start(T) - 0 } <= H - D :- task(T,D), deadline(H).
1 { first(X,Y); first(Y,X) } 1 :- task(X,_), task(Y,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), task(X,D).
)";

int main() {
    Theory theory;
    Control ctl{{"1"}};
    check(clingodl_register(theory.thy, ctl.to_c()));
    add(ctl, theory.thy, PROGRAM);
    ctl.ground({{"base", {}}});
    check(clingodl_prepare(theory.thy, ctl.to_c()));

    Handler handler{theory.thy};
    int models = 0;
    SolveResult result;
    {
        auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);
        for (auto &model : handle) { (void)model; ++models; }
        result = handle.get();
    }
    std::cout << std::boolalpha << "Models: " << models << "\nUnsatisfiable: " << result.is_unsatisfiable() << "\n";
}
