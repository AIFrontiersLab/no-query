import unittest
from unittest.mock import patch

from desk import ROOT, evaluate


class GuardTests(unittest.TestCase):
    @patch("desk.Index")
    def test_no_index_for_missing_input(self, index):
        invalid = [None, False, 0, ["mail"], {}, "", " \t\n\u2003"]
        requests = [{}] + [{"input": value, "input_present": True} for value in invalid]
        results = evaluate(requests, ROOT, 1)
        index.assert_not_called()
        for number, result in enumerate(results, 1):
            self.assertEqual(result, {"ticket": number, "decision": "block",
                                      "next": "request missing input"})

    @patch("desk.Index")
    def test_reuse_index_but_check_every_ticket(self, index):
        from unittest.mock import call
        index.return_value.search.return_value = {}
        evaluate([{"input": "mail"}, {}, {"input": "login"}], ROOT, 2)
        index.assert_called_once_with(ROOT)
        self.assertEqual(index.return_value.search.call_args_list,
                         [call("mail", 2), call("login", 2)])

    def test_punctuation_is_present(self):
        result, = evaluate([{"input": "!!!"}], ROOT / "runbooks", 1)
        self.assertEqual(result["decision"], "allow")
        self.assertEqual(result["terms"], [])
        self.assertEqual(result["hits"], [])
