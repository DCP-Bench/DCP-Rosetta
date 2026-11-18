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

// One machine, four tasks with release times and a common deadline: find a schedule.
static const char *PROGRAM = R"(
% Every task starts at or after its release time and ends by the deadline.
&diff { 0 - start(T) } <= -R :- task(T,R,_).
&diff { start(T) - 0 } <= H - D :- task(T,_,D), deadline(H).

% The machine runs one task at a time: for every pair, one finishes before the other starts.
1 { first(X,Y); first(Y,X) } 1 :- task(X,_,_), task(Y,_,_), X < Y.
&diff { start(X) - start(Y) } <= -D :- first(X,Y), task(X,_,D).
)";

int main() {
    std::map<std::string, std::pair<int, int>> tasks = {{"a", {0, 3}}, {"b", {2, 2}}, {"c", {0, 4}}, {"d", {5, 2}}};  // release time, duration
    int deadline = 14;
    std::string facts = "deadline(" + std::to_string(deadline) + "). ";
    for (auto const &[name, rd] : tasks) facts += "task(" + name + "," + std::to_string(rd.first) + "," + std::to_string(rd.second) + "). ";

    Theory theory;
    Control ctl{{"1"}};
    check(clingodl_register(theory.thy, ctl.to_c()));       // before the program is added
    add(ctl, theory.thy, PROGRAM + facts);
    ctl.ground({{"base", {}}});
    check(clingodl_prepare(theory.thy, ctl.to_c()));        // between ground and solve

    Handler handler{theory.thy};
    std::map<std::string, int> start;
    SolveResult result;
    {
        auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);
        for (auto &model : handle) start = assignment(theory.thy, model);
        result = handle.get();
    }
    std::cout << std::boolalpha << "Satisfiable: " << result.is_satisfiable() << "\n";

    std::vector<std::pair<int, std::string>> order;
    for (auto const &[name, rd] : tasks) order.push_back({start["start(" + name + ")"], name});
    std::sort(order.begin(), order.end());
    bool valid = true;
    int previous_end = -1000;
    for (auto const &[begin, name] : order) {
        auto [release, duration] = tasks[name];
        std::cout << name << ": " << begin << " to " << begin + duration << "\n";
        valid = valid && begin >= release && begin + duration <= deadline && begin >= previous_end;
        previous_end = begin + duration;
    }
    std::cout << "Valid: " << valid << "\n";
}
