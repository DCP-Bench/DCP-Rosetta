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

// One machine: minimise the number of late jobs. A reified difference constraint says when a job is late.
static const char *PROGRAM = R"(
&diff { 0 - start(J) } <= 0 :- job(J,_,_).
1 { first(X,Y); first(Y,X) } 1 :- job(X,_,_), job(Y,_,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), job(X,D,_).

% late(J) holds exactly when the job ends after its due date: start(J) + D > Due.
% A theory atom in a rule body is true when its constraint holds, and its negation is enforced otherwise.
late(J) :- &diff { start(J) - 0 } > Due - D, job(J,D,Due).

#minimize { 1,J : late(J) }.
#show late/1.
)";

int main() {
    std::map<std::string, std::pair<int, int>> jobs = {{"a", {4, 5}}, {"b", {3, 6}}, {"c", {2, 7}}, {"d", {5, 9}}, {"e", {3, 10}}};  // duration, due date
    std::string facts;
    for (auto const &[name, dd] : jobs) facts += "job(" + name + "," + std::to_string(dd.first) + "," + std::to_string(dd.second) + "). ";

    Theory theory;
    Control ctl{{"1"}};
    ctl.configuration()["solve.opt_mode"] = "optN";          // improving models; the last one is proven optimal
    check(clingodl_register(theory.thy, ctl.to_c()));
    add(ctl, theory.thy, facts + PROGRAM);
    ctl.ground({{"base", {}}});
    check(clingodl_prepare(theory.thy, ctl.to_c()));

    Handler handler{theory.thy};
    long long cost = -1;
    std::string late;
    bool proven = false;
    {
        auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);
        for (auto &model : handle) {
            cost = model.cost()[0];
            late.clear();
            for (auto const &atom : model.symbols(ShowType::Shown)) late += atom.arguments()[0].to_string() + " ";
            proven = model.optimality_proven();
        }
        handle.get();
    }
    std::cout << "Late jobs: " << cost << " [ " << late << "] " << (proven ? "(proven)" : "(not proven)") << "\n";

    // Brute force over all orders, jobs running back to back.
    std::string order = "abcde";
    int fewest = 99;
    do {
        int time = 0, count = 0;
        for (char j : order) {
            auto [duration, due] = jobs[std::string(1, j)];
            time += duration;
            count += time > due;
        }
        fewest = std::min(fewest, count);
    } while (std::next_permutation(order.begin(), order.end()));
    std::cout << std::boolalpha << "Matches brute force: " << (cost == fewest) << "\n";
}
