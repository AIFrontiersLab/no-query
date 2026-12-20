import json
from pathlib import Path
import unittest

from demo import decide


class PolicyTest(unittest.TestCase):
    def test_accept_block_and_missing_input(self):
        policy = json.loads(Path("policy.json").read_text())
        accepted, blocked, missing = json.loads(Path("sample.json").read_text())
        self.assertEqual(decide(accepted, policy), {"decision": "allow", "next": policy["operation"]})
        for request in (blocked, missing):
            with self.subTest(request=request):
                self.assertEqual(decide(request, policy), {"decision": "block", "next": policy["recovery"]})
