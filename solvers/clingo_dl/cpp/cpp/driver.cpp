// Driver for clingo-dl submissions.
//
// The submission's model adds ASP text and declares outputs and an objective; this driver
// registers the clingo-dl theory with a clingo control, grounds the program once and solves.
// clingo-dl has no optimiser of its own (the clingo-dl application adds one above its
// library), so a variable objective is optimised here: solve for any model, require the
// variable to be strictly better through a retractable bound, until nothing is better. A
// clingo #minimize / #maximize is optimised by clingo. Solutions after the first come from
// solving again with a nogood over the declared outputs of each solution found.
//
// Protocol records go to a private copy of stdout, one "solution" line per solution and
// then one "status" line; the process's own stdout is pointed at stderr so whatever a
// model prints cannot reach the protocol.
#include <algorithm>
#include <cctype>
#include <chrono>
#include <cstdio>
#include <iostream>
#include <memory>
#include <optional>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

#include <unistd.h>

#include "dcp.h"

namespace {

using Clock = std::chrono::steady_clock;

FILE* g_protocol = nullptr;

void Record(const json& record) {
  std::fputs((record.dump() + "\n").c_str(), g_protocol);
  std::fflush(g_protocol);
}

double Seconds(Clock::time_point start) {
  return std::chrono::duration<double>(Clock::now() - start).count();
}

// Seconds spent building the model (the constructor, the program added and grounded), from
// main's start until the request was read, and until the status, for benchmarking.
double g_build_seconds = 0;
double g_read_seconds = 0;
Clock::time_point g_main_start;
Clock::time_point g_search_start;

void Status(const std::string& status, const std::string& detail = "") {
  Record({{"type", "status"}, {"status", status}, {"solve_seconds", Seconds(g_main_start)},
          {"build_seconds", g_build_seconds}, {"read_seconds", g_read_seconds},
          {"main_seconds", Seconds(g_main_start)}, {"detail", detail}});
}

void Incumbent(long long objective) {
  Record({{"type", "incumbent"}, {"objective", objective}, {"seconds", Seconds(g_search_start)}});
}

// The search ended with this status.
struct Stop : std::runtime_error {
  std::string status;
  Stop(std::string s, const std::string& detail = "") : std::runtime_error(detail), status(std::move(s)) {}
};

// clingo's own warnings and errors, which its exceptions leave out.
std::vector<std::string> g_messages;

void Log(Clingo::WarningCode, char const* message) {
  std::string text(message);
  while (!text.empty() && std::isspace(static_cast<unsigned char>(text.back()))) text.pop_back();
  g_messages.push_back(text);
  std::cerr << text << "\n";
}

void Check(bool ok, const char* what) {
  if (ok) return;
  char const* message = clingo_error_message();
  throw std::runtime_error(std::string(what) + ": " + (message ? message : "unknown error"));
}

// The predicate or variable name that carries a declared output: ASP reads a leading capital
// as a variable, so the first character after any leading underscores is lowered.
std::string Lowered(const std::string& key) {
  size_t lead = key.find_first_not_of('_');
  if (key.empty() || lead == std::string::npos || !std::all_of(key.begin(), key.end(), [](unsigned char c) {
        return std::isalnum(c) || c == '_';
      }))
    throw std::runtime_error("Declared output '" + key + "' is not usable as an ASP predicate name");
  std::string name = key;
  name[lead] = static_cast<char>(std::tolower(static_cast<unsigned char>(name[lead])));
  return name;
}

// clingo wraps an integer literal beyond 32 bits without a word (30000000002 reads as -64771070).
void CheckLiterals(const std::string& text) {
  auto word = [](char c) { return std::isalnum(static_cast<unsigned char>(c)) || c == '_' || c == '.'; };
  for (size_t i = 0; i < text.size();) {
    if (!std::isdigit(static_cast<unsigned char>(text[i]))) { ++i; continue; }
    size_t end = i;
    while (end < text.size() && std::isdigit(static_cast<unsigned char>(text[end]))) ++end;
    bool standalone = (i == 0 || !word(text[i - 1])) && (end == text.size() || !word(text[end]));
    if (standalone && end - i >= 10) {
      std::string digits = text.substr(i, end - i);
      if (digits.size() > 10 || digits >= "2147483648")
        throw std::runtime_error("Integer literal " + digits + " does not fit in 32 bits; clingo would silently wrap it");
    }
    i = end;
  }
}

// Retractable bounds on a difference-logic variable, grounded once per bound. The theory atoms of a
// program part grounded later go through the theory's rewriting like the submission itself.
const char* BOUNDS = R"(
#program bound_ub(v,b).
#external bound_ub(v,b).
&diff { v - 0 } <= b :- bound_ub(v,b).
#program bound_lb(v,b).
#external bound_lb(v,b).
&diff { 0 - v } <= -b :- bound_lb(v,b).
)";

// The theory of a control; destroyed after the control that uses it.
struct Theory {
  clingodl_theory_t* theory = nullptr;
  Theory() { Check(clingodl_create(&theory), "clingodl_create"); }
  ~Theory() { if (theory) clingodl_destroy(theory); }
};

