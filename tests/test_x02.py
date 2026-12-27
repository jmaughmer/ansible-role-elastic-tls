import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


class PrepareDNSTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plays = yaml.safe_load((ROOT / "molecule/default/prepare.yml").read_text(encoding="utf-8"))
        cls.tasks = [task for play in plays for task in play.get("tasks", [])]
        cls.dns = next(task for task in cls.tasks if task.get("name") == "Point resolv.conf at a verified DHCP DNS resolver")
        cls.prime = next(task for task in cls.tasks if task.get("name") == "Prime DNS and package metadata")

    @staticmethod
    def executable(path, content):
        path.write_text(content, encoding="utf-8")
        path.chmod(0o755)

    def run_dns(self, dhcp_dns, working_dns, initial_dns, nmcli=True, resolvectl_dns="", system_dns=""):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            resolv = root / "resolv.conf"
            resolv.write_text("nameserver %s\n" % initial_dns, encoding="utf-8")
            system_resolv = root / "system-resolv.conf"
            if system_dns:
                system_resolv.write_text("nameserver %s\n" % system_dns, encoding="utf-8")
            self.executable(
                fake_bin / "ip",
                "#!/bin/sh\nprintf 'default via 192.0.2.1 dev %s\\n' \"${MOCK_IFACE:-eth9}\"\n",
            )
            if nmcli:
                self.executable(
                    fake_bin / "nmcli",
                    "#!/bin/sh\nif [ -n \"${MOCK_DHCP_DNS:-}\" ]; then\n  printf 'IP4.DNS:%s\\n' \"$MOCK_DHCP_DNS\"\nfi\n",
                )
            if resolvectl_dns:
                self.executable(
                    fake_bin / "resolvectl",
                    "#!/bin/sh\nprintf 'Link %s: %s\\n' \"$2\" \"$MOCK_RESOLCTL_DNS\"\n",
                )
            self.executable(
                fake_bin / "getent",
                "#!/bin/sh\nresolver=$(awk '/^nameserver/{print $2; exit}' \"$MOCK_RESOLV\")\n[ -n \"$resolver\" ] && [ \"$resolver\" = \"$MOCK_WORKING_DNS\" ]\n",
            )
            environment = os.environ.copy()
            environment.update(
                {
                    "PATH": str(fake_bin) + ":/usr/bin:/bin",
                    "MOCK_DHCP_DNS": dhcp_dns,
                    "MOCK_WORKING_DNS": working_dns,
                    "MOCK_RESOLV": str(resolv),
                    "MOCK_IFACE": "eth9",
                    "MOCK_RESOLCTL_DNS": resolvectl_dns,
                }
            )
            script = self.dns["ansible.builtin.raw"].replace("/etc/resolv.conf", str(resolv))
            script = script.replace("/run/systemd/resolve/resolv.conf", str(system_resolv))
            result = subprocess.run(
                ["/bin/bash", "-c", script],
                env=environment,
                capture_output=True,
                text=True,
                timeout=10,
            )
            return result, resolv.read_text(encoding="utf-8")

    def run_prime(self, package_manager):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            log = root / "packages.log"
            self.executable(fake_bin / "getent", "#!/bin/sh\nexit 0\n")
            for manager in ("dnf", "apt-get"):
                self.executable(
                    fake_bin / manager,
                    "#!/bin/sh\nprintf '%s\\n' '" + manager + "' >> \"$MOCK_PACKAGE_LOG\"\nexit 0\n",
                )
            if package_manager == "apt-get":
                (fake_bin / "dnf").unlink()
            environment = os.environ.copy()
            environment.update({"PATH": str(fake_bin) + ":/usr/bin:/bin", "MOCK_PACKAGE_LOG": str(log)})
            result = subprocess.run(
                ["/bin/bash", "-c", self.prime["ansible.builtin.raw"]],
                env=environment,
                capture_output=True,
                text=True,
                timeout=10,
            )
            return result, log.read_text(encoding="utf-8") if log.exists() else ""

    def test_dhcp_resolver_is_preferred_on_the_default_interface(self):
        result, contents = self.run_dns("192.0.2.2", "192.0.2.2", "192.0.2.1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("nameserver 192.0.2.2", contents)
        self.assertNotIn("nameserver 192.0.2.1", contents)
        self.assertIn("device show \"$iface\"", self.dns["ansible.builtin.raw"])
        self.assertNotIn("${dns:-$gw}", self.dns["ansible.builtin.raw"])

    def test_gateway_fallback_requires_a_working_probe_and_restores_on_failure(self):
        result, contents = self.run_dns("", "192.0.2.1", "192.0.2.2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("nameserver 192.0.2.1", contents)

        result, contents = self.run_dns("192.0.2.2", "192.0.2.254", "10.90.0.9")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("nameserver 10.90.0.9", contents)
        self.assertNotIn("nameserver 192.0.2.1", contents)

    def test_package_prime_is_guarded_and_mocked(self):
        self.assertIn("command -v dnf", self.prime["ansible.builtin.raw"])
        self.assertIn("command -v apt-get", self.prime["ansible.builtin.raw"])
        result, log = self.run_prime("dnf")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(log.strip(), "dnf")
        result, log = self.run_prime("apt-get")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(log.strip(), "apt-get")

    def test_topology_assertion_matches_the_mlab_contract(self):
        topology = next(
            task for task in self.tasks
            if task.get("name") == "Assert a single-NIC guest with global IPv4 connectivity"
        )
        self.assertIn("regex_findall('link/ether')", topology["ansible.builtin.assert"]["that"][0])
        self.assertIn("inet (?!127[.])", topology["ansible.builtin.assert"]["that"][1])
        self.assertIn("^default ", topology["ansible.builtin.assert"]["that"][2])
        molecule = (ROOT / "molecule/default/molecule.yml").read_text(encoding="utf-8")
        self.assertNotIn("10.90.0.", molecule)
        self.assertNotIn("bridge=vmbr0,tag=10", molecule)


if __name__ == "__main__":
    unittest.main()
