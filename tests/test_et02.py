import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


class CAPassphraseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = yaml.safe_load((ROOT / "tasks/ca.yml").read_text(encoding="utf-8"))
        cls.defaults = yaml.safe_load((ROOT / "defaults/main.yml").read_text(encoding="utf-8"))

    def test_new_ca_requires_a_vaulted_passphrase_before_package_or_key_work(self):
        task = next(task for task in self.tasks if task.get("name") == "Require a passphrase when creating a new CA")
        assert_task = task["ansible.builtin.assert"]
        self.assertIn("elastic_tls_ca_passphrase | length > 0", assert_task["that"])
        self.assertIn("Ansible Vault", assert_task["fail_msg"])
        self.assertEqual(
            task["when"],
            [
                "not _elastic_tls_ca_stat.results[0].stat.exists",
                "not _elastic_tls_ca_stat.results[1].stat.exists",
            ],
        )
        self.assertLess(self.tasks.index(task), self.tasks.index(next(t for t in self.tasks if t.get("name") == "Install the cryptography library on the CA host")))

    def test_existing_unencrypted_ca_is_a_documented_migration_exception(self):
        self.assertEqual(self.defaults["elastic_tls_ca_passphrase"], "")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("Required for a new CA", readme)
        self.assertIn("existing unencrypted CA during migration", readme)


if __name__ == "__main__":
    unittest.main()
