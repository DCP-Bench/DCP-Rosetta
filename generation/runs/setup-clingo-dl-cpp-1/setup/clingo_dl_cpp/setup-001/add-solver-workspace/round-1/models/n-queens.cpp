#include <clingo.hh>
#include <fstream>
#include <iostream>
#include <nlohmann/json.hpp>
#include <string>
#include <vector>

using namespace Clingo;

// Plain clingo: no difference constraints are needed, so no theory is registered.
static const char *PROGRAM = R"(
row(0..n-1). col(0..n-1).
1 { queen(R,C) : col(C) } 1 :- row(R).
:- queen(R1,C), queen(R2,C), R1 < R2.
:- queen(R1,C1), queen(R2,C2), R1 < R2, |R1-R2| == |C1-C2|.
#show queen/2.
)";

int main(int argc, char **argv) {
    std::ifstream file(argv[1]);
    nlohmann::json data = nlohmann::json::parse(file);
    int n = data.at("n").get<int>();
    Control ctl{{"1", "-c", ("n=" + std::to_string(n)).c_str()}};
    ctl.add("base", {}, PROGRAM);
    ctl.ground({{"base", {}}});
    auto handle = ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true);
    bool found = false;
    for (auto &model : handle) {
        std::vector<int> cols(n, -1);
        for (auto const &s : model.symbols(ShowType::Shown))
            cols[s.arguments()[0].number()] = s.arguments()[1].number();
        std::cout << "{\"queens\": [";
        for (int i = 0; i < n; ++i) std::cout << (i ? ", " : "") << cols[i];
        std::cout << "]}\n";
        found = true;
    }
    if (!found && handle.get().is_unsatisfiable()) std::cout << "{\"status\": \"unsatisfiable\"}\n";
}
