// Colour a graph with as few colours as possible: plain clingo, no &diff and no theory.
#include <clingo.hh>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
using namespace Clingo;

static const char *PROGRAM = R"(
node(X) :- edge(X,_).  node(Y) :- edge(_,Y).
color(1..k).
1 { colored(X,C) : color(C) } 1 :- node(X).
:- edge(X,Y), colored(X,C), colored(Y,C).
used(C) :- colored(_,C).
#minimize { 1,C : used(C) }.
#show colored/2.
)";

int main() {
    std::vector<std::pair<int, int>> edges = {{1, 2}, {2, 3}, {3, 1}, {3, 4}, {4, 5}};   // a triangle with a tail
    int k = 4;                                                       // at most k colours
    std::string facts;
    for (auto const &[x, y] : edges) facts += "edge(" + std::to_string(x) + "," + std::to_string(y) + "). ";

    // Constants can come from the command line of the control; the strings must stay valid until it is built.
    std::string constant = "k=" + std::to_string(k);
    Control ctl{{"1", "-c", constant.c_str()}};                       // one model at a time
    ctl.configuration()["solve.opt_mode"] = "optN";                  // improving models; the last one is proven optimal
    ctl.add("base", {}, facts.c_str());
    ctl.add("base", {}, PROGRAM);
    ctl.ground({{"base", {}}});

    std::vector<std::string> last;
    long long cost = -1;
    bool proven = false;
    for (auto &model : ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true)) {   // no handler: no theory
        last.clear();
        for (auto const &atom : model.symbols(ShowType::Shown)) last.push_back(atom.to_string());
        cost = model.cost()[0];
        proven = model.optimality_proven();
    }
    std::cout << "Colours: " << cost << (proven ? " (proven)" : " (not proven)") << "\n";
    for (auto const &atom : last) std::cout << atom << " ";
    std::cout << "\n";
}
