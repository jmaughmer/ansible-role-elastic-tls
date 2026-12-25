import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


class CAExpiryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = yaml.safe_load((ROOT / "tasks/ca.yml").read_text(encoding="utf-8"))

    def task(self, name):
        return next(task for task in self.tasks if task.get("name") == name)

    def test_existing_ca_is_checked_at_the_leaf_renewal_window(self):
        info = self.task("Read the existing CA certificate metadata")
        self.assertEqual(
            info["community.crypto.x509_certificate_info"]["valid_at"],
            {"renew": "+{{ elastic_tls_renew_before_days }}d"},
        )
        expiry = self.task("Reject an expired or near-expiry CA")
        self.assertIn(
            "_elastic_tls_ca_cert_info.valid_at.renew | default(false) | bool",
            expiry["ansible.builtin.assert"]["that"],
        )
        self.assertIn("Renew or rotate the CA explicitly", expiry["ansible.builtin.assert"]["fail_msg"])
        self.assertLess(self.tasks.index(expiry), self.tasks.index(self.task("Issue each certificate")))

    def test_new_ca_does_not_require_existing_validity_metadata(self):
        expiry = self.task("Reject an expired or near-expiry CA")
        self.assertEqual(
            expiry["when"],
            [
                "_elastic_tls_ca_stat.results[0].stat.exists",
                "_elastic_tls_ca_stat.results[1].stat.exists",
            ],
        )


if __name__ == "__main__":
    unittest.main()
