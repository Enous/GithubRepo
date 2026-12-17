#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EnpaiManage - GitHub Repo Yöneticisi
Developed by Enous (Enpai Dev)
"""

import sys
import os
import json
import subprocess
import shutil
import re
import urllib.request
import threading
import queue
from datetime import datetime
from urllib.parse import urlsplit
from pathlib import Path
import traceback
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

# ──────────────────────────────────────────
# CONFIGURATION
# ──────────────────────────────────────────

CONFIG_DIR  = Path.home() / ".config" / "enpaimanage"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_REPOS_DIR = str(Path.home() / "EnpaiRepos")


def read_json(path, default, expected_type):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    if not isinstance(value, expected_type):
        raise ValueError(f"Beklenmeyen dosya biçimi: {path.name}")
    return value


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".save-", dir=path.parent) as staging:
        temp = Path(staging) / path.name
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)


def load_config():
    cfg = read_json(CONFIG_FILE, {}, dict)
    for key in ("repos_dir", "groq_key"):
        if key in cfg and not isinstance(cfg[key], str):
            raise ValueError(f"Geçersiz ayar: {key}")
    return cfg


def save_config(cfg):
    write_json(CONFIG_FILE, cfg)


def collection_dir(cfg):
    return Path(cfg.get("repos_dir", "").strip() or DEFAULT_REPOS_DIR).expanduser().resolve()


def load_records(path):
    records = read_json(path, [], list)
    required = ("name", "category", "path", "date")
    if any(not isinstance(item, dict) or
           any(not isinstance(item.get(key), str) for key in required)
           for item in records):
        raise ValueError("Geçersiz depo listesi; mevcut dosyanın üzerine yazılmadı.")
    return records


# ──────────────────────────────────────────
# HELPERS & AI LOGIC
# ──────────────────────────────────────────

def parse_repo(value):
    value = value.strip()
    if value.startswith("git@github.com:"):
        value = "https://github.com/" + value.removeprefix("git@github.com:")
    elif re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", value):
        value = "https://github.com/" + value
    elif "://" not in value:
        value = "https://" + value
    url = urlsplit(value)
    parts = url.path.removeprefix("/").split("/")
    if (url.scheme not in ("https", "http") or
            url.netloc.lower() not in ("github.com", "www.github.com") or len(parts) < 2):
        raise ValueError("GitHub depo adresi veya sahip/depo yazın.")
    owner, repo = parts[:2]
    repo = repo.removesuffix(".git")
    if (not re.fullmatch(r"[A-Za-z0-9-]+", owner) or
            not re.fullmatch(r"[A-Za-z0-9_.-]+", repo) or repo in (".", "..") or
            repo.endswith(".") or repo.split(".")[0].upper() in
            {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)),
             *(f"LPT{i}" for i in range(10))}):
        raise ValueError("Geçersiz GitHub depo adı.")
    return owner, repo


def fetch_repo_info(owner, repo):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "EnpaiManage"}
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{owner}/{repo}", headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except (OSError, ValueError):
        return {"full_name": f"{owner}/{repo}", "description": None}


def detect_category(info):
    rules = {
        "AI-ML": ("machine-learning", "deep-learning", "neural", "llm", "ai", "gpt"),
        "Security": ("security", "pentest", "hacking", "exploit", "osint"),
        "Web": ("javascript", "typescript", "react", "vue", "html", "css", "web"),
        "Tools": ("tool", "tools", "cli", "automation", "script"),
        "Python": ("python", "django", "flask"),
    }
    parts = [info.get("description"), info.get("language"), *(info.get("topics") or [])]
    content = " ".join(p for p in parts if isinstance(p, str)).lower()
    for category, keywords in rules.items():
        if any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", content) for word in keywords):
            return category
    return "Other"


def git_run(args, cwd=None, timeout=180):
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )


def clone_repository(value, base_dir):
    owner, repo = parse_repo(value)
    name = f"{owner}/{repo}"
    records_file = base_dir / "repos.json"
    records = load_records(records_file)
    if any(row["name"].casefold() == name.casefold() and Path(row["path"]).is_dir()
           for row in records):
        raise FileExistsError(f"{name} zaten koleksiyonda.")
    info = fetch_repo_info(owner, repo)
    category = detect_category(info)
    target = base_dir / category / owner.lower() / repo.lower()
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"{name} için hedef klasör zaten var.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".clone-", dir=target.parent) as staging:
        staged_repo = Path(staging) / "repo"
        result = git_run(["clone", "--depth", "1", "--", f"https://github.com/{name}.git",
                          str(staged_repo)])
        if result.returncode:
            detail = result.stderr.strip().splitlines()
            raise RuntimeError(detail[-1] if detail else "Git klonlama başarısız.")
        records = [row for row in records if row["name"].casefold() != name.casefold()]
        records.append({"name": name, "category": category, "path": str(target),
                        "description": info.get("description") or "",
                        "date": datetime.now().strftime("%Y-%m-%d %H:%M")})
        staged_repo.rename(target)
        try:
            write_json(records_file, records)
        except OSError:
            target.rename(staged_repo)
            raise


def get_folder_size(path):
    total = 0
    try:
        p = Path(path)
        if not p.exists(): return 0
        for f in p.rglob('*'):
            if f.is_file(): total += f.stat().size
    except: pass
    return total

def format_size(size):
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024: return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} TB"

def groq_analyze(path, api_key):
    try:
        files_summary = []
        important_files = ["README.md", "main.py", "app.py", "index.js", "package.json", "requirements.txt", "enpai_manage.py"]
        total_chars = 0
        max_chars = 8000
        for f_name in important_files:
            f_path = Path(path) / f_name
            if f_path.exists() and total_chars < max_chars:
                with open(f_path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read(1500); total_chars += len(content)
                    files_summary.append(f"--- {f_name} ---\n{content}")
        if not files_summary:
            all_files = [f.name for f in Path(path).glob("*") if f.is_file()][:10]
            files_summary.append("Dosya Listesi: " + ", ".join(all_files))
        prompt = f"Aşağıdaki GitHub reposunu analiz et ve ne işe yaradığını, hangi teknolojileri kullandığını kısaca Türkçe olarak açıkla:\n\n" + "\n".join(files_summary)
        data = {"model": "llama-3.3-70b-versatile", "messages": [{"role": "user", "content": prompt}], "temperature": 0.5}
        req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions", data=json.dumps(data, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key.strip()}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
            return res_data["choices"][0]["message"]["content"]
    except Exception as e: return f"Analiz hatası: {str(e)}"

# ──────────────────────────────────────────
# GUI (CustomTkinter)
# ──────────────────────────────────────────

# Premium Night Blue Palette
COLOR_BG     = "#080e1b"
COLOR_SIDE   = "#111a2d"
COLOR_PANEL  = "#22334d"
COLOR_ACCENT = "#38bdf8"
COLOR_TEXT   = "#f8fafc"
COLOR_MUTED  = "#94a3b8"
COLOR_BTN    = "#1d4ed8"
COLOR_INPUT  = "#0b1324"
COLOR_DANGER = "#ef4444"
COLOR_SUCCESS= "#10b981"
COLOR_AI     = "#8b5cf6"

try:
    import customtkinter as ctk
    from tkinter import messagebox, filedialog
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    GUI_MODE = True
    GUI_ERROR = ""
except Exception as e:
    GUI_MODE = False
    GUI_ERROR = traceback.format_exc()

if GUI_MODE:
    class DetailsDialog(ctk.CTkToplevel):
        def __init__(self, master, repo_data, config, on_repo_changed):
            super().__init__(master)
            self.title("Repo Detayları")
            self.geometry("560x540")
            self.configure(fg_color=COLOR_BG)
            self.data = repo_data
            self.cfg = config
            self.on_repo_changed = on_repo_changed
            self.grab_set()
            self.init_ui()
            self.fetch_stats()

        def init_ui(self):
            self.main_frame = ctk.CTkFrame(self, fg_color=COLOR_SIDE, corner_radius=12)
            self.main_frame.pack(fill="both", expand=True, padx=20, pady=20)

            self.lbl_title = ctk.CTkLabel(self.main_frame, text=self.data['name'], font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"), text_color=COLOR_ACCENT)
            self.lbl_title.pack(anchor="w", padx=25, pady=(25, 5))

            s = format_size(get_folder_size(self.data['path']))
            self.lbl_info = ctk.CTkLabel(self.main_frame, text=f"📂 Kategori: {self.data['category']}  |  💾 Boyut: {s}", font=ctk.CTkFont(size=14), text_color="#94a3b8")
            self.lbl_info.pack(anchor="w", padx=25, pady=(0, 15))

            self.lbl_stats = ctk.CTkLabel(self.main_frame, text="📊 İstatistikler yükleniyor...", font=ctk.CTkFont(size=13, weight="bold"), text_color=COLOR_TEXT, corner_radius=10, fg_color=COLOR_PANEL, justify="left")
            self.lbl_stats.pack(fill="x", padx=25, pady=(0, 15), ipady=12)

            self.txt_desc = ctk.CTkTextbox(self.main_frame, height=160, corner_radius=10, fg_color="#0f172a", border_color=COLOR_PANEL, border_width=1)
            self.txt_desc.pack(fill="both", expand=True, padx=25, pady=(0, 15))
            self.txt_desc.insert("0.0", self.data.get('description') or "Açıklama yok.")
            self.txt_desc.configure(state="disabled")

            if self.cfg.get("groq_key"):
                self.btn_ai = ctk.CTkButton(self.main_frame, text="🤖 Yapay Zeka Analizi", fg_color=COLOR_AI, hover_color="#7c3aed", font=ctk.CTkFont(weight="bold"), command=self.start_ai_analyze)
                self.btn_ai.pack(fill="x", padx=25, pady=(0, 12))

            btn_row1 = ctk.CTkFrame(self.main_frame, fg_color="transparent")
            btn_row1.pack(fill="x", padx=25, pady=(0, 10))
            ctk.CTkButton(btn_row1, text="Klasörü Aç", fg_color="#334155", command=self.open_folder).pack(side="left", expand=True, fill="x", padx=(0, 5))
            ctk.CTkButton(btn_row1, text="VS Code'da Aç", fg_color=COLOR_SUCCESS, font=ctk.CTkFont(weight="bold"), command=self.open_vscode).pack(side="left", expand=True, fill="x", padx=(5, 0))

            btn_row2 = ctk.CTkFrame(self.main_frame, fg_color="transparent")
            btn_row2.pack(fill="x", padx=25, pady=(0, 20))
            self.btn_update = ctk.CTkButton(btn_row2, text="Güncelle", fg_color=COLOR_BTN, command=self.update_repo)
            self.btn_update.pack(side="left", expand=True, fill="x", padx=(0, 5))
            ctk.CTkButton(btn_row2, text="Listeden Çıkar", fg_color="#334155", command=self.remove_from_collection).pack(side="left", expand=True, fill="x", padx=(5, 0))

            ctk.CTkButton(self.main_frame, text="Kapat", fg_color="transparent",
                          border_width=1, border_color=COLOR_PANEL,
                          command=self.destroy).pack(fill="x", padx=25, pady=(0, 25))

        def fetch_stats(self):
            result = queue.Queue()

            def worker():
                try:
                    owner, repo = parse_repo(self.data["name"])
                    result.put(fetch_repo_info(owner, repo))
                except (OSError, ValueError):
                    result.put({})

            def poll():
                try:
                    self.update_stats(result.get_nowait())
                except queue.Empty:
                    self.after(100, poll)

            threading.Thread(target=worker, daemon=True).start()
            self.after(100, poll)

        def update_stats(self, info):
            if "id" in info:
                stars, forks, watchers = info.get("stargazers_count", 0), info.get("forks_count", 0), info.get("subscribers_count", 0)
                issues, lang = info.get("open_issues_count", 0), info.get("language", "Bilinmiyor")
                lic = info.get("license", {}).get("name", "Yok") if info.get("license") else "Yok"
                text = (f"⭐ Yıldız: {stars}  |  🍴 Fork: {forks}  |  👀 İzleyen: {watchers}\n"
                        f"🐛 Açık Issue: {issues}  |  💻 Dil: {lang}  |  📜 Lisans: {lic}")
                self.lbl_stats.configure(text=text, text_color=COLOR_TEXT)
            else: self.lbl_stats.configure(text="⚠️ İstatistikler çekilemedi.")

        def start_ai_analyze(self):
            if not messagebox.askyesno("Groq analizi", "Seçili dosyalardan kısa metinler Groq'a gönderilecek. Devam edilsin mi?", parent=self):
                return
            self.btn_ai.configure(state="disabled", text="Analiz ediliyor...")
            self.txt_desc.configure(state="normal"); self.txt_desc.delete("0.0", "end")
            self.txt_desc.insert("0.0", "Analiz ediliyor, lütfen bekleyin...\n")
            self.txt_desc.configure(state="disabled")
            def worker():
                res = groq_analyze(self.data['path'], self.cfg['groq_key'])
                def on_done():
                    self.txt_desc.configure(state="normal"); self.txt_desc.delete("0.0", "end")
                    self.txt_desc.insert("0.0", res); self.txt_desc.configure(state="disabled")
                    self.btn_ai.configure(state="normal", text="🤖 Yapay Zeka Analizi")
                self.after(0, on_done)
            threading.Thread(target=worker, daemon=True).start()

        def open_folder(self):
            path = self.data["path"]
            try:
                if not Path(path).is_dir():
                    raise FileNotFoundError("Klasör bulunamadı.")
                if sys.platform == "win32":
                    os.startfile(path)
                else:
                    subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])
            except OSError as error:
                messagebox.showerror("Klasör açılamadı", str(error), parent=self)

        def open_vscode(self):
            try:
                if sys.platform == "win32":
                    executable = shutil.which("Code.exe")
                    if not executable:
                        candidates = [
                            Path(root) / folder / "Code.exe"
                            for var, folder in (("LOCALAPPDATA", "Programs/Microsoft VS Code"),
                                                ("ProgramFiles", "Microsoft VS Code"),
                                                ("ProgramFiles(x86)", "Microsoft VS Code"))
                            if (root := os.environ.get(var))
                        ]
                        executable = next((str(path) for path in candidates if path.is_file()), None)
                    if not executable:
                        raise FileNotFoundError("Code.exe")
                else:
                    executable = "code"
                subprocess.Popen([executable, self.data["path"]])
            except OSError:
                messagebox.showwarning("VS Code bulunamadı", "Önce VS Code'un komut satırı aracını etkinleştirin.", parent=self)

        def update_repo(self):
            self.btn_update.configure(state="disabled", text="Güncelleniyor…")
            outcome = queue.Queue()

            def worker():
                try:
                    result = git_run(["pull", "--ff-only"], cwd=self.data["path"])
                    outcome.put((result.returncode, result.stderr.strip()))
                except (OSError, subprocess.TimeoutExpired) as error:
                    outcome.put((1, str(error)))

            def poll():
                try:
                    code, error = outcome.get_nowait()
                except queue.Empty:
                    self.after(100, poll)
                    return
                self.btn_update.configure(state="normal", text="Güncelle")
                if code:
                    messagebox.showerror("Güncellenemedi", error or "Git pull başarısız.", parent=self)
                else:
                    messagebox.showinfo("Git", "Depo güncel.", parent=self)

            threading.Thread(target=worker, daemon=True).start()
            self.after(100, poll)

        def remove_from_collection(self):
            if self.master.cloning:
                messagebox.showinfo("İndirme sürüyor", "İndirme bitince tekrar deneyin.", parent=self)
                return
            if not messagebox.askyesno("Listeden çıkar", "Kayıt listeden çıksın mı? Diskteki dosyalar kalır.", parent=self):
                return
            file = collection_dir(self.cfg) / "repos.json"
            try:
                records = load_records(file)
                write_json(file, [row for row in records if row["path"] != self.data["path"]])
            except (OSError, ValueError) as error:
                messagebox.showerror("Liste kaydedilemedi", str(error), parent=self)
                return
            self.on_repo_changed()
            self.destroy()

    class EnpaiGUI(ctk.CTk):
        def __init__(self):
            super().__init__()
            self.title("EnpaiManage")
            self.geometry("1000x720")
            self.minsize(760, 600)
            self.configure(fg_color=COLOR_BG)
            try:
                self.cfg = load_config()
                config_error = None
            except (OSError, ValueError) as error:
                self.cfg = {}
                config_error = str(error)
            self.config_error = config_error
            self.cloning = False
            self.records = []
            self.trends_requested = False

            self.init_ui()
            self.load_repos()
            if config_error:
                self.after_idle(lambda: self.lbl_status.configure(
                    text="Ayar dosyası okunamadı; mevcut dosya korunuyor.", text_color=COLOR_DANGER))

        def init_ui(self):
            self.grid_rowconfigure(1, weight=1)
            self.grid_columnconfigure(1, weight=1)

            header = ctk.CTkFrame(self, fg_color="transparent")
            header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=24, pady=(18, 12))
            ctk.CTkLabel(
                header, text="EnpaiManage", text_color=COLOR_TEXT,
                font=ctk.CTkFont(family="Segoe UI", size=31, weight="bold"),
            ).pack()
            ctk.CTkLabel(
                header, text="GitHub depo koleksiyonu", text_color=COLOR_MUTED,
                font=ctk.CTkFont(size=11, weight="bold"),
            ).pack()

            self.sidebar = ctk.CTkFrame(
                self, corner_radius=18, width=176, fg_color=COLOR_SIDE,
                border_width=1, border_color=COLOR_PANEL,
            )
            self.sidebar.grid(row=1, column=0, sticky="nsew", padx=(18, 0), pady=(0, 18))
            self.sidebar.grid_propagate(False)

            # Pages Container
            self.container = ctk.CTkFrame(self, fg_color="transparent")
            self.container.grid(row=1, column=1, sticky="nsew", padx=18, pady=(0, 18))
            self.container.grid_rowconfigure(0, weight=1)
            self.container.grid_columnconfigure(0, weight=1)

            self.page_repos = ctk.CTkFrame(self.container, fg_color="transparent")
            self.page_trending = ctk.CTkFrame(self.container, fg_color="transparent")
            self.page_settings = ctk.CTkFrame(self.container, fg_color="transparent")

            self.navigation = {}
            for name, page in (
                ("Repolar", self.page_repos),
                ("Trend Keşfet", self.page_trending),
                ("Ayarlar", self.page_settings),
            ):
                button = ctk.CTkButton(
                    self.sidebar, text=name, fg_color="transparent", hover_color=COLOR_PANEL,
                    anchor="w", height=40, corner_radius=10,
                    command=lambda target=page: self.show_page(target),
                )
                button.pack(fill="x", padx=12, pady=(8, 0))
                self.navigation[page] = button
            self.btn_readme = ctk.CTkButton(
                self.sidebar, text="Profil README", fg_color=COLOR_PANEL, hover_color="#304c72",
                text_color=COLOR_ACCENT, height=40, corner_radius=10, command=self.gen_readme,
            )
            self.btn_readme.pack(side="bottom", fill="x", padx=12, pady=12)

            self.setup_repos_page()
            self.setup_trending_page()
            self.setup_settings_page()
            self.show_page(self.page_repos)

        def show_page(self, page):
            for target, button in self.navigation.items():
                target.grid_remove()
                button.configure(
                    fg_color=COLOR_PANEL if target is page else "transparent",
                    text_color=COLOR_ACCENT if target is page else COLOR_MUTED,
                )
            page.grid(row=0, column=0, sticky="nsew")
            if page is self.page_trending and not self.trends_requested:
                self.load_trends()

        def setup_repos_page(self):
            self.page_repos.grid_columnconfigure(0, weight=1)
            self.page_repos.grid_rowconfigure(3, weight=1)
            self.url_frame = ctk.CTkFrame(self.page_repos, fg_color=COLOR_SIDE, corner_radius=15, border_width=1, border_color=COLOR_PANEL)
            self.url_frame.grid(row=0, column=0, sticky="ew")

            ctk.CTkLabel(self.url_frame, text="Depo ekle", text_color=COLOR_ACCENT, font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=16, pady=(12, 5))
            self.url_in = ctk.CTkTextbox(self.url_frame, height=76, fg_color=COLOR_INPUT, border_width=1, border_color="#225777", corner_radius=10)
            self.url_in.pack(fill="x", padx=16, pady=(0, 10))

            btn_clone_frame = ctk.CTkFrame(self.url_frame, fg_color="transparent")
            btn_clone_frame.pack(fill="x", padx=16, pady=(0, 12))
            btn_clone_frame.grid_columnconfigure(0, weight=1)
            self.lbl_status = ctk.CTkLabel(
                btn_clone_frame, text="GitHub bağlantısı veya sahip/depo · Her satıra bir depo", width=0,
                text_color=COLOR_MUTED, font=ctk.CTkFont(size=12), justify="left", anchor="w",
            )
            self.lbl_status.grid(row=0, column=0, sticky="ew", padx=(0, 12))
            btn_clone_frame.bind("<Configure>", lambda event: self.lbl_status.configure(wraplength=max(100, event.width - 174)))
            self.btn_clone = ctk.CTkButton(btn_clone_frame, text="Depoları ekle", fg_color=COLOR_ACCENT, text_color=COLOR_BG, hover_color="#7dd3fc", height=36, corner_radius=10, font=ctk.CTkFont(weight="bold"), width=150, command=self.start_clone)
            self.btn_clone.grid(row=0, column=1, sticky="e")

            self.prog = ctk.CTkProgressBar(self.url_frame, progress_color=COLOR_ACCENT, height=5)
            self.prog.set(0)

            # List section
            self.list_header = ctk.CTkFrame(self.page_repos, fg_color="transparent")
            self.list_header.grid(row=1, column=0, sticky="ew", pady=(12, 6))
            self.lbl_collection = ctk.CTkLabel(self.list_header, text="Repo Koleksiyonu", font=ctk.CTkFont(size=20, weight="bold"))
            self.lbl_collection.pack(side="left")

            self.cat_var = ctk.StringVar(value="Tümü")
            self.cb_cat = ctk.CTkOptionMenu(self.list_header, variable=self.cat_var, values=["Tümü", "AI-ML", "Security", "Web", "Tools", "Python", "Other"], fg_color=COLOR_PANEL, button_color=COLOR_PANEL, command=lambda e: self.filter_list())
            self.cb_cat.pack(side="right")

            self.ent_search = ctk.CTkEntry(self.page_repos, placeholder_text="Depo ara…", height=45, fg_color=COLOR_SIDE, border_color=COLOR_PANEL)
            self.ent_search.grid(row=2, column=0, sticky="ew", pady=(0, 8))
            self.ent_search.bind("<KeyRelease>", lambda e: self.filter_list())

            self.scroll_list = ctk.CTkScrollableFrame(self.page_repos, height=100, fg_color=COLOR_INPUT, corner_radius=16, border_width=1, border_color=COLOR_PANEL, scrollbar_button_color="#304c72")
            self.scroll_list.grid(row=3, column=0, sticky="nsew")

            self.lbl_path = ctk.CTkLabel(self.page_repos, text="", text_color=COLOR_MUTED, font=ctk.CTkFont(size=11))
            self.lbl_path.grid(row=4, column=0, sticky="w", pady=(6, 0))

        def setup_trending_page(self):
            frame = ctk.CTkFrame(self.page_trending, fg_color=COLOR_SIDE, corner_radius=20, border_width=1, border_color=COLOR_PANEL)
            frame.pack(fill="both", expand=True, padx=20, pady=20)
            header = ctk.CTkFrame(frame, fg_color="transparent")
            header.pack(fill="x", padx=40, pady=(40, 20))
            ctk.CTkLabel(header, text="🔥 GitHub Trendleri", font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")
            self.btn_refresh_t = ctk.CTkButton(header, text="Yenile", width=100, fg_color=COLOR_PANEL, command=self.load_trends)
            self.btn_refresh_t.pack(side="right")
            self.list_t = ctk.CTkScrollableFrame(frame, fg_color=COLOR_BG, corner_radius=15)
            self.list_t.pack(fill="both", expand=True, padx=40, pady=(0, 40))

        def load_trends(self):
            self.trends_requested = True
            for w in self.list_t.winfo_children(): w.destroy()
            ctk.CTkLabel(self.list_t, text="Yükleniyor... Lütfen bekleyin.", text_color="#94a3b8").pack(pady=50)
            self.btn_refresh_t.configure(state="disabled")
            def worker():
                try:
                    import datetime as dt
                    d = (dt.datetime.now() - dt.timedelta(days=7)).strftime("%Y-%m-%d")
                    url = f"https://api.github.com/search/repositories?q=created:>{d}&sort=stars&order=desc"
                    req = urllib.request.Request(url, headers={"User-Agent": "EnpaiManage"})
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        data = json.loads(resp.read().decode())
                        self.after(0, lambda: self.disp_trends(data.get("items", [])[:20]))
                except Exception as e: self.after(0, lambda error=str(e): self.disp_trends_err(error))
            threading.Thread(target=worker, daemon=True).start()

        def disp_trends_err(self, e):
            for w in self.list_t.winfo_children(): w.destroy()
            ctk.CTkLabel(self.list_t, text=f"Hata: {e}", text_color=COLOR_DANGER).pack(pady=50)
            self.btn_refresh_t.configure(state="normal")

        def disp_trends(self, items):
            for w in self.list_t.winfo_children(): w.destroy()
            if not items: ctk.CTkLabel(self.list_t, text="Trend bulunamadı.", text_color="#94a3b8").pack(pady=50)
            for item in items:
                f = ctk.CTkFrame(self.list_t, fg_color=COLOR_PANEL, corner_radius=10)
                f.pack(fill="x", pady=5, padx=10, ipady=5)
                lbl = ctk.CTkLabel(f, text=f"🔥 {item['full_name']} (⭐ {item.get('stargazers_count')} | 💻 {item.get('language') or '?'})", font=ctk.CTkFont(size=14, weight="bold"), text_color=COLOR_TEXT)
                lbl.pack(side="left", padx=15)
                btn = ctk.CTkButton(f, text="İndir", width=80, fg_color=COLOR_BTN, command=lambda u=item['html_url']: self.clone_trend(u))
                btn.pack(side="right", padx=15)
            self.btn_refresh_t.configure(state="normal")

        def clone_trend(self, url):
            if self.cloning:
                return
            self.show_page(self.page_repos)
            self.url_in.delete("0.0", "end")
            self.url_in.insert("0.0", url)
            self.start_clone()

        def setup_settings_page(self):
            frame = ctk.CTkFrame(self.page_settings, fg_color=COLOR_SIDE, corner_radius=20, border_width=1, border_color=COLOR_PANEL)
            frame.pack(fill="both", expand=True, padx=20, pady=20)

            ctk.CTkLabel(frame, text="⚙️ Uygulama Ayarları", font=ctk.CTkFont(size=22, weight="bold")).pack(anchor="w", padx=40, pady=(40, 30))

            self.g_ed = self.create_setting_field(frame, "Groq API anahtarı (isteğe bağlı)", self.cfg.get("groq_key", ""), is_pass=True)

            ctk.CTkLabel(frame, text="Klonlama Ana Klasörü", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=40, pady=(0, 5))
            dir_frame = ctk.CTkFrame(frame, fg_color="transparent")
            dir_frame.pack(fill="x", padx=40, pady=(0, 30))
            self.d_ed = ctk.CTkEntry(dir_frame, height=45, fg_color=COLOR_BG, border_color=COLOR_PANEL)
            self.d_ed.insert(0, self.cfg.get("repos_dir") or DEFAULT_REPOS_DIR)
            self.d_ed.pack(side="left", fill="x", expand=True, padx=(0, 10))
            ctk.CTkButton(dir_frame, text="Klasör Seç", fg_color=COLOR_PANEL, width=110, height=45, command=self.browse).pack(side="left")

            ctk.CTkButton(frame, text="💾 Değişiklikleri Kaydet", fg_color=COLOR_BTN, font=ctk.CTkFont(weight="bold"), height=50, width=200, command=self.save_sets).pack(anchor="e", padx=40, pady=(10, 40))

        def create_setting_field(self, parent, label, value, is_pass=False):
            ctk.CTkLabel(parent, text=label, font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=40, pady=(0, 5))
            ent = ctk.CTkEntry(parent, height=45, fg_color=COLOR_BG, border_color=COLOR_PANEL, show="*" if is_pass else "")
            ent.insert(0, value)
            ent.pack(fill="x", padx=40, pady=(0, 20))
            return ent

        def gen_readme(self):
            if not self.records: return
            md = "# 🌌 My Repository Collection\n\nGenerated by Enous / Enpai Dev\n\n"
            cats = {}
            for r in self.records:
                c = r['category']
                if c not in cats: cats[c] = []
                cats[c].append(r)
            for c, rs in cats.items():
                md += f"### 📂 {c}\n"
                for r in rs: md += f"- **[{r['name']}](https://github.com/{r['name']})**: {r.get('description','No description')}\n"
                md += "\n"
            save_p = filedialog.asksaveasfilename(defaultextension=".md", filetypes=[("Markdown Files", "*.md")])
            if save_p:
                with open(save_p, "w", encoding="utf-8") as f: f.write(md)
                messagebox.showinfo("Başarılı", "Profil README dosyası oluşturuldu!")

        def browse(self):
            p = filedialog.askdirectory(initialdir=self.d_ed.get())
            if p: self.d_ed.delete(0, "end"); self.d_ed.insert(0, p)

        def save_sets(self):
            if self.cloning:
                return
            if self.config_error:
                messagebox.showerror("Ayarlar okunamadı", f"{CONFIG_FILE}\n{self.config_error}", parent=self)
                return
            cfg = {**self.cfg, "repos_dir": self.d_ed.get().strip(), "groq_key": self.g_ed.get().strip()}
            try:
                save_config(cfg)
            except OSError as error:
                messagebox.showerror("Ayarlar kaydedilemedi", str(error), parent=self)
                return
            self.cfg.update(cfg)
            self.show_page(self.page_repos)
            self.load_repos()

        def load_repos(self):
            try:
                r_dir = collection_dir(self.cfg)
                self.records = load_records(r_dir / "repos.json")
            except (OSError, ValueError) as error:
                self.records = []
                self.lbl_status.configure(text=f"Koleksiyon okunamadı: {error}", text_color=COLOR_DANGER)
                self.filter_list()
                return
            self.lbl_path.configure(text=f"Koleksiyon klasörü: {r_dir}")
            self.filter_list()

        def filter_list(self):
            for widget in self.scroll_list.winfo_children(): widget.destroy()
            search, cat = self.ent_search.get().lower(), self.cat_var.get()
            visible = [
                record for record in reversed(self.records)
                if search in record["name"].lower() and (cat == "Tümü" or record["category"] == cat)
            ]
            self.lbl_collection.configure(text=f"Repo Koleksiyonu · {len(visible)}")
            if not visible:
                message = (
                    "Filtreye uyan depo yok." if self.records
                    else "İlk deponuzu eklemek için yukarıya GitHub bağlantısını yazın."
                )
                ctk.CTkLabel(self.scroll_list, text=message, text_color=COLOR_MUTED, wraplength=320).pack(padx=14, pady=22)
            for record in visible:
                self.create_repo_item(record)

        def create_repo_item(self, repo_data):
            btn = ctk.CTkButton(self.scroll_list, text=f"  {repo_data['name']}   ·   {repo_data['category']}",
                                fg_color=COLOR_BG, hover_color=COLOR_PANEL, text_color=COLOR_TEXT, anchor="w", height=44, corner_radius=10,
                                font=ctk.CTkFont(size=13), command=lambda r=repo_data: DetailsDialog(self, r, self.cfg, self.load_repos))
            btn.pack(fill="x", pady=4, padx=8)

        def start_clone(self):
            urls = [u for u in self.url_in.get("0.0", "end").split('\n') if u.strip()]
            if not urls or self.btn_clone.cget("state") == "disabled": return
            try:
                base_dir = collection_dir(self.cfg)
            except (OSError, ValueError) as error:
                self.lbl_status.configure(text=str(error), text_color=COLOR_DANGER)
                return
            self.cloning = True
            self.btn_clone.configure(state="disabled")
            self.lbl_status.configure(text_color=COLOR_MUTED)
            self.prog.pack(fill="x", padx=16, pady=(0, 12))
            self.prog.set(0)
            q = queue.Queue()
            def worker():
                total, success = len(urls), 0
                errors = []
                failed_urls = []
                for index, url in enumerate(urls):
                    q.put(("prog", f"İşleniyor: {index + 1}/{total}", index / total))
                    try:
                        clone_repository(url, base_dir)
                        success += 1
                    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
                        errors.append(str(error))
                        failed_urls.append(url)
                q.put(("done", success, errors, failed_urls))
            def check_queue():
                try:
                    while True:
                        msg = q.get_nowait()
                        if msg[0] == "prog": self.lbl_status.configure(text=msg[1]); self.prog.set(msg[2])
                        elif msg[0] == "done":
                            _, success, errors, failed_urls = msg
                            status = f"{success} repo indirildi."
                            if errors:
                                status += f" {len(errors)} hata. {errors[0][:180]}"
                            self.lbl_status.configure(text=status, text_color=COLOR_DANGER if errors else COLOR_SUCCESS)
                            self.cloning = False
                            self.btn_clone.configure(state="normal")
                            self.prog.pack_forget()
                            self.load_repos()
                            self.url_in.delete("0.0", "end")
                            if errors:
                                self.url_in.insert("0.0", "\n".join(failed_urls))
                            return
                except queue.Empty: pass
                self.after(100, check_queue)
            threading.Thread(target=worker, daemon=True).start(); check_queue()

def main():
    if not GUI_MODE:
        print(f"Arayüz başlatılamadı: {GUI_ERROR}", file=sys.stderr)
        print("Bağımlılıkları kurmak için kurulum.bat dosyasını çalıştırın.", file=sys.stderr)
        return 1
    app = EnpaiGUI()
    app.mainloop()
    return 0

if __name__ == "__main__":
    sys.exit(main())
