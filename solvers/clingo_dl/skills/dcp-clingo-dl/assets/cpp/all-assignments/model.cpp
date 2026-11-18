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

// List every integer assignment of two variables, not only every answer set.
static const char *PROGRAM = R"(
&diff { 0 - x } <= 0. &diff { x - 0 } <= 2.
&diff { 0 - y } <= 0. &diff { y - 0 } <= 2.
&diff { x - y } <= 0.                       % x <= y
)";

int main() {
    Theory theory;
    Control ctl{{"1"}};
    check(clingodl_register(theory.thy, ctl.to_c()));
    add(ctl, theory.thy, PROGRAM);
    ctl.ground({{"base", {}}});

    Handler handler{theory.thy};
    std::vector<std::pair<int, int>> solutions;
    for (;;) {
        check(clingodl_prepare(theory.thy, ctl.to_c()));
        bool found = false;
        {
            auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);
            for (auto &model : handle) {
                auto values = assignment(theory.thy, model);
                solutions.push_back({values["x"], values["y"]});
                found = true;
            }
            handle.get();
        }
        if (!found) break;
        // Rule out exactly this pair of values: the next model must differ in x or in y.
        std::string part = "block" + std::to_string(solutions.size());
        add(ctl, theory.thy, "#program " + part + ".\n:- &diff { x - 0 } = " + std::to_string(solutions.back().first) +
                                 ", &diff { y - 0 } = " + std::to_string(solutions.back().second) + ".");
        ctl.ground({{part.c_str(), {}}});
    }
    std::sort(solutions.begin(), solutions.end());
    for (auto const &[x, y] : solutions) std::cout << "x=" << x << " y=" << y << "\n";
    std::cout << "Solutions: " << solutions.size() << "\n";
}
