# -*- coding: utf-8 -*-
import os
import re
import sys
import json
import subprocess
import tkinter as tk
from tkinter import messagebox

# ====== НАСТРОЙКИ ======
SERVICE_FILE = "service.bat"
TASK_NAME = "ZLauncherAutostart"
APP_TITLE = "ZLauncher"
# =======================

NO_WINDOW = 0x08000000
NEW_CONSOLE = 0x00000010

BG = "#14161c"
CARD = "#1d2029"
ACCENT = "#4f8cff"
ACCENT_H = "#6aa0ff"
ROW = "#232734"
ROW_H = "#2f3547"
SECOND = "#2a2f3c"
SECOND_H = "#363c4d"
TEXT = "#e8eaf0"
MUTED = "#8a90a2"
OK = "#4cd18a"
ERR = "#ff6b6b"


def app_dir():
    """Папка, где лежит ZLauncher.exe (или .py при запуске из исходника)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


FOLDER = app_dir()
CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "ZLauncher")
CONFIG = os.path.join(CONFIG_DIR, "config.json")


# ---------- конфиг ----------
def load_cfg():
    try:
        with open(CONFIG, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_cfg(cfg):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False)
    except Exception:
        pass


# ---------- файлы ----------
def natural_key(s):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", s.lower())]


def list_bats():
    try:
        names = [f for f in os.listdir(FOLDER)
                 if f.lower().endswith(".bat") and f.lower() != SERVICE_FILE.lower()]
    except OSError:
        return []
    names.sort(key=lambda n: (n.lower() != "general.bat", natural_key(n)))
    return names


def run_bat(name, status):
    path = os.path.join(FOLDER, name)
    if not os.path.isfile(path):
        status(f"Файл не найден: {name}", ERR)
        messagebox.showerror(APP_TITLE, f"Не найден файл:\n{path}")
        return False
    try:
        subprocess.Popen(f'cmd.exe /c "{path}"', cwd=FOLDER, creationflags=NEW_CONSOLE)
        status(f"Запущено: {name}", OK)
        return True
    except Exception as e:
        status(f"Ошибка: {e}", ERR)
        return False


# ---------- автозапуск ----------
def exe_path():
    if getattr(sys, "frozen", False):
        return sys.executable
    return os.path.abspath(__file__)


def autostart_enabled():
    r = subprocess.run(["schtasks", "/Query", "/TN", TASK_NAME],
                       capture_output=True, creationflags=NO_WINDOW)
    return r.returncode == 0


def set_autostart(enable):
    if enable:
        if getattr(sys, "frozen", False):
            target = f'"{exe_path()}" --autorun'
        else:
            target = f'"{sys.executable}" "{exe_path()}" --autorun'
        r = subprocess.run(
            ["schtasks", "/Create", "/F", "/TN", TASK_NAME, "/TR", target,
             "/SC", "ONLOGON", "/RL", "HIGHEST"],
            capture_output=True, creationflags=NO_WINDOW)
    else:
        r = subprocess.run(["schtasks", "/Delete", "/F", "/TN", TASK_NAME],
                           capture_output=True, creationflags=NO_WINDOW)
    return r.returncode == 0


# ---------- интерфейс ----------
class HoverButton(tk.Label):
    def __init__(self, master, text, command, bg, hover, font=("Segoe UI Semibold", 11),
                 anchor="center", pady=9, padx=12):
        super().__init__(master, text=text, bg=bg, fg="white", cursor="hand2",
                         font=font, anchor=anchor, pady=pady, padx=padx)
        self._bg, self._hover = bg, hover
        self.bind("<Enter>", lambda e: self.config(bg=self._hover))
        self.bind("<Leave>", lambda e: self.config(bg=self._bg))
        self.bind("<Button-1>", lambda e: command())


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        try:
            base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
            self.iconbitmap(os.path.join(base, "icon.ico"))
        except Exception:
            pass
        self.geometry("440x700")
        self.minsize(400, 520)
        self.configure(bg=BG)

        self.cfg = load_cfg()
        self.last = self.cfg.get("last")
        self.bats = list_bats()

        tk.Label(self, text="ZLauncher", bg=BG, fg=TEXT,
                 font=("Segoe UI Semibold", 20)).pack(pady=(18, 0))
        tk.Label(self, text=f"Найдено файлов: {len(self.bats)}", bg=BG, fg=MUTED,
                 font=("Segoe UI", 9)).pack(pady=(0, 10))

        # поиск
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self.fill_list())
        entry = tk.Entry(self, textvariable=self.search_var, bg=CARD, fg=TEXT,
                         insertbackground=TEXT, relief="flat", font=("Segoe UI", 11))
        entry.pack(fill="x", padx=20, ipady=7)

        # нижняя часть пакуем раньше списка, чтобы она не обрезалась
        bottom = tk.Frame(self, bg=BG)
        bottom.pack(side="bottom", fill="x", padx=20, pady=(8, 14))

        self.status_lbl = tk.Label(bottom, text="Готово", bg=BG, fg=MUTED,
                                   font=("Segoe UI", 9), wraplength=380)
        self.status_lbl.pack(side="bottom", pady=(8, 0))

        self.auto_var = tk.BooleanVar(value=autostart_enabled())
        tk.Checkbutton(bottom, text="Автозапуск с Windows (запускает последний выбранный)",
                       variable=self.auto_var, command=self.on_auto, bg=BG, fg=TEXT,
                       selectcolor=CARD, activebackground=BG, activeforeground=TEXT,
                       font=("Segoe UI", 9)).pack(side="bottom", pady=(8, 0))

        HoverButton(bottom, f"⚙  {SERVICE_FILE}", self.on_service, SECOND, SECOND_H
                    ).pack(side="bottom", fill="x")

        # прокручиваемый список кнопок
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True, padx=20, pady=10)
        self.canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0)
        sb = tk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=BG)
        self.win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>",
                        lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.win, width=e.width))
        self.bind_all("<MouseWheel>",
                      lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))

        self.fill_list()

        if not self.bats:
            self.status(f"Рядом с программой нет .bat файлов.\nПапка: {FOLDER}", ERR)

    def fill_list(self):
        for w in self.inner.winfo_children():
            w.destroy()
        q = self.search_var.get().strip().lower()
        for name in self.bats:
            if q and q not in name.lower():
                continue
            title = name[:-4]
            is_last = (name == self.last)
            label = ("★  " if is_last else "▶  ") + title
            HoverButton(self.inner, label, lambda n=name: self.on_pick(n),
                        ACCENT if is_last else ROW,
                        ACCENT_H if is_last else ROW_H,
                        font=("Segoe UI", 10), anchor="w", pady=8
                        ).pack(fill="x", pady=2)
        self.canvas.yview_moveto(0)

    def status(self, text, color=MUTED):
        self.status_lbl.config(text=text, fg=color)

    def on_pick(self, name):
        if run_bat(name, self.status):
            self.last = name
            self.cfg["last"] = name
            save_cfg(self.cfg)
            self.fill_list()

    def on_service(self):
        run_bat(SERVICE_FILE, self.status)

    def on_auto(self):
        want = self.auto_var.get()
        if set_autostart(want):
            self.status("Автозапуск включён" if want else "Автозапуск выключен", OK)
        else:
            self.auto_var.set(not want)
            self.status("Не удалось изменить автозапуск (нужны права администратора)", ERR)


if __name__ == "__main__":
    app = App()
    if "--autorun" in sys.argv and app.last:
        run_bat(app.last, app.status)
        app.iconify()
    app.mainloop()