struct Handler : Clingo::SolveEventHandler {
  clingodl_theory_t* theory;
  explicit Handler(clingodl_theory_t* t) : theory(t) {}
  bool on_model(Clingo::Model& model) override {
    Check(clingodl_on_model(theory, model.to_c()), "clingodl_on_model");
    return true;
  }
};

// A solution found: the clingo cost or the objective variable's value (raw, nullopt without an
// objective), the declared outputs and the literals that identify them.
struct Found {
  std::optional<long long> raw;
  json values;
  std::vector<std::string> literals;
};

class Search {
 public:
  Search(dcp::Model& model, Clock::time_point deadline)
      : model_(model), deadline_(deadline), control_({"0"}, Log) {
    Check(clingodl_register(theory_.theory, control_.to_c()), "clingodl_register");
    CheckLiterals(model.program_text());
    Add(model.program_text());
    Add(BOUNDS);
    control_.ground({{"base", {}}});
    if (model.objective() == dcp::Objective::Variable)
      variable_ = Clingo::parse_term(model.objective_variable().c_str());
    g_search_start = Clock::now();
  }

  // Prove the optimum and return an optimal model, or nullopt when there is no model. A problem
  // without an objective returns its first model. Reports each improving model as an incumbent.
  std::optional<Found> Optimum() {
    switch (model_.objective()) {
      case dcp::Objective::Variable: return OptimumVariable();
      case dcp::Objective::Cost: return OptimumCost();
      default: return First();
    }
  }

  // Keep only models with the optimal objective.
  void Pin(const std::optional<long long>& raw) {
    if (model_.objective() == dcp::Objective::Variable) {
      Assume("ub", *raw);
      Assume("lb", *raw);
    } else if (model_.objective() == dcp::Objective::Cost) {
      control_.configuration()["solve.opt_mode"] = ("enum," + std::to_string(*raw)).c_str();
    }
  }

  // Rule out the given solution and find another, or nullopt when there is none.
  std::optional<Found> Next(const std::vector<std::string>& literals) {
    std::string part = "block" + std::to_string(++blocked_);
    std::string nogood = "#program " + part + ".\n:- ";
    for (size_t k = 0; k < literals.size(); ++k) nogood += (k ? ", " : "") + literals[k];
    Add(nogood + ".");
    control_.ground({{part.c_str(), {}}});
    std::optional<Found> found;
    Solve([&](const Clingo::Model& m) {
      found = Read(m);
      return false;
    });
    return found;
  }

  // The problem's own objective value of a raw one: a maximised #maximize is stored negated by clingo.
  long long Report(long long raw) const {
    if (model_.objective() == dcp::Objective::Cost && !model_.minimizing()) return -raw;
    return raw;
  }

 private:
  void Add(const std::string& text) {
    Clingo::AST::ProgramBuilder builder{control_};
    Clingo::AST::parse_string(
        text.c_str(),
        [&](Clingo::AST::Node statement) {
          auto add = [](clingo_ast_t* ast, void* data) -> bool {
            try {
              clingo_ast_acquire(ast);  // the callback's reference is borrowed; Node takes over one
              static_cast<Clingo::AST::ProgramBuilder*>(data)->add(Clingo::AST::Node{ast});
              return true;
            } catch (...) {
              return false;
            }
          };
          Check(clingodl_rewrite_ast(theory_.theory, statement.to_c(), add, &builder), "clingodl_rewrite_ast");
        },
        Log);
  }

  // Run one solve call, handing each model to on_model while it is current; on_model returns false to stop.
  // Raises Stop when the budget runs out.
  template <class F>
  void Solve(F on_model) {
    Check(clingodl_prepare(theory_.theory, control_.to_c()), "clingodl_prepare");
    Handler handler(theory_.theory);
    auto handle = control_.solve(Clingo::SymbolicLiteralSpan{}, &handler, true, true);
    for (;;) {
      double left = std::chrono::duration<double>(deadline_ - Clock::now()).count();
      if (left <= 0 || !handle.wait(left)) {
        handle.cancel();
        throw Stop("timeout");
      }
      const Clingo::Model& model = handle.model();
      if (!model) break;
      if (!on_model(model)) {
        handle.cancel();
        break;
      }
      handle.resume();
    }
    handle.get();
  }

  // The declared outputs of the current model and the literals that pin them.
  Found Read(const Clingo::Model& model) {
    dcp::Solution solution(model, theory_.theory);
    Found found;
    found.values = json::object();
    for (const auto& [key, reader] : model_.outputs())
      found.values[key] = reader ? reader(solution) : solution.nested(Lowered(key), key);
    found.literals = solution.literals();
    return found;
  }

  std::optional<Found> First() {
    std::optional<Found> found;
    Solve([&](const Clingo::Model& m) {
      if (!m.cost().empty()) throw Stop("error", "The program has a #minimize/#maximize but the model states no objective");
      found = Read(m);
      return false;
    });
    return found;
  }

