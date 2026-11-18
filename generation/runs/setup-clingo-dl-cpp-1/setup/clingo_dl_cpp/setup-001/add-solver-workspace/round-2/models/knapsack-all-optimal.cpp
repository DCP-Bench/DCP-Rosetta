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
    Control ctl{{"0"}};
    ctl.configuration()["solve.opt_mode"] = "optN";
    ctl.add("base", {}, program.c_str());
    ctl.ground({{"base", {}}});
    auto handle = ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true);
    for (auto &model : handle) {      // improving models come first; keep only the proven-optimal ones
        if (!model.optimality_proven()) continue;
        std::vector<int> take(n, 0);
        for (auto const &atom : model.symbols(ShowType::Shown)) take[atom.arguments()[0].number()] = 1;
        std::cout << "{\"take\": [";
        for (int i = 0; i < n; ++i) std::cout << (i ? ", " : "") << take[i];
        std::cout << "]}\n";
    }
    handle.get();
}
