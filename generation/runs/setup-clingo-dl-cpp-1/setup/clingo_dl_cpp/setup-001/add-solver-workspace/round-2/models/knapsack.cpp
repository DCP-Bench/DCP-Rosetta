#include <clingo.hh>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <nlohmann/json.hpp>
using namespace Clingo;

static const char *PROGRAM = R"(
{ take(I) } :- item(I).
:- capacity(C), #sum { W,I : take(I), weight(I,W) } > C.
#maximize { V,I : take(I), value(I,V) }.
#show take/1.
)";

int main(int argc, char **argv) {
    std::ifstream file(argv[1]);
    auto data = nlohmann::json::parse(file);
    auto weights = data.at("weights").get<std::vector<int>>();
    auto values = data.at("values").get<std::vector<int>>();
    int n = (int)weights.size();
    std::string facts = "capacity(" + std::to_string(data.at("capacity").get<int>()) + "). ";
    for (int i = 0; i < n; ++i)
        facts += "item(" + std::to_string(i) + "). weight(" + std::to_string(i) + "," + std::to_string(weights[i]) + "). value(" +
                 std::to_string(i) + "," + std::to_string(values[i]) + "). ";
    std::string program = facts + PROGRAM;
    Control ctl{{"1"}};
    ctl.configuration()["solve.opt_mode"] = "optN";
    ctl.add("base", {}, program.c_str());
    ctl.ground({{"base", {}}});
    auto handle = ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true);
    std::vector<int> best;
    bool proven = false;
    for (auto &model : handle) {      // each model improves on the last; the final one is optimal
        best.assign(n, 0);
        for (auto const &atom : model.symbols(ShowType::Shown)) best[atom.arguments()[0].number()] = 1;
        proven = model.optimality_proven();
    }
    handle.get();
    std::cout << "{\"take\": [";
    for (int i = 0; i < n; ++i) std::cout << (i ? ", " : "") << best[i];
    std::cout << "]}\n";
    if (!proven) std::cerr << "warning: optimality not flagged\n";
}
