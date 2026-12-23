import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scopes  # noqa: E402

try:
    import server
except ImportError:
    server = None


class TestScopes(unittest.TestCase):
    def test_market_has_no_single_records(self):
        tools = scopes.granted("market")
        self.assertIn("cre_comps_median", tools)
        self.assertFalse(set(tools) & set(scopes.SCOPES["records"]))

    def test_empty_means_nothing(self):
        self.assertEqual(scopes.granted(""), [])

    def test_unknown_scope_stops(self):
        with self.assertRaises(SystemExit):
            scopes.granted("market,admin")

    @unittest.skipUnless(server, "mcp not installed")
    def test_server_registers_only_granted_tools(self):
        import asyncio
        for value in ("market", "records", "market,records", ""):
            listed = asyncio.run(server.build(value).list_tools())
            self.assertEqual({t.name for t in listed}, set(scopes.granted(value)))

    @unittest.skipUnless(server, "mcp not installed")
    def test_every_scoped_tool_exists(self):
        for tools in scopes.SCOPES.values():
            for name in tools:
                self.assertTrue(callable(getattr(server, name)))


if __name__ == "__main__":
    unittest.main()
