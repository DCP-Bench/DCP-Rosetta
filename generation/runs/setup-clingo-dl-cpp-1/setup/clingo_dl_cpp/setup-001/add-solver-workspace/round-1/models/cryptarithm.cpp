#include <clingo.hh>
#include <fstream>
#include <iostream>
#include <map>
#include <nlohmann/json.hpp>
#include <set>
#include <string>
#include <vector>

using namespace Clingo;

// Plain clingo: a weighted sum over the digits, no difference constraints.
// coef(L,W): letter L has weight W (its place values in the addends minus those in the sum).
static const char *PROGRAM = R"(
1 { val(L,0..9) } 1 :- letter(L).
:- val(L,D), val(M,D), L < M.
:- lead(L), val(L,0).
:- #sum { W*D,L : coef(L,W), val(L,D) } != 0.
#show val/2.
)";

int main(int argc, char **argv) {
    std::ifstream file(argv[1]);
    nlohmann::json data = nlohmann::json::parse(file);
    std::vector<std::string> addends = data.at("addends").get<std::vector<std::string>>();
    std::string sum = data.at("sum").get<std::string>();
    std::map<char, long long> coef;
    std::set<char> lead;
    auto word = [&](std::string const &w, long long sign) {
        long long place = 1;
        for (int i = (int)w.size() - 1; i >= 0; --i) { coef[w[i]] += sign * place; place *= 10; }
        if (w.size() > 1) lead.insert(w[0]);
    };
    for (auto const &a : addends) word(a, 1);
    word(sum, -1);
    std::string facts;
    for (auto const &[c, w] : coef) {
        facts += std::string("letter(\"") + c + "\"). coef(\"" + c + "\"," + std::to_string(w) + "). ";
    }
    for (char c : lead) facts += std::string("lead(\"") + c + "\"). ";
    Control ctl{{"1"}};
    ctl.add("base", {}, (facts + PROGRAM).c_str());
    ctl.ground({{"base", {}}});
    auto handle = ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true);
    bool found = false;
    for (auto &model : handle) {
        std::cout << "{\"digits\": {";
        bool first = true;
        for (auto const &s : model.symbols(ShowType::Shown)) {
            std::cout << (first ? "" : ", ") << "\"" << s.arguments()[0].string() << "\": " << s.arguments()[1].number();
            first = false;
        }
        std::cout << "}}\n";
        found = true;
    }
    if (!found && handle.get().is_unsatisfiable()) std::cout << "{\"status\": \"unsatisfiable\"}\n";
}
