#pragma once
// Header for clingo-dl submissions. A submission starts with #include "dcp.h",
// defines a class derived from dcp::Model, and ends with DCP_MODEL(Class).
// The model's constructor adds the ASP program (with &diff difference
// constraints) as text and declares the outputs and the objective; the driver
// owns the clingo control, the clingo-dl theory, grounding, solving and printing.
#include <clingo-dl.h>
#include <clingo.hh>

#include <nlohmann/json.hpp>

#include <cstddef>
#include <functional>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using nlohmann::json;

namespace dcp {

// A model of the program as an output reader sees it: its shown atoms and the integer
// assignment of the difference-logic variables. Whatever a reader looks at becomes the
// identity of the solution: the driver rules out those atoms and values to find the
// next solution.
class Solution {
 public:
  // The driver builds one per model, while the model is current.
  Solution(const Clingo::Model& model, clingodl_theory_t* theory) {
    for (const auto& symbol : model.symbols(Clingo::ShowType::Shown)) shown_.push_back(symbol);
    size_t index = 0;
    clingodl_assignment_begin(theory, model.thread_id(), &index);
    while (clingodl_assignment_next(theory, model.thread_id(), &index)) {
      clingodl_value_t value;
      clingodl_assignment_get_value(theory, model.thread_id(), index, &value);
      Clingo::Symbol variable(clingodl_get_symbol(theory, index));
      if (value.type != clingodl_value_type_int)
        throw std::runtime_error("The variable " + variable.to_string() + " has a value that is not an integer");
      assigned_.emplace_back(variable, value.int_number);
    }
  }

  // The shown atoms whose predicate is `name`, in the model's order.
  std::vector<Clingo::Symbol> atoms(const std::string& name) const {
    std::vector<Clingo::Symbol> found;
    for (const auto& symbol : shown_)
      if (symbol.type() == Clingo::SymbolType::Function && symbol.name() == name) {
        found.push_back(symbol);
        literals_.push_back(symbol.to_string());
      }
    return found;
  }

  // The value of one difference-logic variable, e.g. value("makespan") or value("start(3)").
  // Throws when no constraint of the model has given it a value.
  int value(const Clingo::Symbol& variable) const {
    for (const auto& [symbol, number] : assigned_)
      if (symbol == variable) {
        literals_.push_back("&diff { " + symbol.to_string() + " - 0 } = " + std::to_string(number));
        return number;
      }
    throw std::runtime_error("The variable " + variable.to_string() + " has no value: it occurs in no &diff constraint");
  }
  int value(const std::string& variable) const { return value(Clingo::parse_term(variable.c_str())); }

  // The difference-logic variables named `name`, with any arguments, and their values.
  std::vector<std::pair<Clingo::Symbol, int>> variables(const std::string& name) const {
    std::vector<std::pair<Clingo::Symbol, int>> found;
    for (const auto& entry : assigned_)
      if (entry.first.type() == Clingo::SymbolType::Function && entry.first.name() == name) {
        found.push_back(entry);
        literals_.push_back("&diff { " + entry.first.to_string() + " - 0 } = " + std::to_string(entry.second));
      }
    return found;
  }

  // The output `predicate` as a nested JSON list, from the shown atoms predicate(i, ..., value)
  // or from the variables predicate(i, ...), whichever the program has. The indices must be
  // 0-based and contiguous; a value is an integer or true/false. This is what output(name)
  // without a reader calls.
  json nested(const std::string& predicate, const std::string& key) const {
    std::vector<std::pair<std::vector<int>, json>> entries;
    auto shown = atoms(predicate);
    auto assigned = variables(predicate);
    if (!shown.empty() && !assigned.empty())
      throw std::runtime_error("Declared output '" + key + "' is both a shown atom " + predicate +
                               "/N and a difference-logic variable; use one carrier");
    if (shown.empty() && assigned.empty())
      throw std::runtime_error("The program shows no " + predicate + "/N atoms and has no difference-logic variable " +
                               predicate + "(...) for declared output '" + key + "'");
    for (const auto& symbol : shown) {
      auto arguments = symbol.arguments();
      if (arguments.empty())
        throw std::runtime_error("Declared output '" + key + "' is shown as " + symbol.to_string() +
                                 ", which has no index or value");
      std::vector<int> indices;
      for (size_t k = 0; k + 1 < arguments.size(); ++k) indices.push_back(arguments[k].number());
      auto last = arguments.back();
      json leaf;
      if (last.type() == Clingo::SymbolType::Number) leaf = last.number();
      else if (last.to_string() == "true") leaf = true;
      else if (last.to_string() == "false") leaf = false;
      else throw std::runtime_error("Declared outputs must be integers or true/false; got " + last.to_string());
      entries.emplace_back(indices, leaf);
    }
    for (const auto& [symbol, number] : assigned) {
      std::vector<int> indices;
      bool all_numbers = true;
      for (const auto& argument : symbol.arguments()) {
        if (argument.type() != Clingo::SymbolType::Number) all_numbers = false;
        else indices.push_back(argument.number());
      }
      if (all_numbers) entries.emplace_back(indices, number);
    }
    if (entries.empty()) throw std::runtime_error("Declared output '" + key + "' has no entries");
    for (const auto& entry : entries)
      if (entry.first.size() != entries[0].first.size())
        throw std::runtime_error("Output '" + key + "' mixes arities");
    return nest(entries, 0, key);
  }

