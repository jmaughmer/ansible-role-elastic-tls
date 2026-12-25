import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


class CheckModePublicationTests(unittest.TestCase):
    def test_publication_is_empty_in_check_mode_and_unchanged_in_normal_mode(self):
        tasks = yaml.safe_load((ROOT / "tasks/main.yml").read_text(encoding="utf-8"))
        publish = next(task for task in tasks if task.get("name") == "Publish the issued certificates")
        self.assertIn("[] if ansible_check_mode else _elastic_tls_published", publish["ansible.builtin.set_fact"]["elastic_tls_ssl_certificates"])

        with tempfile.TemporaryDirectory() as temporary:
            temporary = Path(temporary)
            (temporary / "publish.yml").write_text(yaml.safe_dump([publish], sort_keys=False), encoding="utf-8")
            play = [
                {
                    "hosts": "localhost",
                    "gather_facts": False,
                    "vars": {
                        "_elastic_tls_published": [
                            {"name": "fixture", "certificate": {"path": "/fixture.crt"}}
                        ]
                    },
                    "tasks": [
                        {"include_tasks": str(temporary / "publish.yml")},
                        {
                            "name": "Check the mocked publication result",
                            "ansible.builtin.assert": {
                                "that": [
                                    "(elastic_tls_ssl_certificates | length == 0) == (ansible_check_mode | bool)",
                                    "(elastic_tls_ssl_certificates | length > 0) == (not ansible_check_mode)",
                                ]
                            },
                        },
                    ],
                }
            ]
            playbook = temporary / "playbook.yml"
            playbook.write_text(yaml.safe_dump(play, sort_keys=False), encoding="utf-8")
            for extra in ([], ["--check"]):
                result = subprocess.run(
                    ["ansible-playbook", "-i", "localhost,", "-c", "local", *extra, str(playbook)],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
