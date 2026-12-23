"""Exercise the composite action under the GitHub runner's bash flags.

Run with: python3 -m unittest discover -s tests (requires PyYAML).
Docker is replaced with an argv-recording stub; no daemon is needed.
"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml


ACTION = yaml.safe_load((Path(__file__).resolve().parents[1] / "action.yml").read_text())
SCRIPT = ACTION["runs"]["steps"][0]["run"]


class ActionTests(unittest.TestCase):
    def run_action(self, status=0, event=True, **inputs):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            workspace = root / "workspace with spaces"
            workspace.mkdir()
            event_file = root / "event.json"
            event_file.write_text('{"pull_request":{"head":{"sha":"head-sha"}}}')
            docker = root / "docker"
            docker.write_text(
                "#!/usr/bin/python3\n"
                "import json, os, sys\n"
                "from pathlib import Path\n"
                "Path(os.environ['ARGV_FILE']).write_text(json.dumps(sys.argv[1:]))\n"
                "sys.exit(int(os.environ['DOCKER_STATUS']))\n"
            )
            docker.chmod(0o755)
            env = {
                **os.environ,
                "PATH": f"{root}:{os.environ['PATH']}",
                "INPUT_SCAN_TYPE": "all", "INPUT_CODE_PATH": "backend with spaces",
                "INPUT_OUTPUT_FORMAT": "json", "INPUT_OUTPUT_FILE": "results with spaces.json",
                "INPUT_LOG_LEVEL": "info", "INPUT_TIMEOUT": "180",
                "GERION_API_URL": "https://api.example.test", "GERION_API_KEY": "test-key",
                "GERION_FAIL_ON": "high", "GITHUB_WORKSPACE": str(workspace),
                "GITHUB_EVENT_PATH": str(event_file) if event else "",
                "GITHUB_EVENT_NAME": "pull_request", "GITHUB_RUN_ID": "123456",
                "GITHUB_OUTPUT": str(root / "output"), "DOCKER_STATUS": str(status),
                "ARGV_FILE": str(root / "argv.json"), **inputs,
            }
            script = root / "action.sh"
            script.write_text(SCRIPT)
            result = subprocess.run(["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", str(script)],
                                    env=env, capture_output=True, text=True)
            args_file = root / "argv.json"
            args = json.loads(args_file.read_text()) if args_file.exists() else []
            output = (root / "output").read_text()
            return result, args, output, str(workspace), str(event_file)

    def test_preserves_cli_exit_codes_and_outputs(self):
        for code in range(5):
            with self.subTest(code=code):
                result, args, output, workspace, _ = self.run_action(status=code)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertIn(f"exit-code={code}\n", output)
                self.assertIn(f"findings-file={workspace}/results with spaces.json\n", output)
                self.assertIn("/code/backend with spaces", args)
                self.assertIn("/code/results with spaces.json", args)
                self.assertIn(f"{workspace}:/code", args)
                self.assertNotIn("test-key", args)

    def test_forwards_metadata_and_mounts_event(self):
        _, args, _, _, event_file = self.run_action()
        for name in ("GITHUB_ACTIONS", "GITHUB_RUN_ID", "GITHUB_WORKFLOW_SHA", "GITHUB_EVENT_NAME",
                     "GITHUB_RUN_ATTEMPT", "GERION_BUILD_ID", "GERION_FAIL_ON"):
            self.assertIn(name, args)
        self.assertIn(f"type=bind,source={event_file},target=/tmp/gerion-github-event.json,readonly", args)
        self.assertIn("GITHUB_EVENT_PATH=/tmp/gerion-github-event.json", args)

    def test_cbom_has_no_format(self):
        result, args, _, _, _ = self.run_action(INPUT_SCAN_TYPE="cbom")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("cbom-scan", args)
        self.assertNotIn("--format", args)
        self.assertIn("/code/results with spaces.json", args)

    def test_missing_event_does_not_add_mount(self):
        _, args, _, _, _ = self.run_action(event=False)
        self.assertNotIn("--mount", args)

    def test_invalid_scan_type_reports_usage_error(self):
        result, args, output, _, _ = self.run_action(INPUT_SCAN_TYPE="bogus")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(args, [])
        self.assertIn("exit-code=2\n", output)

    def test_arguments_remain_literal(self):
        value = "literal $(exit 99) ; file.json"
        result, args, _, _, _ = self.run_action(INPUT_OUTPUT_FILE=value)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"/code/{value}", args)


if __name__ == "__main__":
    unittest.main()
