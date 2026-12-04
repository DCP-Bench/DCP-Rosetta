#include <clingo.hh>
#include <clingo-dl.h>
#include <iostream>
#include <stdexcept>
using namespace Clingo;

static void check(bool ok, char const *what) {
    if (!ok) {
        char const *msg = clingo_error_message();
        throw std::runtime_error(std::string(what) + ": " + (msg ? msg : "?"));
    }
}

static const char *PROGRAM = R"(
task(1..3). dur(1,3). dur(2,2). dur(3,4).
&diff { 0 - start(T) } <= 0 :- task(T).
&diff { start(T) - end } <= -D :- dur(T,D).
1 { first(X,Y); first(Y,X) } 1 :- task(X), task(Y), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), dur(X,D).
#program upper(b).
&diff { end - 0 } <= b.
)";

int main() {
    std::cerr<<"start\n"; clingodl_theory_t *thy = nullptr;
    check(clingodl_create(&thy), "create");
    std::cerr<<"created\n"; Control ctl{{"1"}}; std::cerr<<"ctl\n";
    check(clingodl_register(thy, ctl.to_c()), "register");
    std::cerr<<"registered\n";
    {
        AST::ProgramBuilder b{ctl};
        AST::parse_string(PROGRAM, [&](AST::Node stmt) {
            // hand the statement to the theory, which forwards the rewritten ones to the builder
            auto cb = [](clingo_ast_t *ast, void *data) -> bool {
                try { clingo_ast_acquire(ast); static_cast<AST::ProgramBuilder *>(data)->add(AST::Node{ast}); return true; }
                catch (...) { return false; }
            };
            clingo_ast_t *c = stmt.to_c();
            check(clingodl_rewrite_ast(thy, c, cb, &b), "rewrite");
        });
    }
    std::cerr<<"parsed\n"; ctl.ground({{"base", {}}}); std::cerr<<"grounded\n";
    int best = -1;
    for (;;) {
        check(clingodl_prepare(thy, ctl.to_c()), "prepare");
        struct H : SolveEventHandler {
            clingodl_theory_t *thy; 
            bool on_model(Model &m) override { check(clingodl_on_model(thy, m.to_c()), "on_model"); return true; }
        } h; h.thy = thy;
        std::cerr<<"prepared\n"; auto handle = ctl.solve(SymbolicLiteralSpan{}, &h, false, true);
        bool found = false;
        for (auto &m : handle) {
            found = true;
            size_t idx = 0;
            clingodl_assignment_begin(thy, m.thread_id(), &idx);
            while (clingodl_assignment_next(thy, m.thread_id(), &idx)) {
                clingodl_value_t v; clingodl_assignment_get_value(thy, m.thread_id(), idx, &v);
                Symbol s{clingodl_get_symbol(thy, idx)};
                std::cout << s << "=" << v.int_number << " ";
                if (s.to_string() == "end") best = v.int_number;
            }
            std::cout << "\n";
        }
        handle.get();
        if (!found) break;
        ctl.ground({{"upper", {Number(best - 1)}}});
    }
    std::cout << "optimum " << best << "\n";
    clingodl_destroy(thy);
}
