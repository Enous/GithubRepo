import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import enpai_manage as app


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.records = self.root / "repos.json"

    def test_repo_address_formats(self):
        for value in ("Enous/GithubRepo", "git@github.com:Enous/GithubRepo.git",
                      "https://github.com/Enous/GithubRepo/tree/main",
                      "github.com/Enous/GithubRepo"):
            with self.subTest(value=value):
                self.assertEqual(app.parse_repo(value), ("Enous", "GithubRepo"))
        for value in ("", "https://example.com/Enous/GithubRepo", "github.com/Enous"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.parse_repo(value)

    def test_category_uses_whole_terms(self):
        self.assertEqual(app.detect_category({"description": "A plain editor", "language": "Python"}), "Python")
        self.assertEqual(app.detect_category({"topics": ["machine-learning"]}), "AI-ML")
        self.assertEqual(app.detect_category({"description": "automation tools"}), "Tools")

    def test_blank_settings_use_default_directory(self):
        self.assertEqual(app.collection_dir({"repos_dir": "  "}), Path(app.DEFAULT_REPOS_DIR).resolve())

    def test_invalid_collection_is_preserved(self):
        self.records.write_text("{broken", encoding="utf-8")
        with self.assertRaises(json.JSONDecodeError):
            app.clone_repository("Enous/GithubRepo", self.root)
        self.assertEqual(self.records.read_text(), "{broken")

    def test_same_name_different_owners_are_kept_separately(self):
        def clone(args):
            staged = Path(args[-1])
            staged.mkdir()
            (staged / "README.md").write_text("fixture", encoding="utf-8")
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch.object(app, "git_run", side_effect=clone) as git, patch.object(app, "fetch_repo_info", return_value={}):
            app.clone_repository("Alice/tool", self.root)
            app.clone_repository("Bob/tool", self.root)
            with self.assertRaises(FileExistsError):
                app.clone_repository("alice/tool", self.root)
            self.assertEqual(git.call_count, 2)
        rows = app.load_records(self.records)
        self.assertEqual({row["name"] for row in rows}, {"Alice/tool", "Bob/tool"})
        self.assertEqual({Path(row["path"]).parent.name for row in rows}, {"alice", "bob"})
        self.assertTrue(all(not (Path(row["path"]) / "info.txt").exists() for row in rows))

    def test_failed_clone_leaves_collection_unchanged(self):
        with patch.object(app, "fetch_repo_info", return_value={}), patch.object(
            app, "git_run", return_value=subprocess.CompletedProcess([], 1, "", "fixture failure")
        ):
            with self.assertRaisesRegex(RuntimeError, "fixture failure"):
                app.clone_repository("Alice/tool", self.root)
        self.assertFalse(self.records.exists())
        self.assertFalse((self.root / "Other" / "alice" / "tool").exists())

    def test_failed_index_write_rolls_back_clone(self):
        def clone(args):
            Path(args[-1]).mkdir()
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch.object(app, "fetch_repo_info", return_value={}), patch.object(
            app, "git_run", side_effect=clone
        ), patch.object(app, "write_json", side_effect=OSError("fixture write failure")):
            with self.assertRaisesRegex(OSError, "fixture write failure"):
                app.clone_repository("Alice/tool", self.root)
        self.assertFalse((self.root / "Other" / "alice" / "tool").exists())


if __name__ == "__main__":
    unittest.main()