  std::optional<Found> OptimumCost() {
    std::optional<Found> best;
    // In clingo's optimisation mode the search ends when the last model is proven optimal.
    Solve([&](const Clingo::Model& m) {
      auto cost = m.cost();
      if (cost.size() != 1)
        throw Stop("error", "The objective must be one priority level of #minimize (or weak constraints) only, or of "
                            "#maximize only; clingo reports " + std::to_string(cost.size()) + " levels");
      best = Read(m);
      best->raw = cost[0];
      Incumbent(Report(cost[0]));
      return true;
    });
    return best;
  }

  long long VariableValue(const Clingo::Model& m) {
    if (!m.cost().empty())
      throw Stop("error", "The program has both a #minimize/#maximize and an objective variable; state one objective");
    size_t index = 0;
    std::string name = variable_->to_string();
    if (!clingodl_lookup_symbol(theory_.theory, variable_->to_c(), &index) ||
        !clingodl_assignment_has_value(theory_.theory, m.thread_id(), index))
      throw Stop("error", "The objective variable " + name + " occurs in no &diff constraint, so it has no value");
    clingodl_value_t value;
    clingodl_assignment_get_value(theory_.theory, m.thread_id(), index, &value);
    if (value.type != clingodl_value_type_int)
      throw Stop("error", "The objective variable " + name + " has a value that is not an integer");
    return value.int_number;
  }

  std::optional<Found> OptimumVariable() {
    std::optional<Found> best;
    for (;;) {
      std::optional<Found> found;
      Solve([&](const Clingo::Model& m) {
        long long value = VariableValue(m);
        found = Read(m);
        found->raw = value;
        return false;
      });
      if (!found) return best;
      best = found;
      Incumbent(*best->raw);
      Assume(model_.minimizing() ? "ub" : "lb", *best->raw + (model_.minimizing() ? -1 : 1));
    }
  }

  // Make `variable <= bound` (kind ub) or `variable >= bound` (kind lb) hold, instead of the previous bound of that kind.
  void Assume(const std::string& kind, long long bound) {
    std::string part = "bound_" + kind;
    if (active_.count(kind)) control_.assign_external(Bound(kind, active_[kind]), Clingo::TruthValue::False);
    if (!grounded_.count({kind, bound})) {
      control_.ground({{part.c_str(), {*variable_, Clingo::Number(static_cast<int>(bound))}}});
      grounded_.insert({kind, bound});
    }
    control_.assign_external(Bound(kind, bound), Clingo::TruthValue::True);
    active_[kind] = bound;
  }

  Clingo::Symbol Bound(const std::string& kind, long long bound) {
    return Clingo::Function(("bound_" + kind).c_str(), {*variable_, Clingo::Number(static_cast<int>(bound))});
  }

  dcp::Model& model_;
  Clock::time_point deadline_;
  Theory theory_;  // before the control: destroyed after it
  Clingo::Control control_;
  std::optional<Clingo::Symbol> variable_;
  int blocked_ = 0;
  std::set<std::pair<std::string, long long>> grounded_;
  std::map<std::string, long long> active_;
};

void Run(const json& request, Clock::time_point start) {
  double budget = request.at("execution_timeout").get<double>();
  // Finish a little before the runner's own timer so the status is ours.
  auto deadline = start + std::chrono::duration_cast<Clock::duration>(
                              std::chrono::duration<double>(std::max(0.1, budget - 0.3)));
  int limit = request.at("solution_limit");
  if (limit < 1) throw std::runtime_error("solution_limit must be positive");

  auto building = Clock::now();
  g_read_seconds = Seconds(start);
  std::unique_ptr<dcp::Model> model = dcp_make(request.at("instance"));
  if (model->outputs().empty()) throw std::runtime_error("Expected output dictionary");
  Search search(*model, deadline);
  g_build_seconds = Seconds(building);

  auto solution = search.Optimum();
  if (!solution) return Status("unsat");
  std::optional<long long> optimum = solution->raw;
  if (optimum) search.Pin(optimum);
  std::set<std::string> emitted;
  while (solution) {
    std::string key = solution->values.dump();
    if (emitted.insert(key).second) {
      json record = {{"type", "solution"}, {"values", solution->values}};
      if (optimum) record["objective"] = search.Report(*optimum);
      Record(record);
      if (static_cast<int>(emitted.size()) >= limit) return Status("limit");
    }
    solution = search.Next(solution->literals);
  }
  Status("complete");
}

}  // namespace

int main() {
  auto start = g_main_start = Clock::now();
  g_protocol = fdopen(dup(1), "w");
  if (g_protocol == nullptr) return 1;
  dup2(2, 1);
  try {
    json request;
    std::cin >> request;
    Run(request, start);
  } catch (const Stop& stop) {
    Status(stop.status, stop.what());
  } catch (const std::exception& error) {
    std::string detail;
    for (const auto& message : g_messages)
      if (message.find("error") != std::string::npos) detail += message + "\n";
    Status("error", detail + error.what());
  } catch (...) {
    Status("error", "unknown exception");
  }
  return 0;
}
