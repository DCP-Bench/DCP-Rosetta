#include <clingo.hh>
#include <fstream>
#include <iostream>
#include <map>
#include <string>
#include <vector>
#include <nlohmann/json.hpp>
using namespace Clingo;

// letter(I): letters numbered; coef(I,W): net place value of letter I (addends count +, the sum -);
// lead(I): letter I starts a word of more than one letter.
static const char *PROGRAM = R"(
1 { val(L,D) : D = 0..9 } 1 :- letter(L).
:- val(L1,D), val(L2,D), L1 < L2.
:- lead(L), val(L,0).
:- #sum { W*D,L : coef(L,W), val(L,D) } != 0.
#show val/2.
)";

int main(int argc, char **argv) {
    std::ifstream file(argv[1]);
    auto data = nlohmann::json::parse(file);
    std::vector<std::string> addends = data.at("addends").get<std::vector<std::string>>();
    std::string sum = data.at("sum").get<std::string>();
    std::vector<char> letters;
    std::map<char, int> index, coef;
    std::map<char, bool> lead;
    auto word = [&](std::string const &w, int sign) {
        long place = 1;
        for (int i = (int)w.size() - 1; i >= 0; --i, place *= 10) {
            char c = w[i];
            if (!index.count(c)) { index[c] = (int)letters.size(); letters.push_back(c); }
            coef[c] += sign * (int)place;
        }
        if (w.size() > 1) lead[w[0]] = true;
    };
    for (auto const &a : addends) word(a, 1);
    word(sum, -1);
    std::string facts;
    for (char c : letters) {
        int i = index[c];
        facts += "letter(" + std::to_string(i) + "). coef(" + std::to_string(i) + "," + std::to_string(coef[c]) + "). ";
        if (lead[c]) facts += "lead(" + std::to_string(i) + "). ";
    }
    Control ctl{{"1"}};
    ctl.add("base", {}, (facts + PROGRAM).c_str());
    ctl.ground({{"base", {}}});
    auto handle = ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true);
    bool found = false;
    for (auto &model : handle) {
        std::map<int, int> digit;
        for (auto const &atom : model.symbols(ShowType::Shown))
            digit[atom.arguments()[0].number()] = atom.arguments()[1].number();
        std::cout << "{\"digits\": {";
        bool first = true;
        for (char c : letters) {
            std::cout << (first ? "" : ", ") << "\"" << c << "\": " << digit.at(index[c]);
            first = false;
        }
        std::cout << "}}\n";
        found = true;
    }
    if (!found && handle.get().is_unsatisfiable()) std::cout << "{\"status\": \"unsatisfiable\"}\n";
}
