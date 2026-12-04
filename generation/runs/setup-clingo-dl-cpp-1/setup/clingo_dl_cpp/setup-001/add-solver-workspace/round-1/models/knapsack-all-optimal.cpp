#include <clingo.hh>
#include <fstream>
#include <iostream>
#include <nlohmann/json.hpp>
#include <set>
#include <string>
#include <vector>

using namespace Clingo;

// Plain clingo: #maximize with opt_mode optN and every model requested; the models whose
// optimality is proven are exactly the optimal selections.
static const char *PROGRAM = R"(
{ take(I) : item(I,_,_) }.
:- #sum { W,I : take(I), item(I,W,_) } > cap.
#maximize { V,I : take(I), item(I,_,V) }.
#show take/1.
)";

int main(int argc, char **argv) {
    std::ifstream file(argv[1]);
    nlohmann::json data = nlohmann::json::parse(file);
    auto weights = data.at("weights").get<std::vector<long long>>();
    auto values = data.at("values").get<std::vector<long long>>();
    long long cap = data.at("capacity").get<long long>();
    size_t n = weights.size();
    std::string facts = "#const cap=" + std::to_string(cap) + ". ";
    for (size_t i = 0; i < n; ++i)
        facts += "item(" + std::to_string(i) + "," + std::to_string(weights[i]) + "," + std::to_string(values[i]) + "). ";
    Control ctl{{"0"}};
    ctl.configuration()["solve.opt_mode"] = "optN";
    ctl.add("base", {}, (facts + PROGRAM).c_str());
    ctl.ground({{"base", {}}});
    auto handle = ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true);
    std::set<std::vector<int>> optimal;
    for (auto &model : handle) {
        if (!model.optimality_proven()) continue;     // an improving model, not yet known optimal
        std::vector<int> take(n, 0);
        for (auto const &s : model.symbols(ShowType::Shown)) take[s.arguments()[0].number()] = 1;
        optimal.insert(take);
    }
    handle.get();
    for (auto const &take : optimal) {
        std::cout << "{\"take\": [";
        for (size_t i = 0; i < n; ++i) std::cout << (i ? ", " : "") << take[i];
        std::cout << "]}\n";
    }
}
