#include <clingo-dl.h>
#include <clingo.hh>
#include <iostream>
using namespace Clingo;
static void check(bool ok) { if (!ok) throw std::runtime_error(clingo_error_message() ? clingo_error_message() : "?"); }
static void add(Control &ctl, clingodl_theory_t *thy, std::string const &text) {
    AST::ProgramBuilder builder{ctl};
    AST::parse_string(text.c_str(), [&](AST::Node st) {
        auto fwd = [](clingo_ast_t *a, void *d) -> bool { try { clingo_ast_acquire(a); static_cast<AST::ProgramBuilder *>(d)->add(AST::Node{a}); return true; } catch (...) { return false; } };
        check(clingodl_rewrite_ast(thy, st.to_c(), fwd, &builder));
    });
}
int main(int argc, char **argv) {
    std::string mode = argv[1];
    clingodl_theory_t *thy; check(clingodl_create(&thy));
    {
        Control ctl{{"1"}, [](WarningCode c, char const *m) { std::cout << "LOG[" << int(c) << "] " << m; }};
        check(clingodl_register(thy, ctl.to_c()));
        try {
            if (mode == "syntax") add(ctl, thy, "p(1.");
            if (mode == "unsafe") { add(ctl, thy, "q(X) :- p(1)."); ctl.ground({{"base", {}}}); }
            if (mode == "bad") { add(ctl, thy, "&diff { x + y } <= 3."); std::cout << "added\n"; ctl.ground({{"base", {}}}); std::cout << "grounded\n"; check(clingodl_prepare(thy, ctl.to_c())); std::cout << "prepared\n"; }
            if (mode == "wrap") { add(ctl, thy, "p(30000000002)."); ctl.ground({{"base", {}}}); for (auto &m : ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true)) std::cout << m << "\n"; }
            if (mode == "cfg") { clingodl_theory_t *t2; check(clingodl_create(&t2)); std::cout << "bad key: " << clingodl_configure(t2, "nonsense", "1") << " msg=" << clingo_error_message() << "\n"; }
        } catch (std::exception const &e) { std::cout << "EXC: " << e.what() << "\n"; }
    }
    clingodl_destroy(thy);   // after the control
    std::cout << "done\n";
}
