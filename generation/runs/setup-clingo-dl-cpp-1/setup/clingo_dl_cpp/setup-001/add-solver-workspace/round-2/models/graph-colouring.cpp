#include <clingo.hh>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <nlohmann/json.hpp>
using namespace Clingo;

// Colours 0..n-1; node N only takes a colour C <= N and colours are used in order (symmetry breaking).
static const char *PROGRAM = R"(
node(0..n-1).
1 { colour(N,C) : C = 0..N } 1 :- node(N).
:- edge(U,V), colour(U,C), colour(V,C).
used(C) :- colour(_,C).
:- used(C), C > 0, not used(C-1).
#minimize { 1,C : used(C) }.
#show colour/2.
)";

int main(int argc, char **argv) {
    std::ifstream file(argv[1]);
    auto data = nlohmann::json::parse(file);
    int n = data.at("n_nodes").get<int>();
    std::string facts;
    for (auto const &e : data.at("edges"))
        facts += "edge(" + std::to_string(e[0].get<int>()) + "," + std::to_string(e[1].get<int>()) + "). ";
    Control ctl{{"1", "-c", ("n=" + std::to_string(n)).c_str()}};
    ctl.configuration()["solve.opt_mode"] = "optN";
    ctl.add("base", {}, (facts + PROGRAM).c_str());
    ctl.ground({{"base", {}}});
    auto handle = ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true);
    std::vector<int> colour(n, 0);
    for (auto &model : handle) {      // improving models; the last one is optimal
        for (auto const &atom : model.symbols(ShowType::Shown))
            colour[atom.arguments()[0].number()] = atom.arguments()[1].number();
    }
    handle.get();
    std::cout << "{\"colour\": [";
    for (int i = 0; i < n; ++i) std::cout << (i ? ", " : "") << colour[i];
    std::cout << "]}\n";
}
