"""The pure-Python parts of the groundfox_fox runner (dcp_fox.py): the structure block a model
serialises its data with, and reading solutions back. No groundfox binary is needed."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solvers" / "groundfox" / "fox"))
import dcp_fox  # noqa: E402


class StructureBlock(unittest.TestCase):
    def test_relations_propositions_and_domain(self):
        block = dcp_fox.structure_block({"Val": range(1, 3), "Edge": [(0, 1), [1, 2]], "Big": True,
                                         "Off": False, "Empty": [], "domain": ["a"]})
        self.assertEqual(block, "structure {\n    domain = { a ; 1 ; 2 ; 0 }\n    Val = { 1 ; 2 }\n"
                                "    Edge = { (0,1) ; (1,2) }\n    Big = true\n    Off = false\n"
                                "    Empty = {}\n}\n")

    def test_deterministic_and_duplicates_dropped(self):
        data = {"R": [(1, 2), (1, 2), (0, 0)]}
        self.assertEqual(dcp_fox.structure_block(data), dcp_fox.structure_block(dict(data)))
        self.assertIn("R = { (1,2) ; (0,0) }", dcp_fox.structure_block(data))

    def test_elements_are_non_negative_integers_or_names(self):
        for bad in (-1, True, 1.5, "1a", "has space", None):
            with self.assertRaisesRegex(dcp_fox.ModelError, "not a FOX element"):
                dcp_fox.structure_block({"R": [bad]})
        self.assertIn("R = { neg1 ; red }", dcp_fox.structure_block({"R": ["neg1", "red"]}))

    def test_other_errors(self):
        with self.assertRaisesRegex(dcp_fox.ModelError, "tuples of length 2 and 1"):
            dcp_fox.structure_block({"R": [(0, 1), (2,)]})
        with self.assertRaisesRegex(dcp_fox.ModelError, "iterable of tuples"):
            dcp_fox.structure_block({"R": 5})
        with self.assertRaisesRegex(dcp_fox.ModelError, "domain is empty"):
            dcp_fox.structure_block({"R": []})
        with self.assertRaisesRegex(dcp_fox.ModelError, "not a symbol name"):
            dcp_fox.structure_block({"1R": [0]})


class Reading(unittest.TestCase):
    FOX = ("invocabulary { Val/1 } outvocabulary { queens/2 // comment\n aux/1 } theory { }\n"
           "structure { domain = { 0 } }")

    def found(self, true_vars=(1, 2, 3)):
        atoms = {"queens(0,2)": 1, "queens(1,0)": 2, "queens(1,1)": 3, "aux(5)": 4}
        return dcp_fox.out_atoms(atoms, dcp_fox.out_predicates(self.FOX)), set(true_vars)

    def test_out_predicates_read_names_only(self):
        self.assertEqual(dcp_fox.out_predicates(self.FOX), {"queens", "aux"})

    def test_default_reading_nests_indices_and_takes_the_last_argument_as_value(self):
        found, truth = self.found((1, 2))
        self.assertEqual(dcp_fox.read(found, truth, ["queens"]), {"queens": [2, 0]})

    def test_two_values_gap_and_empty_are_errors(self):
        found, truth = self.found()
        with self.assertRaisesRegex(dcp_fox.ModelError, "two true values"):
            dcp_fox.read(found, truth, ["queens"])
        found, truth = self.found((2,))
        with self.assertRaisesRegex(dcp_fox.ModelError, "contiguous"):
            dcp_fox.read(found, truth, ["queens"])
        found, truth = self.found(())
        with self.assertRaisesRegex(dcp_fox.ModelError, "no true atom"):
            dcp_fox.read(found, truth, ["queens"])

    def test_non_integer_values_need_an_output_function(self):
        found = dcp_fox.out_atoms({"x(neg1)": 1}, {"x"})
        with self.assertRaisesRegex(dcp_fox.ModelError, "output\\(atoms\\)"):
            dcp_fox.read(found, {1}, ["x"])

    def test_output_function_decodes_and_must_return_the_declared_outputs(self):
        found = dcp_fox.out_atoms({"x(neg1)": 1, "x_digits(0,1)": 2, "x_digits(1,2)": 3}, {"x", "x_digits"})

        def output(atoms):
            sign = -1 if atoms["x"] == [("neg1",)] else 1
            return {"x": sign, "n": sum(int(d) * 10 ** int(p) for p, d in atoms["x_digits"])}

        self.assertEqual(dcp_fox.read(found, {1, 2, 3}, ["x", "n"], output), {"x": -1, "n": 21})
        with self.assertRaisesRegex(dcp_fox.ModelError, "exactly the outputs"):
            dcp_fox.read(found, {1, 2, 3}, ["x"], output)


if __name__ == "__main__":
    unittest.main()
