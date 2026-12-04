#include <clingo.hh>
#include <fstream>
#include <iostream>
#include <nlohmann/json.hpp>
#include <string>
#include <vector>

using namespace Clingo;

// Plain clingo: colours 0..k-1 (k from a greedy colouring), minimise the number of colours used.
static const char *PROGRAM = R"(
1 { col(N,C) : colour(C) } 1 :- node(N).
:- edge(A,B), col(A,C), col(B,C).
used(C) :- col(_,C).
:- used(C), C > 0, not used(C-1).        % symmetry: colours are used from 0 upwards
#minimize { 1,C : used(C) }.
#show col/2.
)";

int main(int argc, char **argv) {
    std::ifstream file(argv[1]);
    nlohmann::json data = nlohmann::json::parse(file);
    int n = data.at("n_nodes").get<int>();
    std::vector<std::vector<int>> adj(n);
    std::string facts;
    for (int i = 0; i < n; ++i) facts += "node(" + std::to_string(i) + "). ";
    for (auto const &e : data.at("edges")) {
        int a = e[0], b = e[1];
        if (a == b) continue;
        adj[a].push_back(b); adj[b].push_back(a);
        facts += "edge(" + std::to_string(a) + "," + std::to_string(b) + "). ";
    }
    // greedy colouring gives the number of colours to offer
    std::vector<int> g(n, -1);
    int k = 1;
    for (int v = 0; v < n; ++v) {
        std::vector<bool> taken(n + 1, false);
        for (int u : adj[v]) if (g[u] >= 0) taken[g[u]] = true;
        int c = 0;
        while (taken[c]) ++c;
        g[v] = c;
        if (c + 1 > k) k = c + 1;
    }
    facts += "colour(0.." + std::to_string(k - 1) + "). ";
    Control ctl{{"1"}};
    ctl.configuration()["solve.opt_mode"] = "optN";
    ctl.add("base", {}, (facts + PROGRAM).c_str());
    ctl.ground({{"base", {}}});
    auto handle = ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true);
    std::vector<int> colour(n, 0);
    bool found = false, proven = false;
    for (auto &model : handle) {
        for (auto const &s : model.symbols(ShowType::Shown)) colour[s.arguments()[0].number()] = s.arguments()[1].number();
        proven = model.optimality_proven();
        found = true;
    }
    handle.get();
    if (!found) { std::cout << "{\"status\": \"unsatisfiable\"}\n"; return 0; }
    if (!proven) std::cerr << "warning: optimality not proven\n";
    std::cout << "{\"colour\": [";
    for (int i = 0; i < n; ++i) std::cout << (i ? ", " : "") << colour[i];
    std::cout << "]}\n";
}
