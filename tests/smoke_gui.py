"""Launch the actual UI against a temporary, populated collection."""
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import enpai_manage as app

with TemporaryDirectory() as tmp:
    app.CONFIG_FILE = Path(tmp) / "config.json"
    collection = Path(tmp) / "collection"
    app.save_config({"repos_dir": str(collection)})

    def fake_clone(args):
        folder = Path(args[-1])
        folder.mkdir()
        (folder / "README.md").write_text("fixture", encoding="utf-8")
        return subprocess.CompletedProcess(args, 0, "", "")

    with patch.object(app, "fetch_repo_info", return_value={"id": 1, "language": "Python"}), patch.object(app, "git_run", side_effect=fake_clone):
        root = app.EnpaiGUI()
        try:
            root.update()
            assert root.lbl_collection.cget("text").endswith("· 0")
            root.url_in.insert("0.0", "Enous/GithubRepo")
            root.start_clone()
            deadline = time.monotonic() + 5
            while root.cloning and time.monotonic() < deadline:
                root.update()
                time.sleep(.02)
            assert not root.cloning
            assert root.lbl_collection.cget("text").endswith("· 1")
            root.show_page(root.page_settings)
            root.update()
            assert root.page_settings.winfo_ismapped()
            root.show_page(root.page_repos)
            assert len(root.records) == 1
            details = app.DetailsDialog(root, root.records[0], root.cfg, root.load_repos)
            deadline = time.monotonic() + 2
            while "yükleniyor" in details.lbl_stats.cget("text").lower() and time.monotonic() < deadline:
                root.update()
                time.sleep(.02)
            assert "Yıldız" in details.lbl_stats.cget("text")
            folder = Path(root.records[0]["path"])
            with patch.object(app.messagebox, "askyesno", return_value=True):
                details.remove_from_collection()
            assert folder.is_dir(), "Removing a listing must keep cloned files"
            assert not root.records
        finally:
            root.destroy()
print(f"UI smoke OK ({sys.platform})")
