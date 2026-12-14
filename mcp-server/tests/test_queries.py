import os
import sys
import tempfile
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import queries  # noqa: E402


def fake_csv() -> str:
    rows = []
    for i, d in enumerate(pd.date_range("2024-01-01", periods=12, freq="MS")):
        rows.append({"bbl": f"10070{i:05d}", "sale_date": d, "neighborhood": "CHELSEA", "asset_class": "multifamily",
                     "building_class_category": "08 RENTALS - ELEVATOR APARTMENTS", "sale_price": 1000 * (40 + i) * 1000,
                     "gross_square_feet": 40_000, "flag_nominal": False, "flag_portfolio": False,
                     "flag_no_sqft": False, "flag_outlier": False, "flag_too_cheap": False, "valuation_ok": True, "numfloors": 8.0,
                     "bldgarea": 40000, "bldgclass": "D7", "year_built": 1925})
    rows.append({**rows[0], "bbl": "1007099999", "sale_price": 10, "flag_nominal": True, "valuation_ok": False})
    rows.append({**rows[0], "bbl": "1007088888", "sale_price": 400_000, "flag_too_cheap": True, "valuation_ok": False})
    rows.append({**rows[0], "bbl": "1007011001", "gross_square_feet": 0, "flag_no_sqft": True,
                 "valuation_ok": False, "numfloors": None, "bldgarea": None, "bldgclass": None})
    df = pd.DataFrame(rows)
    df["ppsf"] = (df["sale_price"] / df["gross_square_feet"]).where(df["valuation_ok"])
    path = os.path.join(tempfile.mkdtemp(), "sales.csv")
    df.to_csv(path, index=False)
    return path


class TestQueries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["CRE_SALES_CSV"] = fake_csv()
        queries.sales.cache_clear()

    def test_get_sale_flags_nominal(self):
        r = queries.get_sale("1007099999", "2024-01-01")
        rec = r["records"][0]
        self.assertFalse(rec["usable_for_ppsf"])
        self.assertTrue(any("deed transfer" in i for i in rec["issues"]))

    def test_get_sale_flags_too_cheap(self):
        r = queries.get_sale("1007088888", "2024-01-01")["records"][0]
        self.assertFalse(r["usable_for_ppsf"])
        self.assertTrue(any("partial interest" in i for i in r["issues"]))

    def test_get_sale_not_found(self):
        self.assertEqual(queries.get_sale("1007000000", "2020-01-01"), {"found": False})

    def test_input_validation(self):
        for bad in ("12345", "1007000000; drop", "../../etc"):
            with self.assertRaises(queries.QueryError):
                queries.get_sale(bad, "2024-01-01")
        with self.assertRaises(queries.QueryError):
            queries.get_sale("1007000000", "Jan 1")
        with self.assertRaises(queries.QueryError):
            queries.search_sales("CHELSEA", "castle", 2024)
        with self.assertRaises(queries.QueryError):
            queries.search_sales("ATLANTIS", "office", 2024)

    def test_search_market_only_and_limit(self):
        r = queries.search_sales("chelsea", "multifamily", 2024, limit=500)
        self.assertEqual(r["total"], 14)  # 12 valid + no-sqft + too-cheap row, nominal excluded
        self.assertLessEqual(r["returned"], queries.MAX_ROWS)

    def test_comps_abstains_when_thin(self):
        thin = queries.comps_median("CHELSEA", "multifamily", "2024-03-01")
        self.assertIsNone(thin["median_ppsf"])
        full = queries.comps_median("CHELSEA", "multifamily", "2025-01-01")
        self.assertEqual(full["n_comps"], 12)
        self.assertAlmostEqual(full["median_ppsf"], 1137.5)

    def test_building(self):
        self.assertEqual(queries.building("1007000003")["floors"], 8.0)
        self.assertIn("note", queries.building("1007011001"))


if __name__ == "__main__":
    unittest.main()
