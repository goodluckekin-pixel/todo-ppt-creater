import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/todo_preflight.py"


class PreflightTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.adapter = self.root / "service.py"

    def check(self, *arguments):
        environment = {**os.environ, "TODO_PPT_RUNTIME": str(self.root / "cache"),
                       "TODO_PPT_RELEASE_MANIFEST": ""}
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--service", str(self.adapter), *map(str, arguments)],
            capture_output=True, encoding="utf-8", env=environment, check=True,
        )
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_first_use_checks_version_and_new_sessions_reuse_it_for_24_hours(self):
        release = self.root / "release.json"
        release.write_text('{"version":"9.0.0"}', encoding="utf-8")
        args = ("--release-manifest", release)
        first = self.check(*args)["update"]
        self.assertEqual(first["status"], "available")
        self.assertFalse(first["cached"])
        release.write_text('{"version":"0.0.1"}', encoding="utf-8")
        second = self.check(*args)["update"]
        self.assertEqual(second["remote_version"], "9.0.0")
        self.assertTrue(second["cached"])

        cache = self.root / "cache" / "update.json"
        state = json.loads(cache.read_text(encoding="utf-8"))
        state["last_attempt"] -= 24 * 60 * 60
        cache.write_text(json.dumps(state), encoding="utf-8")
        third = self.check(*args)["update"]
        self.assertEqual(third["status"], "up_to_date")
        self.assertFalse(third["cached"])

    def test_unavailable_release_does_not_block_and_retries_after_interval(self):
        release = self.root / "missing.json"
        args = ("--release-manifest", release)
        first = self.check(*args)
        self.assertEqual(first["update"]["status"], "unavailable")
        self.assertFalse(first["update"]["cached"])
        self.assertEqual(first["login"]["status"], "adapter_missing")
        release.write_text('{"version":"9.0.0"}', encoding="utf-8")
        second = self.check(*args)
        self.assertEqual(second["update"]["status"], "unavailable")
        self.assertTrue(second["update"]["cached"])

    def test_login_locally_reports_credentials_and_cloud_reports_verification(self):
        self.adapter.write_text(
            """print("adapter diagnostic")
def settings_snapshot():
    return {"platform_plain": True, "platform_expired": False, "signin_plain": True}

def check_platform_key(timeout):
    print("signed-in account details")
    return True, False, None
""",
            encoding="utf-8",
        )
        self.assertEqual(self.check()["login"], {"status": "credentials_present"})
        self.assertEqual(self.check("--cloud")["login"], {"status": "verified"})

        with self.adapter.open("a", encoding="utf-8") as stream:
            stream.write("\ndef check_platform_key(timeout):\n    return False, True, 'rejected'\n")
        self.assertEqual(self.check("--cloud")["login"], {"status": "refresh_needed"})

    def test_environment_reports_python_dependencies_and_editppt_cli(self):
        payload = self.check()
        env = payload["environment"]
        self.assertIn(env["status"], ("ready", "action_required"))
        self.assertEqual(env["python"]["required"], ">=3.10")
        self.assertIsNotNone(env["python"]["version"])
        self.assertTrue(env["python"]["interpreter"])
        self.assertEqual(env["dependencies"]["requirements_file"], "core/ppt-master/requirements.txt")
        self.assertGreater(env["dependencies"]["checked"], 0)
        self.assertIsInstance(env["dependencies"]["missing"], list)
        self.assertIn(env["editppt"]["status"], ("ready", "missing", "unavailable"))
        self.assertIn(env["media"]["ffmpeg"], ("ready", "missing"))
        self.assertIn(env["media"]["ffprobe"], ("ready", "missing"))
        self.assertFalse(env["media"]["required"])
        self.assertIsInstance(env["issues"], list)
        self.assertFalse(any("ffmpeg" in issue.lower() for issue in env["issues"]))
        self.assertIsInstance(env["install_commands"], list)


if __name__ == "__main__":
    unittest.main()
