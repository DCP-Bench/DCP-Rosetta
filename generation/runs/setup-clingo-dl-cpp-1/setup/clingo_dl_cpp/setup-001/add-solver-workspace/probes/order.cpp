#include <clingo-dl.h>
#include <clingo.hh>
#include <iostream>
using namespace Clingo;
int main() {
    clingodl_theory_t *thy = nullptr;
    clingodl_create(&thy);
    {
        Control ctl{{"-t", "2", "--seed=7", "-c", "n=5"}};
        clingodl_register(thy, ctl.to_c());
        ctl.add("base", {}, "p(n). #const n=1.");
        ctl.ground({{"base", {}}});
        clingodl_destroy(thy);               // before the control goes away
        std::cout << "destroyed first\n";
    }
    std::cout << "survived\n";
}
