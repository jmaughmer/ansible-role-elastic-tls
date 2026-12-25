import os
import subprocess
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


class MoleculeSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario = yaml.safe_load((ROOT / "molecule/default/molecule.yml").read_text(encoding="utf-8"))

    def test_vmids_fail_closed_and_destroy_steps_are_removed(self):
        self.assertNotIn("destroy", self.scenario["scenario"]["test_sequence"])
        for index, platform in enumerate(self.scenario["platforms"]):
            expected = "${LAB_VMID_%d:?LAB_VMID_%d is required; use mlab on the control CT}" % (index, index)
            self.assertEqual(platform["newid"], expected)
            unset = subprocess.run(
                ["bash", "-c", f"unset LAB_VMID_{index}; printf '%s\\n' {expected}"],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(unset.returncode, 0)
            environment = os.environ.copy()
            environment[f"LAB_VMID_{index}"] = str(9400 + index)
            supplied = subprocess.run(
                ["bash", "-c", f"printf '%s\\n' {expected}"],
                env=environment,
                capture_output=True,
                text=True,
            )
            self.assertEqual(supplied.returncode, 0, supplied.stderr)
            self.assertEqual(supplied.stdout.strip(), str(9400 + index))

    def test_readme_has_only_the_mlab_runbook(self):
        molecule = (ROOT / "molecule/default/molecule.yml").read_text(encoding="utf-8")
        for old_id in ("9260", "9261", "9262"):
            self.assertNotIn(old_id, molecule)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("direct `molecule test`", readme)
        self.assertIn("invocation is prohibited", readme)
        self.assertIn("/root/labnet/mlab test -s default", readme)
        command_lines = [
            line.strip()
            for line in readme.splitlines()
            if line.strip().startswith(("molecule ", "LAB_TEMPLATE="))
        ]
        self.assertFalse(any(line.startswith("molecule ") for line in command_lines))
        self.assertFalse(any(" molecule test" in line for line in command_lines))


if __name__ == "__main__":
    unittest.main()
