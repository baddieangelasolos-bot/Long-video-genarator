"""Apps Script auto-deploy: the workflow file and the deployment picker.
Run: python -m unittest tests.test_deploy_workflow"""
import re
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps-script"))
import pick_deployment as pd  # noqa: E402

CLASP = """2 Deployments.
- AKfycbzHEADHEADHEADHEADHEADHEADHEADHEADHEADHEAD @HEAD
- AKfycbyWEBAPPWEBAPPWEBAPPWEBAPPWEBAPPWEBAPP_x-1 @7 - Web app v7
"""


class TestPicker(unittest.TestCase):
    def test_single_versioned_deployment(self):
        self.assertEqual(pd.pick(CLASP), "AKfycbyWEBAPPWEBAPPWEBAPPWEBAPPWEBAPPWEBAPP_x-1")

    def test_secret_wins(self):
        self.assertEqual(pd.pick(CLASP, " AKfycbOWN "), "AKfycbOWN")

    def test_none_or_several_is_an_error(self):
        with self.assertRaises(ValueError):
            pd.pick("1 Deployment.\n- AKfycbH @HEAD\n")
        with self.assertRaises(ValueError):
            pd.pick(CLASP + "- AKfycbother @3 - old\n")


class TestWorkflow(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / ".github" / "workflows" / "deploy_apps_script.yml").read_text()
        self.y = yaml.safe_load(self.text)

    def test_triggers_and_permissions(self):
        on = self.y.get("on") or self.y.get(True)
        self.assertEqual(on["push"]["branches"], ["main"])
        self.assertIn("apps-script/**", on["push"]["paths"])
        self.assertIn("workflow_dispatch", on)
        self.assertEqual(self.y["permissions"], {"contents": "read"})

    def test_tests_run_before_the_push_and_secrets_only_come_from_secrets(self):
        names = [s.get("name", s.get("run", "")) for s in self.y["jobs"]["deploy"]["steps"]]
        self.assertLess(names.index("Test the Apps Script code first"), names.index("Push the code to the Apps Script project"))
        self.assertIn("secrets.CLASPRC_JSON", self.text)
        self.assertIn("secrets.SCRIPT_ID", self.text)
        self.assertIsNone(re.search(r"github_pat_|ghp_|AKfycb[A-Za-z0-9_-]{20,}|1//0[A-Za-z0-9_-]{20,}", self.text))

    def test_the_code_file_exists_and_is_the_only_copy(self):
        self.assertTrue((ROOT / "apps-script" / "Code.gs").exists())
        self.assertFalse((ROOT / "docs" / "Code_v2_upload.gs").exists())


if __name__ == "__main__":
    unittest.main()
