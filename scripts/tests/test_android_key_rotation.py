"""Offline rotation checks. All public blobs are synthetic test data."""
import base64
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "rotation", ROOT / "infra/dev-host/lib/rotate_android_key.py")
rotation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rotation)


def key(byte):
    blob = b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20" + byte * 32
    return b"ssh-ed25519 " + base64.b64encode(blob) + b" comment\n"


OLD, NEW, DESKTOP, EXTRA = [key(bytes([n])) for n in range(1, 5)]
DESKTOP_HASH = hashlib.sha256(DESKTOP.split()[1]).hexdigest()
BASELINE = b"# preserve\n" + EXTRA + OLD + DESKTOP


class RotationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.target = self.directory / "authorized_keys"
        self.target.write_bytes(BASELINE)
        self.target.chmod(0o600)
        previous = "SHA256:" + base64.b64encode(hashlib.sha256(
            base64.b64decode(OLD.split()[1])).digest()).decode().rstrip("=")
        self.enterContext(patch.object(rotation, "PREVIOUS", previous))

    def test_stage_and_retire_are_retryable_preserving_other_entries(self):
        self.target.write_bytes(BASELINE.rstrip())
        for mode, expected in (("stage", BASELINE + NEW),
                               ("retire", BASELINE.replace(OLD, b"") + NEW)):
            for result in ("updated", "already current"):
                self.assertEqual(rotation.install(self.directory, NEW, DESKTOP_HASH, mode), result)
                self.assertEqual(self.target.read_bytes(), expected)
                self.assertEqual(self.target.stat().st_mode & 0o777, 0o600)
        rotation.install(self.directory, NEW, DESKTOP_HASH, "stage")
        self.assertNotIn(OLD, self.target.read_bytes())

    def test_missing_ambiguous_and_unsafe_keys_preserve_original(self):
        for before, pub, mode in [
            (BASELINE, NEW, "retire"), (OLD, NEW, "stage"), (DESKTOP, NEW, "stage"),
            (BASELINE, DESKTOP, "stage"), (BASELINE + OLD, NEW, "stage"),
            (BASELINE, NEW + OLD, "stage"), (BASELINE, OLD, "stage"),
            (BASELINE + b"restrict " + NEW, NEW, "stage"),
            (BASELINE, NEW, "unknown"),
        ]:
            self.target.write_bytes(before)
            with self.assertRaises(ValueError):
                rotation.install(self.directory, pub, DESKTOP_HASH, mode)
            self.assertEqual(self.target.read_bytes(), before)

    def test_group_writable_target_refused(self):
        self.target.chmod(0o660)
        with self.assertRaises(ValueError):
            rotation.install(self.directory, NEW, DESKTOP_HASH, "stage")
        self.assertEqual(self.target.read_bytes(), BASELINE)

    def test_failed_write_and_symlink_leave_original_untouched(self):
        with patch.object(rotation.os, "replace", side_effect=OSError), self.assertRaises(OSError):
            rotation.install(self.directory, NEW, DESKTOP_HASH, "stage")
        self.assertEqual(list(self.directory.iterdir()), [self.target])
        original = self.target.rename(self.directory / "original")
        self.target.symlink_to(original)
        with self.assertRaises(ValueError):
            rotation.install(self.directory, NEW, DESKTOP_HASH, "stage")
        self.assertEqual(original.read_bytes(), BASELINE)

    def test_wrong_instance_or_digest_never_installs(self):
        with patch.object(rotation.pwd, "getpwuid") as user, \
                patch.object(rotation.socket, "gethostname", return_value="forge-android-01"), \
                patch.object(Path, "read_text", return_value="i-fixture\n"), \
                patch.object(Path, "read_bytes", return_value=NEW), \
                patch.object(rotation, "install") as install:
            user.return_value.pw_name = "forge"
            args = ["stage", "i-fixture", "a" * 40, *[hashlib.sha256(NEW).hexdigest()] * 2, DESKTOP_HASH]
            for index in (1, 3, 4):
                wrong = args.copy()
                wrong[index] = "wrong"
                with self.assertRaises(ValueError):
                    rotation.main(wrong)
            install.assert_not_called()
            with patch("builtins.print"):
                rotation.main(args)
            install.assert_called_once_with(Path("/home/forge/.ssh"), NEW, DESKTOP_HASH, "stage")


if __name__ == "__main__":
    unittest.main()
