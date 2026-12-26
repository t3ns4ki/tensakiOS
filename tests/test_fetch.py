"""Logo regression tests. The optional runtime checks never modify host os-release."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
ART = (BASE / "branding/ascii/normal.txt").read_text(encoding="ascii")
RELEASE = BASE / "packages/tensakios-release/os-release"
ESCAPE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")


class FetchSource(unittest.TestCase):
    def test_geometry_and_alias(self):
        for variant in ("normal", "large", "small"):
            art = (BASE / f"branding/ascii/{variant}.txt").read_text(encoding="ascii")
            self.assertTrue(0 < len(art.splitlines()) < 20)
            self.assertTrue(0 < max(map(len, art.splitlines())) < 50)
            self.assertNotRegex(art, r"[ \t]+\n|[^\n -~]")
        self.assertIn("\nID=tensakios\n", RELEASE.read_text())
        for project, marker in [("fastfetch", "$1"), ("hyfetch", "${c1}")]:
            patch = (BASE / "upstream" / project / "tensakios.patch").read_text()
            self.assertIn("+" + marker + ART.replace("\n", "\n+").removesuffix("+"), patch)
        self.assertIn("set_colors fg", (BASE / "upstream/hyfetch/tensakios.patch").read_text())

    def test_default_modules(self):
        cfg = json.loads((BASE / "upstream/fastfetch/config.jsonc").read_text())
        self.assertEqual(cfg["logo"]["source"], "tensakios")
        self.assertEqual(cfg["logo"]["color"]["1"], "default")
        self.assertEqual(cfg["modules"][0], {"type": "os", "format": "{pretty-name}"})
        self.assertEqual(set(cfg["modules"][1:]),
                         {"kernel", "de", "wm", "cpu", "gpu", "memory", "packages", "uptime"})


@unittest.skipUnless(shutil.which("bwrap") and shutil.which("patch") and sys.platform == "linux",
                     "requires bubblewrap and patch on Linux")
class FetchRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (BASE / ".build").mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(prefix="logos-", dir=BASE / ".build")
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        sp.run([sys.executable, "scripts/payload.py", "tensakios-fastfetch", str(cls.root)],
               cwd=BASE, check=True)
        cls.bin_dir = Path(os.environ.get("FETCH_BIN_DIR", "/usr/bin")).resolve()
        cls.release = cls.root / "os-release"
        cls.release.write_text(RELEASE.read_text())

    def fetch(self, command, *args, bare=False):
        cmd = ["bwrap", "--unshare-user", "--unshare-pid", "--unshare-ipc", "--unshare-uts",
               "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin",
               "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib", "/lib64",
               "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/run",
               "--ro-bind", str(self.release), "/etc/os-release", "--clearenv",
               "--setenv", "HOME", "/tmp", "--setenv", "LANG", "C.UTF-8",
               "--setenv", "TERM", "xterm-256color", "--chdir", "/tmp"]
        if bare:
            cmd += ["--setenv", "PATH", "/usr/bin"]
        else:
            cmd += ["--ro-bind", str(self.root), "/project",
                    "--setenv", "PATH", "/project/usr/bin:/usr/bin",
                    "--setenv", "XDG_DATA_DIRS", "/project/usr/share",
                    "--setenv", "XDG_CONFIG_DIRS", "/project/etc/xdg"]
        if command in ("neofetch", "neowofetch"):
            exe = command
        else:
            program = Path(command) if bare else self.bin_dir / command
            if not program.is_file():
                self.skipTest(f"{program} not available")
            cmd += ["--ro-bind", str(program.resolve()), "/fetch"]
            exe = "/fetch"
        run = sp.run([*cmd, exe, *args], text=True, capture_output=True, timeout=90,
                     stdin=sp.DEVNULL)
        if run.stderr.startswith("bwrap:") and "not permitted" in run.stderr:
            self.skipTest("bubblewrap namespaces unavailable")
        self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout

    def check_art(self, output):
        lines = ESCAPE.sub("", output).replace("${c1}", "").splitlines()
        # Fastfetch can append OS information in a second column.
        self.assertEqual(len(lines[:len(ART.splitlines())]), len(ART.splitlines()))
        for expected, actual in zip(ART.splitlines(), lines):
            self.assertTrue(actual.startswith(expected), repr(actual))

    def test_local_fastfetch(self):
        output = self.fetch("fastfetch", "--pipe", "false")
        self.check_art(output)
        name = next(line.split("=", 1)[1].strip('"') for line in RELEASE.read_text().splitlines()
                    if line.startswith("PRETTY_NAME="))
        self.assertIn(name, output)
        self.check_art(self.fetch("fastfetch", "--pipe", "false", "-l", "tensakios", "-s", "os"))

    def test_local_neofetch(self):
        for name, options in [("neofetch", []), ("neowofetch", ["--ascii_distro", "tensakios"])]:
            output = self.fetch(name, "--config", "none", "--stdout=off", "--logo", *options)
            self.check_art(output)
            self.assertNotIn("\x1b[37m", output)

    def test_hyfetch_backend(self):
        self.check_art(self.fetch("hyfetch", "--backend", "neofetch", "--test-print"))

    @unittest.skipUnless(os.environ.get("FASTFETCH_PATCHED"), "set FASTFETCH_PATCHED to built binary")
    def test_built_in_without_local_config(self):
        binary = os.environ["FASTFETCH_PATCHED"]
        for alias in ([], ["-l", "tensakios"], ["-l", "tensakiOS"]):
            self.check_art(self.fetch(binary, "--pipe", "false", "-s", "os", *alias, bare=True))
        # Keep the ID and ID_LIKE, change the name and version to isolate ID matching.
        self.release.write_text('ID=tensakios\nID_LIKE=arch\nNAME="Fixture"\nPRETTY_NAME="Fixture 0.2"\n')
        try:
            self.check_art(self.fetch(binary, "--pipe", "false", "-s", "os", bare=True))
        finally:
            self.release.write_text(RELEASE.read_text())


if __name__ == "__main__":
    unittest.main()
