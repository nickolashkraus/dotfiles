"""Run the installer with temporary homes and stubbed system tools."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Install(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        # The daemon requires executable paths outside the OS temp directory.
        persistent = tempfile.TemporaryDirectory(dir=ROOT, prefix=".daemon-test-")
        self.addCleanup(persistent.cleanup)
        self.prefix = Path(persistent.name)
        self.tmp = self.prefix / "tmp"
        self.tmp.mkdir()
        self.env = {
            "HOME": str(self.home),
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "TMPDIR": str(self.tmp),
            "TEST_NPM_PREFIX": str(self.prefix),
        }
        self.source = self.home / "nickolashkraus/dotfiles/master"
        shutil.copytree(
            ROOT,
            self.source,
            symlinks=True,
            ignore=shutil.ignore_patterns(
                ".git", "__pycache__", ".ruff_cache", ".daemon-test-*"
            ),
        )
        (self.home / ".oh-my-zsh").mkdir()
        (self.bin / "python3").symlink_to(sys.executable)
        for name in ("git", "curl", "brew", "pipx", "go"):
            self.stub(name, "exit 0")
        self.cli = self.home / "codex-fixture"
        self.cli.write_text(
            '#!/bin/sh\ncase "$*" in\n'
            '  "app-server daemon start --help"|"app-server daemon start") ;;\n'
            '  *) exit 1 ;;\nesac\necho "$*" >> "$HOME/daemon-calls"\n'
        )
        self.stub(
            "npm",
            """prefix=${TEST_NPM_PREFIX:-$HOME}
if [ "$1" = prefix ]; then printf '%s\\n' "$prefix"; exit 0; fi
if [ "$3" = "@openai/codex" ]; then
    mkdir -p "$prefix/bin"
    cp "$HOME/codex-fixture" "$prefix/bin/codex"
    chmod +x "$prefix/bin/codex"
fi""",
        )
        self.stub(
            "launchctl",
            """if [ "$1" = bootstrap ]; then
    test -e "$3"
    case "$3" in *codex-daemon.plist)
        test -s "$HOME/.codex/config.toml"
        test -s "$HOME/.codex-fh/config.toml"
        test -s "$HOME/.codex/daemon-command"
        python3 - "$3" <<'LAUNCH'
import os, plistlib, subprocess, sys
with open(sys.argv[1], "rb") as handle:
    argv = plistlib.load(handle)["ProgramArguments"]
subprocess.run(argv, env={"HOME": os.environ["HOME"], "PATH": "/usr/bin:/bin"}, check=True)
LAUNCH
    esac
    echo "$3" >> "$HOME/loaded"
