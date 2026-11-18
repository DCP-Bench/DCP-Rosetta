#include <clingo-dl.h>
#include <clingo.hh>

#include <algorithm>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>
#include <fstream>
#include <nlohmann/json.hpp>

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

// Job shop: every job is a sequence of operations on machines; minimise the makespan.
// Usage: ./model [data.json]; the file holds {"jobs": [[[machine, duration], ...], ...]}.
static const char *PROGRAM = R"(
% op(Job, Position, Machine, Duration); every operation starts at time 0 or later.
&diff { 0 - start(J,K) } <= 0 :- op(J,K,_,_).

% Operations of one job run in order.
&diff { start(J,K) - start(J,K+1) } <= -D :- op(J,K,_,D), op(J,K+1,_,_).

% Two operations on the same machine do not overlap: choose which one is first.
1 { first(J,K,L,M); first(L,M,J,K) } 1 :- op(J,K,P,_), op(L,M,P,_), (J,K) < (L,M).
&diff { start(J,K) - start(L,M) } <= -D :- first(J,K,L,M), op(J,K,_,D).

% The makespan is at least the end of the last operation of every job.
&diff { start(J,K) - makespan } <= -D :- op(J,K,_,D), not op(J,K+1,_,_).
&diff { 0 - makespan } <= 0.

#program upper(v,b).
&diff { v - 0 } <= b.
)";

int main(int argc, char **argv) {
    std::ifstream file(argc > 1 ? argv[1] : "data.json");
    if (!file) { std::cerr << "cannot read the data file\n"; return 1; }
    nlohmann::json data = nlohmann::json::parse(file);
    std::vector<std::vector<std::pair<int, int>>> jobs;          // (machine, duration) per operation
    for (auto const &job : data.at("jobs")) {
        jobs.emplace_back();
        for (auto const &op : job) jobs.back().push_back({op[0].get<int>(), op[1].get<int>()});
    }
    std::string facts;
    for (size_t j = 0; j < jobs.size(); ++j)
        for (size_t k = 0; k < jobs[j].size(); ++k)
            facts += "op(" + std::to_string(j) + "," + std::to_string(k) + "," + std::to_string(jobs[j][k].first) + "," +
                     std::to_string(jobs[j][k].second) + "). ";

    Theory theory;
    Control ctl{{"1"}};
    check(clingodl_register(theory.thy, ctl.to_c()));
    add(ctl, theory.thy, facts + PROGRAM);
    ctl.ground({{"base", {}}});

    Symbol objective = Id("makespan");
    Handler handler{theory.thy};
    int best = -1;
    std::map<std::string, int> start;
    for (;;) {
        check(clingodl_prepare(theory.thy, ctl.to_c()));
        bool found = false;
        {
            auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);
            for (auto &model : handle) {
                best = value_of(theory.thy, model, objective);
                start = assignment(theory.thy, model);
                found = true;
            }
            handle.get();
        }
        if (!found) break;
        ctl.ground({{"upper", {objective, Number(best - 1)}}});
    }

    std::cout << "Makespan: " << best << "\n";
    auto begin = [&](size_t j, size_t k) { return start.at("start(" + std::to_string(j) + "," + std::to_string(k) + ")"); };
    for (size_t j = 0; j < jobs.size(); ++j) {
        std::cout << "job " << j << ":";
        for (size_t k = 0; k < jobs[j].size(); ++k) std::cout << " m" << jobs[j][k].first << "@" << begin(j, k);
        std::cout << "\n";
    }
    // Check the schedule independently.
    bool ok = true;
    std::map<int, std::vector<std::pair<int, int>>> spans;       // machine -> (begin, end)
    for (size_t j = 0; j < jobs.size(); ++j)
        for (size_t k = 0; k < jobs[j].size(); ++k) {
            auto [machine, duration] = jobs[j][k];
            if (k + 1 < jobs[j].size()) ok = ok && begin(j, k) + duration <= begin(j, k + 1);
            spans[machine].push_back({begin(j, k), begin(j, k) + duration});
        }
    for (auto &[machine, list] : spans) {
        std::sort(list.begin(), list.end());
        for (size_t i = 0; i + 1 < list.size(); ++i) ok = ok && list[i].second <= list[i + 1].first;
    }
    std::cout << std::boolalpha << "Valid: " << ok << "\n";
}
