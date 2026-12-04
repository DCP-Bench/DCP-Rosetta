#include <clingo-dl.h>
#include <clingo.hh>

#include <algorithm>
#include <fstream>
#include <iostream>
#include <map>
#include <nlohmann/json.hpp>
#include <stdexcept>
#include <string>
#include <vector>

using namespace Clingo;

static void check(bool ok) {
    if (!ok) {
        char const *message = clingo_error_message();
        throw std::runtime_error(message ? message : "clingo-dl error");
    }
}

struct Theory {
    clingodl_theory_t *thy = nullptr;
    Theory() { check(clingodl_create(&thy)); }
    ~Theory() { clingodl_destroy(thy); }
};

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

struct Handler : SolveEventHandler {
    clingodl_theory_t *thy;
    explicit Handler(clingodl_theory_t *t) : thy(t) {}
    bool on_model(Model &model) override {
        check(clingodl_on_model(thy, model.to_c()));
        return true;
    }
};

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

// Job shop: the order on each machine is chosen by clingo, the start times are difference constraints.
// The makespan is minimised with the bound loop (the library has no minimiser for a variable).
static const char *PROGRAM = R"(
&diff { 0 - start(J,K) } <= 0 :- op(J,K,_,_).
&diff { start(J,K) - 0 } <= horizon :- op(J,K,_,_).
&diff { start(J,K) - start(J,K+1) } <= -D :- op(J,K,_,D), op(J,K+1,_,_).
1 { first(J,K,L,M); first(L,M,J,K) } 1 :- op(J,K,P,_), op(L,M,P,_), (J,K) < (L,M).
&diff { start(J,K) - start(L,M) } <= -D :- first(J,K,L,M), op(J,K,_,D).
#program upper(v,b).
&diff { v - 0 } <= b.
)";

int main(int argc, char **argv) {
    std::ifstream file(argv[1]);
    nlohmann::json data = nlohmann::json::parse(file);
    std::vector<std::vector<std::pair<int, int>>> jobs;
    long long total = 0;
    for (auto const &job : data.at("jobs")) {
        jobs.emplace_back();
        for (auto const &op : job) { jobs.back().push_back({op[0].get<int>(), op[1].get<int>()}); total += op[1].get<int>(); }
    }
    std::string facts = "#const horizon=" + std::to_string(total) + ". ";
    for (size_t j = 0; j < jobs.size(); ++j)
        for (size_t k = 0; k < jobs[j].size(); ++k)
            facts += "op(" + std::to_string(j) + "," + std::to_string(k) + "," + std::to_string(jobs[j][k].first) + "," +
                     std::to_string(jobs[j][k].second) + "). ";

    Theory theory;
    Control ctl{{"1"}};
    check(clingodl_register(theory.thy, ctl.to_c()));
    add(ctl, theory.thy, facts + PROGRAM);
    ctl.ground({{"base", {}}});

    Handler handler{theory.thy};
    // The objective is the latest end time; to demand a strictly better one, bound every start by best-1-D.
    int best = -1;
    std::map<std::string, int> start;
    for (;;) {
        check(clingodl_prepare(theory.thy, ctl.to_c()));
        bool found = false;
        {
            auto handle = ctl.solve(SymbolicLiteralSpan{}, &handler, false, true);
            for (auto &model : handle) {
                start = assignment(theory.thy, model);
                best = 0;
                for (size_t j = 0; j < jobs.size(); ++j)
                    for (size_t k = 0; k < jobs[j].size(); ++k)
                        best = std::max(best, start.at("start(" + std::to_string(j) + "," + std::to_string(k) + ")") + jobs[j][k].second);
                found = true;
            }
            handle.get();
        }
        if (!found) break;
        for (size_t j = 0; j < jobs.size(); ++j)
            for (size_t k = 0; k < jobs[j].size(); ++k)
                ctl.ground({{"upper", {Function("start", {Number((int)j), Number((int)k)}), Number(best - 1 - jobs[j][k].second)}}});
    }
    std::cout << "{\"start\": [";
    for (size_t j = 0; j < jobs.size(); ++j) {
        std::cout << (j ? ", " : "") << "[";
        for (size_t k = 0; k < jobs[j].size(); ++k)
            std::cout << (k ? ", " : "") << start.at("start(" + std::to_string(j) + "," + std::to_string(k) + ")");
        std::cout << "]";
    }
    std::cout << "]}\n";
}
