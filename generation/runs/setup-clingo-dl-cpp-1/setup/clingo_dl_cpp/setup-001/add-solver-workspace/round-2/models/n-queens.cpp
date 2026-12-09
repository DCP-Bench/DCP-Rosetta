#include <clingo.hh>
#include <fstream>
#include <iostream>
#include <vector>
#include <nlohmann/json.hpp>
using namespace Clingo;

static const char *PROGRAM = R"(
row(0..n-1). col(0..n-1).
1 { q(R,C) : col(C) } 1 :- row(R).
:- q(R1,C), q(R2,C), R1 < R2.
:- q(R1,C1), q(R2,C2), R1 < R2, |C1-C2| == R2-R1.
#show q/2.
)";

int main(int argc, char **argv) {
    std::ifstream file(argv[1]);
    auto data = nlohmann::json::parse(file);
    int n = data.at("n").get<int>();
    Control ctl{{"1", "-c", ("n=" + std::to_string(n)).c_str()}};
    ctl.add("base", {}, PROGRAM);
    ctl.ground({{"base", {}}});
    auto handle = ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true);
    bool found = false;
    for (auto &model : handle) {
        std::vector<int> queens(n, -1);
        for (auto const &atom : model.symbols(ShowType::Shown))
            queens[atom.arguments()[0].number()] = atom.arguments()[1].number();
        std::cout << "{\"queens\": [";
        for (int i = 0; i < n; ++i) std::cout << (i ? ", " : "") << queens[i];
        std::cout << "]}\n";
        found = true;
    }
    if (!found && handle.get().is_unsatisfiable()) std::cout << "{\"status\": \"unsatisfiable\"}\n";
}
