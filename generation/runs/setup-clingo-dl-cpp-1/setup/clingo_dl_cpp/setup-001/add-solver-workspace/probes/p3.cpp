#include <clingo-dl.h>
#include <clingo.hh>
#include <iostream>
using namespace Clingo;
int main() {
    for (std::string mode : {"plain", "optN"}) {
        Control ctl{{"1"}};
        if (mode == "optN") ctl.configuration()["solve.opt_mode"] = "optN";
        ctl.add("base", {}, "1 { p(1..4) } 1. #minimize { X : p(X) }.");
        ctl.ground({{"base", {}}});
        auto handle = ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true);
        bool proven = false; int models = 0;
        for (auto &m : handle) { proven = m.optimality_proven(); ++models; }
        auto r = handle.get();
        std::cout << mode << ": models=" << models << " proven(last)=" << proven << " sat=" << r.is_satisfiable() << " exhausted=" << r.is_exhausted() << "\n";
    }
    {   // maximize: cost negated
        Control ctl{{"1"}};
        ctl.add("base", {}, "1 { p(1..4) } 1. #maximize { X : p(X) }.");
        ctl.ground({{"base", {}}});
        auto handle = ctl.solve(SymbolicLiteralSpan{}, nullptr, false, true);
        for (auto &m : handle) std::cout << "maximize cost=" << m.cost()[0] << "\n";
        handle.get();
    }
}
