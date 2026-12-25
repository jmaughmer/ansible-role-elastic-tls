import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


class CAPairValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = yaml.safe_load((ROOT / "tasks/ca.yml").read_text(encoding="utf-8"))

    def task(self, name):
        return next(task for task in self.tasks if task.get("name") == name)

    def test_partial_pairs_fail_before_any_ca_material_is_generated(self):
        pair = self.task("Require a complete CA key and certificate pair")
        generate = self.task("Generate the CA private key")
        self.assertLess(self.tasks.index(pair), self.tasks.index(generate))
        self.assertIn(
            "_elastic_tls_ca_stat.results[0].stat.exists == _elastic_tls_ca_stat.results[1].stat.exists",
            pair["ansible.builtin.assert"]["that"],
        )
        self.assertIn("explicitly rotate/remove both CA files", pair["ansible.builtin.assert"]["fail_msg"])

    def test_existing_pair_is_compared_without_regenerating_the_key(self):
        key_info = self.task("Read the existing CA private key metadata")
        cert_info = self.task("Read the existing CA certificate metadata")
        validation = self.task("Validate the existing CA key pair and certificate constraints")
        self.assertEqual(key_info["community.crypto.openssl_privatekey_info"]["path"], "{{ elastic_tls_ca_privatekey_path }}")
        self.assertNotIn("community.crypto.openssl_privatekey", key_info)
        self.assertIs(key_info["failed_when"], False)
        self.assertEqual(cert_info["community.crypto.x509_certificate_info"]["path"], "{{ elastic_tls_ca_certificate_path }}")
        conditions = validation["ansible.builtin.assert"]["that"]
        self.assertTrue(any("public_key_fingerprints" in condition for condition in conditions))
        self.assertTrue(any("CA:TRUE" in condition for condition in conditions))
        self.assertLess(self.tasks.index(validation), self.tasks.index(self.task("Generate the CA private key")))


if __name__ == "__main__":
    unittest.main()