  const std::vector<std::string>& literals() const { return literals_; }

 private:
  using Entries = std::vector<std::pair<std::vector<int>, json>>;

  static json nest(const Entries& entries, size_t depth, const std::string& key) {
    if (depth == entries[0].first.size()) {
      if (entries.size() != 1) throw std::runtime_error("Output '" + key + "' has several values but no index");
      return entries[0].second;
    }
    std::map<int, Entries> groups;
    for (const auto& entry : entries) groups[entry.first[depth]].push_back(entry);
    json list = json::array();
    int expected = 0;
    for (const auto& [position, group] : groups) {
      if (position != expected++)
        throw std::runtime_error("Output '" + key + "' indices must be 0-based and contiguous");
      list.push_back(nest(group, depth + 1, key));
    }
    return list;
  }

  std::vector<Clingo::Symbol> shown_;
  std::vector<std::pair<Clingo::Symbol, int>> assigned_;
  mutable std::vector<std::string> literals_;
};

using Reader = std::function<json(const Solution&)>;

enum class Objective { None, Variable, Cost };

// Base class of every submission. The constructor adds the program, registers the outputs
// and states the objective; the driver reads them back through the accessors below.
class Model {
 public:
  virtual ~Model() = default;

  // Add program text: facts, rules, &diff constraints, #show, #minimize. All calls make one
  // program, grounded as the base part. Do not write `#program` lines or a `#theory` block.
  void program(const std::string& text) { program_ += text + "\n"; }

  // Declare an output by the name the brief gives. Without a reader it is rebuilt from the
  // shown atoms name(i, ..., value) or the variables name(i, ...), the first letter (after any
  // underscores) lowered because an atom cannot start with a capital. With a reader the model
  // returns the JSON value itself from the Solution.
  void output(const std::string& name) { outputs_.emplace_back(name, nullptr); }
  void output(const std::string& name, Reader reader) { outputs_.emplace_back(name, std::move(reader)); }

  // The objective is one of: a difference-logic variable, minimised or maximised by the driver
  // (clingo-dl has no optimiser of its own), or the cost of the program's #minimize / #maximize
  // statements (one priority level), optimised by clingo. A variable is a term: "makespan",
  // "cost(0)". Call at most one of them, once.
  void minimize_variable(const std::string& variable) { set_objective(Objective::Variable, true, variable); }
  void maximize_variable(const std::string& variable) { set_objective(Objective::Variable, false, variable); }
  void minimize_cost() { set_objective(Objective::Cost, true, ""); }
  void maximize_cost() { set_objective(Objective::Cost, false, ""); }

  const std::string& program_text() const { return program_; }
  const std::vector<std::pair<std::string, Reader>>& outputs() const { return outputs_; }
  Objective objective() const { return objective_; }
  bool minimizing() const { return minimizing_; }
  const std::string& objective_variable() const { return variable_; }

 private:
  void set_objective(Objective kind, bool minimizing, const std::string& variable) {
    if (objective_ != Objective::None) throw std::runtime_error("The objective was already set");
    objective_ = kind;
    minimizing_ = minimizing;
    variable_ = variable;
  }

  std::string program_;
  std::vector<std::pair<std::string, Reader>> outputs_;
  Objective objective_ = Objective::None;
  bool minimizing_ = true;
  std::string variable_;
};

}  // namespace dcp

// The function the driver calls, defined by DCP_MODEL(M): `M` has a constructor from the instance.
std::unique_ptr<dcp::Model> dcp_make(const json& instance);

#define DCP_MODEL(M) \
  std::unique_ptr<dcp::Model> dcp_make(const json& instance) { return std::make_unique<M>(instance); }
