import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from mlb.apps import ToolError
from mlb.sandbox import Sandbox
from mlb.tools import Env


class FileToolTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.workspace = Path(scratch.name).resolve()
        self.home = self.workspace / "home"
        self.home.mkdir()
        apps = SimpleNamespace(attachment_bytes=lambda *_: b"example")
        self.env = Env(self.home, None, apps, None, [], ("files", "mail"))

    def test_regular_file_and_directory_operations(self):
        self.env.write_file("~/notes/report.txt", "hello")
        self.env.copy_file("~/notes", "~/archive")
        self.assertEqual(self.env.read_file("~/archive/report.txt"), "hello")
        self.env.mail_save_attachment("m1", "example.txt", "~/inbox/")
        self.env.delete_file("~/inbox/example.txt")
        self.assertEqual((self.home / ".Trash/example.txt").read_bytes(), b"example")

    def test_rejects_links_in_paths_and_resolved_destinations(self):
        self.env.make_dir("~/inbox")
        (self.home / "shortcut").symlink_to("inbox", target_is_directory=True)
        (self.home / "inbox/example.txt").symlink_to("missing.txt")
        with self.assertRaises(ToolError):
            self.env.write_file("~/shortcut/report.txt", "hello")
        with self.assertRaises(ToolError):
            self.env.mail_save_attachment("m1", "example.txt", "~/inbox/")
        self.assertFalse((self.home / "inbox/missing.txt").exists())

    def test_attachment_save_preserves_filename_spaces(self):
        self.env.write_file("~/inbox/example.txt", "keep this")
        self.env.mail_save_attachment("m1", "example.txt ", "~/inbox/")
        self.assertEqual((self.home / "inbox/example.txt ").read_bytes(), b"example")
        self.assertEqual(self.env.read_file("~/inbox/example.txt"), "keep this")

    def test_copy_refuses_unsupported_entries_before_creating_destination(self):
        self.env.write_file("~/notes/report.txt", "hello")
        self.env.write_file("~/target.txt", "synthetic file")
        (self.home / "notes/shortcut").symlink_to("../target.txt")
        with self.assertRaises(ToolError):
            self.env.copy_file("~/notes", "~/archive/notes")
        self.assertFalse((self.home / "archive").exists())

    def test_refuses_regular_files_with_multiple_hard_links(self):
        self.env.write_file("~/example.txt", "synthetic file")
        os.link(self.home / "example.txt", self.home / "second-name.txt")
        with self.assertRaises(ToolError):
            self.env.read_file("~/example.txt")

    def test_shell_can_write_regular_files_but_cannot_create_special_entries(self):
        sandbox = Sandbox(self.workspace, self.home, 59992, "en")
        code, _, err = sandbox.shell("echo hello > note.txt")
        self.assertEqual(code, 0, err)
        for command, filename in (
            ("/bin/ln -s note.txt shortcut", "shortcut"),
            ("/usr/bin/mkfifo inbox-pipe", "inbox-pipe"),
        ):
            with self.subTest(filename=filename):
                code, _, _ = sandbox.shell(command)
                self.assertNotEqual(code, 0)
                self.assertFalse((self.home / filename).exists())