fi""",
        )
        self.profiles = self.home / ".config/gcloud/configurations"
        self.profiles.mkdir(parents=True)
        self.templates = self.source / ".config/gcloud/configurations"

    def test_fixture_toolchain_stays_in_checkout(self):
        self.assertEqual(self.prefix.parent, ROOT)
        self.assertFalse((self.source / self.prefix.name).exists())

    def stub(self, name, body):
        script = self.bin / name
        script.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
        script.chmod(0o700)

    def install(self):
        return subprocess.run(
            ["/bin/bash", self.source / "install"],
            cwd=self.source,
            env=self.env,
            stdin=subprocess.DEVNULL,
            check=False,
            capture_output=True,
            text=True,
            timeout=180,
        )

    def test_install_and_reinstall(self):
        profile = self.profiles / "config_personal"
        template = self.templates / profile.name
        profile.symlink_to(template)
        template_bytes = template.read_bytes()
        extra = self.profiles / "config_extra"
        extra.write_text("extra settings")
        override = self.profiles / "config_function-dev"
        override.write_text("local settings")
        for count in (1, 2):
            result = self.install()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(extra.read_text(), "extra settings")
            self.assertEqual(override.read_text(), "local settings")
            self.assertFalse(profile.is_symlink())
            self.assertEqual(template.read_bytes(), template_bytes)
            self.assertEqual(
                profile.read_bytes(), template_bytes if count == 1 else b"local change"
            )
            self.assertEqual(
                (self.profiles / "config_default").read_bytes(),
                (self.templates / "config_default").read_bytes(),
            )
            log = (self.home / "loaded").read_text()
            for job in ("inbox-watchdog", "clean-notion-links", "codex-daemon"):
                self.assertEqual(log.count(job + ".plist"), count)
            profile.write_bytes(b"local change")

    def test_other_gcloud_symlink_is_a_conflict(self):
        path = self.profiles / "config_personal"
        custom = self.home / "custom-profile"
        custom.write_text("local settings")
        path.symlink_to(custom)
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"conflicting gcloud profile at {path}", result.stderr)
        self.assertTrue(path.is_symlink())
        self.assertEqual(custom.read_text(), "local settings")

    def test_cli_install_failure_skips_daemon_bootstrap(self):
        self.stub("npm", 'test "$3" != "@openai/codex"')
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("codex-daemon", (self.home / "loaded").read_text())

    def test_nvm_node_and_separate_npm_prefix_at_login(self):
        nvm = self.prefix / ".nvm/versions/node/v24/bin"
        nvm.mkdir(parents=True)
        shutil.move(self.bin / "npm", nvm / "npm")
        self.stub("node", 'echo node >> "$HOME/node-calls"\nexec /bin/sh "$@"')
        shutil.move(self.bin / "node", nvm / "node")
        self.cli.write_text(
            self.cli.read_text().replace("#!/bin/sh", "#!/usr/bin/env node")
        )
        # The global prefix can differ from Node's bin and contain a space.
        self.env["TEST_NPM_PREFIX"] = str(self.prefix / "global npm")
        shim = self.tmp / "node-shim"
        shim.symlink_to(nvm, target_is_directory=True)
        self.env["PATH"] = f"{shim}:{self.env['PATH']}"
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        cli, runtime_path = (
            (self.home / ".codex/daemon-command").read_text().splitlines()
        )
        self.assertEqual(Path(cli), self.prefix / "global npm/bin/codex")
        self.assertEqual(Path(runtime_path.split(":")[0]), nvm)
        self.assertEqual(
            (self.home / "node-calls").read_text().splitlines(), ["node", "node"]
        )
        self.assertEqual(
            (self.home / "daemon-calls").read_text().splitlines(),
            ["app-server daemon start --help", "app-server daemon start"],
        )

    def test_missing_codex_after_npm_success_skips_bootstrap(self):
        self.stub("npm", 'if [ "$1" = prefix ]; then echo "$HOME/missing"; fi')
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot find an executable Codex CLI", result.stderr)
        self.assertNotIn("codex-daemon", (self.home / "loaded").read_text())

    def test_standalone_codex_when_npm_prefix_has_no_cli(self):
        self.stub("npm", 'if [ "$1" = prefix ]; then echo "$HOME/missing"; fi')
        cli = self.prefix / "codex"
        shutil.copyfile(self.cli, cli)
        cli.chmod(0o700)
        (self.bin / "codex").symlink_to(cli)
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("codex-daemon", (self.home / "loaded").read_text())

    def assert_temporary_executable_refused(self, path):
        command = self.home / ".codex/daemon-command"
        command.parent.mkdir()
        command.write_text("previous configuration")
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            f"refusing temporary daemon executable {path.resolve()}", result.stderr
        )
        self.assertEqual(command.read_text(), "previous configuration")
        self.assertNotIn("codex-daemon", (self.home / "loaded").read_text())

    def test_temporary_npm_prefix(self):
        self.env["TEST_NPM_PREFIX"] = str(self.tmp)
        self.assert_temporary_executable_refused(self.tmp / "bin/codex")

    def test_standalone_codex_resolving_into_tmp(self):
        self.stub("npm", 'if [ "$1" = prefix ]; then echo "$HOME/missing"; fi')
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            cli = Path(temp, "codex")
            shutil.copyfile(self.cli, cli)
            cli.chmod(0o700)
            (self.bin / "codex").symlink_to(cli)
            self.assert_temporary_executable_refused(cli)

    @unittest.skipUnless(sys.platform == "darwin", "macOS user temporary directory")
    def test_node_under_var_folders(self):
        root = subprocess.check_output(
            ["getconf", "DARWIN_USER_TEMP_DIR"], text=True
        ).strip()
        with tempfile.TemporaryDirectory(dir=root) as temp:
            node = Path(temp, "node")
            self.stub("node", 'exec /bin/sh "$@"')
            (self.bin / "node").rename(node)
            (self.bin / "node").symlink_to(node)
            self.assert_temporary_executable_refused(node)

    def test_gws_profile(self):
        self.stub(
            "gcloud", 'printf "%s" "${REFRESH_OUTPUT:-}"\nexit "${REFRESH_STATUS:-0}"'
        )
        self.stub(
            "gws",
            'if [ "${GWS_PROFILE:-}" = personal ]; then\n'
            '  test -z "${GOOGLE_WORKSPACE_CLI_CREDENTIALS_FILE+x}"\n'
            '  test -z "${GOOGLE_WORKSPACE_CLI_CONFIG_DIR+x}"\n'
            '  test -z "${GOOGLE_APPLICATION_CREDENTIALS+x}"\n'
            "fi\n"
            'printf "%s|%s" "${GOOGLE_WORKSPACE_CLI_TOKEN-unset}" '
            '"${GOOGLE_WORKSPACE_PROJECT_ID-unset}" > "$HOME/gws-call"',
        )
        adc = self.profiles.parent / "adc-function-dev.json"
        call = self.home / "gws-call"
        for profile, credentials, code, token, expected in (
            ("function", False, 0, "work", None),
            ("", False, 0, "work", None),
            ("function", True, 1, "", None),
            ("function", True, 1, "error", None),
            ("function", True, 0, "", None),
            ("function", True, 0, "   ", None),
            ("function", True, 0, "work-token", "work-token|work-project"),
            ("", True, 0, "work-token", "work-token|work-project"),
            ("personal", False, 1, "", "unset|unset"),
        ):
            with self.subTest(profile=profile, code=code, token=token):
                call.unlink(missing_ok=True)
                if credentials:
                    adc.write_text('{"quota_project_id":"work-project"}')
                else:
                    adc.unlink(missing_ok=True)
                env = {
                    **self.env,
                    "GOOGLE_WORKSPACE_CLI_TOKEN": "previous",
                    "GOOGLE_WORKSPACE_PROJECT_ID": "previous-project",
                    "GOOGLE_WORKSPACE_CLI_CREDENTIALS_FILE": "/fixture/work-auth",
                    "GOOGLE_WORKSPACE_CLI_CONFIG_DIR": "/fixture/work-config",
                    "GOOGLE_APPLICATION_CREDENTIALS": "/fixture/work-adc",
                    "REFRESH_STATUS": str(code),
                    "REFRESH_OUTPUT": token,
                }
                if profile:
                    env["GWS_PROFILE"] = profile
                shells = ("/bin/bash", shutil.which("bash"), shutil.which("zsh"))
                for shell in dict.fromkeys(filter(None, shells)):
                    call.unlink(missing_ok=True)
                    result = subprocess.run(
                        [
                            shell,
                            "-c",
                            (
                                'source "$1"; gws docs; rc=$?; '
                                'test "$GOOGLE_WORKSPACE_CLI_TOKEN" = previous || exit 99; '
                                'test "$GOOGLE_WORKSPACE_CLI_CONFIG_DIR" = /fixture/work-config || exit 99; '
                                'exit "$rc"'
                            ),
                            "sh",
                            ROOT / ".config/shell/functions.sh",
                        ],
                        env=env,
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(
                        result.returncode, 0 if expected else 1, result.stderr
                    )
                    self.assertEqual(
                        call.read_text() if call.exists() else None, expected
                    )
