import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "AgroPrint.py"


def load_calculation_namespace():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    selected_functions = {
        "calcular_emisiones_n2o_fertilizantes_desglosado",
        "calcular_emisiones_fertilizantes",
        "calcular_emisiones_residuos",
        "calcular_emisiones_quema_residuos",
        "calcular_emisiones_compostaje",
        "escalar_detalle_residuos",
    }
    body = []
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.end_lineno < 404:
            body.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in selected_functions:
            body.append(node)

    module = ast.Module(body=body, type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {}
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace


class CalculationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ns = load_calculation_namespace()

    def test_custom_n_percentage_is_used_for_inorganic_fertilizer(self):
        calc = self.ns["calcular_emisiones_fertilizantes"]
        fert_data = {
            "fertilizantes": [
                {
                    "tipo": "Urea",
                    "origen": "Unión Europea",
                    "cantidad": 100,
                    "N": 10,
                    "es_organico": False,
                    "fe_personalizado": None,
                }
            ]
        }

        _, _, n2o_directo, n2o_indirecto, desglose = calc(fert_data, 2)

        expected_direct = 100 * 0.10 * 2 * 0.01 * (44 / 28) * 273
        expected_indirect = (
            (100 * 0.10 * 2 * 0.15 * 0.01)
            + (100 * 0.10 * 2 * 0.24 * 0.011)
        ) * (44 / 28) * 273

        self.assertAlmostEqual(n2o_directo, expected_direct)
        self.assertAlmostEqual(n2o_indirecto, expected_indirect)
        self.assertAlmostEqual(desglose[0]["emision_n2o_directa"], expected_direct)
        self.assertAlmostEqual(desglose[0]["emision_n2o_indirecta"], expected_indirect)

    def test_desglosado_uses_custom_n_percentage(self):
        calc = self.ns["calcular_emisiones_n2o_fertilizantes_desglosado"]
        fertilizantes = [
            {
                "tipo": "Urea",
                "origen": "Unión Europea",
                "cantidad": 100,
                "N": 10,
                "es_organico": False,
            }
        ]

        _, total_n_aplicado, _, _ = calc(fertilizantes, 2)

        self.assertAlmostEqual(total_n_aplicado, 20)

    def test_residue_detail_scaling_matches_multiyear_total(self):
        scale = self.ns["escalar_detalle_residuos"]
        detalle = {
            "Compostaje": {"biomasa": 100, "emisiones": 50},
            "Retiro del campo": {"biomasa": 25, "emisiones": 0},
        }

        scaled = scale(detalle, 3)

        self.assertEqual(scaled["Compostaje"]["biomasa"], 300)
        self.assertEqual(scaled["Compostaje"]["emisiones"], 150)
        self.assertEqual(scaled["Retiro del campo"]["biomasa"], 75)
        self.assertEqual(scaled["Retiro del campo"]["emisiones"], 0)


if __name__ == "__main__":
    unittest.main()
