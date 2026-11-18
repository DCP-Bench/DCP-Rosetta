#include <clingo-dl.h>
#include <clingo.hh>
#include <iostream>
using namespace Clingo;

static void check(bool ok) {   // clingodl_* return false and leave the message in clingo's error state
    if (!ok) throw std::runtime_error(clingo_error_message() ? clingo_error_message() : "clingo-dl error");
}

struct Handler : SolveEventHandler {   // tells the theory about each model
    clingodl_theory_t *thy;
    explicit Handler(clingodl_theory_t *t) : thy(t) {}
    bool on_model(Model &model) override { check(clingodl_on_model(thy, model.to_c())); return true; }
};

struct Rewrite {   // hands each parsed statement to the theory, which passes the rewritten ones on to the builder
    clingodl_theory_t *thy;
    AST::ProgramBuilder *builder;
    static bool forward(clingo_ast_t *ast, void *data) {
        try {
            clingo_ast_acquire(ast);                       // the reference we are handed is borrowed
            static_cast<AST::ProgramBuilder *>(data)->add(AST::Node{ast});
            return true;
        } catch (...) { return false; }
    }
    void operator()(AST::Node statement) const { check(clingodl_rewrite_ast(thy, statement.to_c(), forward, builder)); }
};

int main() {
    char const *program = "&diff { 0 - x } <= 0. &diff { x - 0 } <= 4. &diff { y - x } >= 2. &diff { y - 0 } <= 4.";
    clingodl_theory_t *thy = nullptr;
    check(clingodl_create(&thy));                          // 1. create, kept alive as long as the control
    {
        Control ctl{{"1"}};
        check(clingodl_register(thy, ctl.to_c()));         // 2. register before the program is added
        {
            AST::ProgramBuilder builder{ctl};              // 3. add through the theory's rewriting
            AST::parse_string(program, Rewrite{thy, &builder});
        }
        ctl.ground({{"base", {}}});                        // 4. ground
        check(clingodl_prepare(thy, ctl.to_c()));          // 5. between ground and solve
        Handler handler{thy};
        auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);   // 6. solve
        for (auto &model : handle) {
            size_t index = 0;
            clingodl_assignment_begin(thy, model.thread_id(), &index);
            while (clingodl_assignment_next(thy, model.thread_id(), &index)) {
                clingodl_value_t value;
                clingodl_assignment_get_value(thy, model.thread_id(), index, &value);
                std::cout << Symbol(clingodl_get_symbol(thy, index)) << "=" << value.int_number << " ";
            }
        }
        std::cout << "\nsatisfiable: " << handle.get().is_satisfiable() << "\n";
    }
    clingodl_destroy(thy);
}
