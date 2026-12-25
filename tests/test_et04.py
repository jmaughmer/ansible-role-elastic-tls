import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


class ACMECSRResultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (ROOT / "tasks/letsencrypt_certificate.yml").read_text(encoding="utf-8")

        def walk(items):
            for task in items:
                yield task
                for section in ("block", "rescue", "always"):
                    yield from walk(task.get(section, []))

        cls.tasks = list(walk(yaml.safe_load(cls.text)))

    def test_csr_result_uses_the_modules_filename_contract(self):
        self.assertNotIn("_elastic_tls_csr.path", self.text)
        info = next(task for task in self.tasks if task.get("name", "").startswith("Read the CSR metadata"))
        self.assertEqual(info["community.crypto.openssl_csr_info"]["path"], "{{ _elastic_tls_csr.filename }}")
        self.assertEqual(info["when"], "_elastic_tls_csr.filename is defined")

    def test_both_acme_calls_require_and_consume_the_real_csr_artifact(self):
        calls = [task for task in self.tasks if "community.crypto.acme_certificate" in task]
        self.assertEqual(len(calls), 2)
        for call in calls:
            self.assertEqual(call["community.crypto.acme_certificate"]["csr"], "{{ _elastic_tls_csr.filename }}")
        self.assertEqual(calls[0]["when"], "_elastic_tls_csr.filename is defined")


if __name__ == "__main__":
    unittest.main()
