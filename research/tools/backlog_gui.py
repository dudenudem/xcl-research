#!/usr/bin/env python3
"""XCL backlog GUI: browse the plan and keep dated notes on tasks.

    python3 tools/backlog_gui.py [backlog.json]

Notes are stored per task in backlog.json:

    "notes": [{"date": "2026-11-29", "time": "21:04", "text": "..."}]

The window writes the file in place on every note change. The previous version
is copied to backlog.json.bak, and the new text goes to a temporary file that is
renamed over backlog.json, so an interrupted save cannot truncate the backlog.
If an agent rewrites backlog.json while the window is open, the note is appended
to the reloaded file by id instead of clobbering that rewrite.

The theme choice is remembered in ~/.config/xcl-backlog-gui.json; without one,
a dark GTK/GNOME session starts the window in dark mode.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox, ttk

STATUSES = ["todo", "doing", "done", "deferred"]
GROUPINGS = [("initiative", "group: initiative"), ("lane", "group: lane"),
             ("level", "group: level"), ("none", "group: none")]
NO_GROUP = ""

PALETTES = {
    "light": {
        "bg": "#fbfbfd", "card": "#ffffff", "fg": "#1b1d25", "muted": "#5d6274",
        "line": "#dfe2ea", "chip": "#eef0f6", "entry": "#ffffff", "select": "#dbe2fb",
        "accent": "#3556d4", "todo": "#7a8094", "doing": "#a86400", "done": "#1c7a4b",
        "deferred": "#8a8f9e",
    },
    "dark": {
        "bg": "#15171e", "card": "#1c1f29", "fg": "#e7e9f1", "muted": "#9aa0b4",
        "line": "#2b2f3b", "chip": "#252a37", "entry": "#1c1f29", "select": "#2f3a5c",
        "accent": "#8fa4ff", "todo": "#9aa0b4", "doing": "#e0a34a", "done": "#58c98d",
        "deferred": "#7a8090",
    },
}


def project_root():
    return Path(__file__).resolve().parent.parent


def config_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return Path(base) / "xcl-backlog-gui.json"


def system_prefers_dark():
    if "dark" in os.environ.get("GTK_THEME", "").lower():
        return True
    for key in ("color-scheme", "gtk-theme"):
        try:
            result = subprocess.run(
                ["gsettings", "get", "org.gnome.desktop.interface", key],
                capture_output=True, text=True, timeout=2)
        except (OSError, subprocess.SubprocessError):
            continue
        if "dark" in result.stdout.lower():
            return True
    return False


def load_theme():
    try:
        theme = json.loads(config_path().read_text(encoding="utf-8")).get("theme")
        if theme in PALETTES:
            return theme
    except (OSError, ValueError, AttributeError):
        pass
    return "dark" if system_prefers_dark() else "light"


def save_theme(theme):
    try:
        path = config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"theme": theme}, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass


def load_backlog(path):
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        raise ValueError("%s: not a backlog (no tasks array)" % path)
    for task in data["tasks"]:
        normalize_notes(task)
    return data


def normalize_notes(task):
    notes = task.get("notes")
    if notes is None:
        return
    if not isinstance(notes, list):
        notes = [notes]
    for index, note in enumerate(notes):
        if not isinstance(note, dict):
            notes[index] = {"date": "", "time": "", "text": str(note)}
    task["notes"] = notes


def save_backlog(path, data):
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".%s." % path.name, suffix=".tmp",
                               dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        if path.exists():
            shutil.copy2(path, path.with_name(path.name + ".bak"))
            os.chmod(tmp, path.stat().st_mode & 0o777)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def compute_levels(tasks):
    """Longest dependency chain ending at each active task; deferred excluded."""
    active = {t["id"]: t for t in tasks if t.get("status") != "deferred"}
    depth = {}

    def visit(task_id, trail):
        if task_id in depth:
            return depth[task_id]
        if task_id in trail:
            depth[task_id] = 0
            return 0
        deps = [d for d in active[task_id].get("depends") or [] if d in active]
        trail.add(task_id)
        depth[task_id] = 1 + max((visit(d, trail) for d in deps), default=-1)
        trail.discard(task_id)
        return depth[task_id]

    for task_id in active:
        visit(task_id, set())
    return depth


def notes_of(task):
    notes = task.get("notes")
    return notes if isinstance(notes, list) else []


def note_when(note):
    return " ".join(part for part in (note.get("date", ""), note.get("time", "")) if part)


def task_number(task_id):
    match = re.search(r"\d+", task_id)
    return int(match.group()) if match else 0


class ScrollFrame(ttk.Frame):
    """Vertically scrolling container; put widgets into `.body`."""

    def __init__(self, master, on_resize=None, **kwargs):
        super().__init__(master, **kwargs)
        self.on_resize = on_resize
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.body = ttk.Frame(self.canvas, padding=(18, 16), style="Card.TFrame")
        self._window = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.body.bind("<Configure>", self._sync)
        self.canvas.bind("<Configure>", self._resized)

    def _sync(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.itemconfigure(self._window, width=self.canvas.winfo_width())

    def _resized(self, _event=None):
        self._sync()
        if self.on_resize:
            self.on_resize()

    def clear(self):
        for child in self.body.winfo_children():
            child.destroy()
        self.canvas.yview_moveto(0)

    def scroll(self, units):
        first, last = self.canvas.yview()
        if first <= 0.0 and last >= 1.0:
            return
        self.canvas.yview_scroll(units, "units")


class App(tk.Tk):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.data = None
        self.stamp = None
        self.selected_id = None
        self.level = {}
        self.wrapped = []
        self.compose = None
        self.theme = load_theme()
        self.palette = PALETTES[self.theme]
        self.title("XCL backlog — %s" % path.name)
        self.geometry("1320x900")
        self.minsize(900, 560)
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        self._build()
        self._apply_theme()
        self._load(quiet=True)
        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<Button-4>", self._wheel)
        self.bind_all("<Button-5>", self._wheel)
        self.bind("<Control-f>", self._focus_search)
        self.bind("<Control-r>", lambda _e: self._load())

    # -- widgets ---------------------------------------------------------
    def _font(self, size, weight="normal"):
        family = tkfont.nametofont("TkDefaultFont").actual("family")
        return (family, size, weight)

    def _build(self):
        header = ttk.Frame(self, padding=(14, 12, 14, 0))
        header.pack(fill="x")
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="XCL backlog", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        self.theme_button = ttk.Button(header, text="Dark mode", command=self._toggle_theme)
        self.theme_button.grid(row=0, column=1, sticky="e")
        self.subtitle = ttk.Label(header, text="Plan and per-task notes · %s" % self.path.name,
                                  style="Sub.TLabel")
        self.subtitle.grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 0))

        top = ttk.Frame(self, padding=(14, 10, 14, 6))
        top.pack(fill="x")
        top.columnconfigure(1, weight=1)

        ttk.Label(top, text="Filter").grid(row=0, column=0, padx=(0, 6))
        self.search = ttk.Entry(top)
        self.search.grid(row=0, column=1, sticky="ew")
        self.search.bind("<KeyRelease>", lambda _e: self.refresh())
        self.search.bind("<Escape>", lambda _e: (self.search.delete(0, "end"), self.refresh()))

        self.status_filter = ttk.Combobox(top, state="readonly", width=12, values=["any status"])
        self.status_filter.set("any status")
        self.status_filter.grid(row=0, column=2, padx=6)
        self.status_filter.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        self.grouping = ttk.Combobox(top, state="readonly", width=17,
                                     values=[label for _, label in GROUPINGS])
        self.grouping.set(GROUPINGS[0][1])
        self.grouping.grid(row=0, column=3, padx=(0, 6))
        self.grouping.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        ttk.Button(top, text="Reload", command=lambda: self._load()).grid(row=0, column=4)

        self.stats = ttk.Label(top, text="", style="Muted.TLabel")
        self.stats.grid(row=1, column=0, columnspan=4, sticky="w", pady=(7, 0))
        ttk.Label(top, text="Ctrl+F filter · Ctrl+R reload",
                  style="Muted.TLabel").grid(row=1, column=4, sticky="e", pady=(7, 0))

        self.panes = ttk.Panedwindow(self, orient="horizontal")
        self.panes.pack(fill="both", expand=True, padx=14, pady=(0, 12))

        left = ttk.Frame(self.panes)
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(left, columns=("title", "status", "notes"),
                                 show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Task")
        self.tree.column("#0", width=96, stretch=False)
        for column, heading, width in (("title", "Title", 150), ("status", "Status", 66),
                                       ("notes", "Notes", 54)):
            self.tree.heading(column, text=heading)
            self.tree.column(column, width=width, minwidth=120 if column == "title" else 40,
                             stretch=(column == "title"), anchor="w")
        self.tree_scroll = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.tree_scroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree_scroll.grid(row=0, column=1, sticky="ns")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.panes.add(left, weight=3)

        self.detail = ScrollFrame(self.panes, on_resize=self._reflow)
        self.panes.add(self.detail, weight=4)
        self.after(60, self._place_sash)

    # -- theme -----------------------------------------------------------
    def _apply_theme(self):
        p = PALETTES[self.theme]
        self.palette = p
        dark = self.theme == "dark"
        self.theme_button.configure(text="Light mode" if dark else "Dark mode")
        self.configure(background=p["bg"])

        style = ttk.Style(self)
        style.configure(".", background=p["bg"], foreground=p["fg"], fieldbackground=p["entry"],
                        bordercolor=p["line"], lightcolor=p["line"], darkcolor=p["line"],
                        troughcolor=p["bg"], focuscolor=p["accent"])
        style.configure("Treeview", background=p["card"], fieldbackground=p["card"],
                        foreground=p["fg"], bordercolor=p["line"], rowheight=24)
        style.map("Treeview", background=[("selected", p["select"])],
                  foreground=[("selected", p["fg"])])
        style.configure("Treeview.Heading", background=p["chip"], foreground=p["muted"],
                        relief="flat", bordercolor=p["line"])
        style.map("Treeview.Heading", background=[("active", p["select"])])
        style.configure("TFrame", background=p["bg"])
        style.configure("Card.TFrame", background=p["card"])
        style.configure("TLabel", background=p["bg"], foreground=p["fg"])
        style.configure("Card.TLabel", background=p["card"], foreground=p["fg"])
        style.configure("Muted.TLabel", background=p["bg"], foreground=p["muted"])
        style.configure("CardMuted.TLabel", background=p["card"], foreground=p["muted"])
        style.configure("Sub.TLabel", background=p["bg"], foreground=p["muted"],
                        font=self._font(10))
        style.configure("Title.TLabel", background=p["bg"], foreground=p["fg"],
                        font=self._font(18, "bold"))
        style.configure("CardH1.TLabel", background=p["card"], foreground=p["fg"],
                        font=self._font(15, "bold"))
        style.configure("CardH2.TLabel", background=p["card"], foreground=p["muted"],
                        font=self._font(10, "bold"))
        style.configure("TButton", background=p["chip"], foreground=p["fg"],
                        bordercolor=p["line"], lightcolor=p["chip"], darkcolor=p["chip"],
                        focuscolor=p["accent"], padding=(8, 4))
        style.map("TButton", background=[("active", p["select"]), ("pressed", p["select"])],
                  foreground=[("disabled", p["muted"])])
        style.configure("TEntry", fieldbackground=p["entry"], foreground=p["fg"],
                        bordercolor=p["line"], insertcolor=p["fg"])
        style.configure("TCombobox", fieldbackground=p["entry"], background=p["chip"],
                        foreground=p["fg"], arrowcolor=p["fg"], bordercolor=p["line"])
        style.map("TCombobox", fieldbackground=[("readonly", p["entry"])],
                  foreground=[("readonly", p["fg"])])
        style.configure("TPanedwindow", background=p["bg"])
        for name in ("Vertical.TScrollbar", "TScrollbar"):
            style.configure(name, background=p["chip"], troughcolor=p["bg"],
                            bordercolor=p["bg"], arrowcolor=p["muted"],
                            lightcolor=p["chip"], darkcolor=p["chip"])
            style.map(name, background=[("active", p["select"])])
        style.configure("TSeparator", background=p["line"])

        self.option_add("*TCombobox*Listbox.background", p["card"])
        self.option_add("*TCombobox*Listbox.foreground", p["fg"])
        self.option_add("*TCombobox*Listbox.selectBackground", p["select"])
        self.option_add("*TCombobox*Listbox.selectForeground", p["fg"])

        self.detail.canvas.configure(background=p["card"], highlightthickness=1,
                                     highlightbackground=p["line"], highlightcolor=p["line"])
        for status in ("todo", "doing", "done", "deferred"):
            self.tree.tag_configure(status, foreground=p[status])
        if self.compose is not None and self.compose.winfo_exists():
            self._paint_text(self.compose)

    def _paint_text(self, widget):
        p = self.palette
        widget.configure(background=p["entry"], foreground=p["fg"],
                         insertbackground=p["fg"], selectbackground=p["select"],
                         selectforeground=p["fg"], highlightbackground=p["line"],
                         highlightcolor=p["accent"])

    def _toggle_theme(self):
        self.theme = "light" if self.theme == "dark" else "dark"
        self._apply_theme()
        save_theme(self.theme)

    # -- data ------------------------------------------------------------
    def _load(self, quiet=False):
        try:
            data = load_backlog(self.path)
            stamp = self._file_stamp()
        except (OSError, ValueError) as error:
            if not quiet:
                messagebox.showerror("Backlog", "Could not read %s:\n%s" % (self.path, error))
            self.stats.configure(text="cannot read %s: %s" % (self.path, error))
            return
        self.data = data
        self.stamp = stamp
        self.level = compute_levels(data["tasks"])
        self._fill_filters()
        keep = self.selected_id if self.task(self.selected_id) else None
        self.selected_id = keep
        self.refresh()
        if keep:
            self.render_detail(self.task(keep))
        else:
            self._show_empty()
        self._report_load()

    def _report_load(self):
        tasks = self.data["tasks"]
        counts = {}
        for task in tasks:
            key = task.get("status") or "—"
            counts[key] = counts.get(key, 0) + 1
        parts = ["%d %s" % (counts[s], s) for s in STATUSES if s in counts]
        parts.append("%d with notes" % sum(1 for task in tasks if notes_of(task)))
        self.stats.configure(text=" · ".join(parts))

    def _file_stamp(self):
        info = self.path.stat()
        return (info.st_mtime_ns, info.st_size)

    def _stale(self):
        try:
            return self._file_stamp() != self.stamp
        except OSError:
            return True

    def task(self, task_id):
        if not self.data or not task_id:
            return None
        for task in self.data["tasks"]:
            if task["id"] == task_id:
                return task
        return None

    def _fill_filters(self):
        present = {task.get("status") for task in self.data["tasks"] if task.get("status")}
        values = ["any status"] + [s for s in STATUSES if s in present]
        values += sorted(s for s in present if s not in STATUSES)
        self.status_filter.configure(values=values)
        if self.status_filter.get() not in values:
            self.status_filter.set("any status")

    def _persist(self):
        try:
            save_backlog(self.path, self.data)
        except Exception as error:
            messagebox.showerror("Backlog", "Could not write %s:\n%s\n\n"
                                           "Your change is still in this window." % (self.path, error))
            return False
        self.stamp = self._file_stamp()
        return True

    # -- list ------------------------------------------------------------
    def _group_key(self, task):
        grouping = self.grouping.get()
        if grouping.endswith("level"):
            return "L" + str(self.level.get(task["id"], "—"))
        if grouping.endswith("lane"):
            return task.get("lane") or "—"
        if grouping.endswith("initiative"):
            return task.get("initiative") or "—"
        return NO_GROUP

    @staticmethod
    def _group_order(key):
        match = re.fullmatch(r"L(\d+)", key)
        return (0, int(match.group(1))) if match else (1, key.lower())

    def _matches(self, task, query, status):
        if status != "any status" and task.get("status") != status:
            return False
        if not query:
            return True
        hay = " ".join([
            task.get("id", ""), task.get("title", ""), task.get("lane", ""),
            task.get("work_item", ""), task.get("gate", ""), task.get("initiative", ""),
            " ".join(task.get("files") or []),
            " ".join(note.get("text", "") for note in notes_of(task)),
        ]).lower()
        return query in hay

    def refresh(self):
        if not self.data:
            return
        query = self.search.get().strip().lower()
        status = self.status_filter.get()
        rows = [task for task in self.data["tasks"] if self._matches(task, query, status)]
        rows.sort(key=lambda task: (self.level.get(task["id"], 99), task_number(task["id"])))

        groups = {}
        for task in rows:
            groups.setdefault(self._group_key(task), []).append(task)

        self.tree.delete(*self.tree.get_children())
        for index, (key, members) in enumerate(sorted(groups.items(), key=lambda kv: self._group_order(kv[0]))):
            parent = ""
            if key != NO_GROUP:
                parent = "group:%d" % index
                self.tree.insert("", "end", iid=parent, text="%s  (%d)" % (key, len(members)),
                                 open=True)
            for task in members:
                status = task.get("status") or ""
                self.tree.insert(
                    parent, "end", iid=task["id"],
                    text=task["id"],
                    values=(task.get("title") or "(untitled)", status,
                            ("%d" % len(notes_of(task))) if notes_of(task) else ""),
                    tags=(status,) if status in STATUSES else (),
                )
        if self.selected_id and self.tree.exists(self.selected_id):
            self.tree.selection_set(self.selected_id)
            self.tree.see(self.selected_id)
        elif self.selected_id:
            self.selected_id = None
            self._show_empty()
        self._reflow()

    def _show_empty(self):
        self.detail.clear()
        self.wrapped = []
        self.compose = None
        self._para(self.detail.body,
                   "Select a task to read its spec and add notes.\n"
                   "Notes are written to %s (the previous version is kept as %s.bak)."
                   % (self.path.name, self.path.name), "CardMuted.TLabel")

    def _on_select(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            return
        if selection[0].startswith("group:"):
            self.tree.selection_remove(selection[0])
            return
        task = self.task(selection[0])
        if not task:
            return
        self.selected_id = task["id"]
        self.render_detail(task)

    # -- detail ----------------------------------------------------------
    def _place_sash(self):
        try:
            width = self.panes.winfo_width()
            self.panes.sashpos(0, max(300, min(460, int(width * 0.42))))
        except tk.TclError:
            pass

    def _reflow(self):
        wrap = max(240, self.detail.canvas.winfo_width() - 60)
        for label in self.wrapped:
            try:
                label.configure(wraplength=wrap)
            except tk.TclError:
                pass

    def _para(self, parent, text, style="Card.TLabel"):
        label = ttk.Label(parent, text=text, justify="left", anchor="w",
                          style=style, wraplength=520)
        label.pack(fill="x", pady=(0, 4))
        self.wrapped.append(label)
        return label

    def _section(self, parent, title):
        label = ttk.Label(parent, text=title.upper(), style="CardH2.TLabel")
        label.pack(fill="x", pady=(14, 3))
        return label

    def render_detail(self, task):
        body = self.detail.body
        self.detail.clear()
        self.wrapped = []
        self.compose = None
        if not task:
            self._para(body, "Select a task.", "CardMuted.TLabel")
            return

        title = ttk.Label(body, text=task.get("title") or "(untitled)",
                          style="CardH1.TLabel", justify="left", anchor="w", wraplength=520)
        title.pack(fill="x")
        self.wrapped.append(title)

        meta_bits = [task["id"]]
        for key, prefix in (("status", ""), ("lane", "lane "), ("work_item", "work "),
                            ("gate", "gate ")):
            if task.get(key):
                meta_bits.append(prefix + str(task[key]))
        meta_bits.append("L" + str(self.level.get(task["id"], "—")))
        meta = ttk.Label(body, text=" · ".join(meta_bits), style="CardMuted.TLabel",
                         justify="left", anchor="w", wraplength=520)
        meta.pack(fill="x", pady=(2, 8))
        self.wrapped.append(meta)

        facts = [
            ("Initiative", task.get("initiative") or "—"),
            ("Work item", task.get("work_item") or "—"),
            ("Lane", task.get("lane") or "—"),
            ("Gate", task.get("gate") or "—"),
            ("Parallel", "yes" if task.get("parallel") else ("no" if task.get("parallel") is not None else "—")),
            ("Depends on", ", ".join(task.get("depends") or []) or "none"),
        ]
        blocks = sorted(o["id"] for o in self.data["tasks"] if task["id"] in (o.get("depends") or []))
        if blocks:
            facts.append(("Blocks", ", ".join(blocks)))
        grid = ttk.Frame(body, style="Card.TFrame")
        grid.pack(fill="x", pady=(0, 2))
        grid.columnconfigure(1, weight=1)
        for row, (key, value) in enumerate(facts):
            ttk.Label(grid, text=key, style="CardMuted.TLabel").grid(
                row=row, column=0, sticky="nw", padx=(0, 12))
            label = ttk.Label(grid, text=value, justify="left", anchor="w",
                              style="Card.TLabel", wraplength=460)
            label.grid(row=row, column=1, sticky="nw")
            self.wrapped.append(label)

        if task.get("files"):
            self._section(body, "Files")
            for name in task["files"]:
                self._para(body, name)

        if task.get("standards"):
            self._section(body, "Standards")
            self._para(body, ", ".join(task["standards"]))

        for key, heading in (("spec", "Spec"), ("edge", "Edge cases"), ("tests", "Tests")):
            if task.get(key):
                self._section(body, heading)
                self._para(body, task[key])

        result = task.get("result")
        if isinstance(result, dict) and result:
            self._section(body, "Result")
            for key, value in result.items():
                if isinstance(value, list):
                    value = ", ".join(str(item) for item in value)
                elif isinstance(value, dict):
                    value = json.dumps(value, ensure_ascii=False)
                self._para(body, "%s: %s" % (key, value))

        if task.get("reference"):
            self._section(body, "Reference")
            self._para(body, task["reference"])
            if task.get("reference_source"):
                self._para(body, task["reference_source"], "CardMuted.TLabel")

        notes = notes_of(task)
        self._section(body, "Notes (%d)" % len(notes) if notes else "Notes")
        if not notes:
            self._para(body, "No notes yet.", "CardMuted.TLabel")
        for index, note in enumerate(notes):
            frame = ttk.Frame(body, style="Card.TFrame")
            frame.pack(fill="x", pady=(2, 8))
            head = ttk.Frame(frame, style="Card.TFrame")
            head.pack(fill="x")
            ttk.Label(head, text=note_when(note) or "note", style="CardMuted.TLabel").pack(side="left")
            ttk.Button(head, text="Delete", width=7,
                       command=lambda i=index: self.delete_note(i)).pack(side="right")
            self._para(frame, note.get("text", ""))

        self._compose_box(body)

    def _compose_box(self, body):
        ttk.Separator(body, orient="horizontal").pack(fill="x", pady=(14, 0))
        row = ttk.Frame(body, style="Card.TFrame")
        row.pack(fill="x", pady=(10, 0))
        ttk.Label(row, text="ADD A NOTE", style="CardH2.TLabel").pack(anchor="w")
        ttk.Label(row, text="for this task", style="CardMuted.TLabel").pack(anchor="w", pady=(1, 6))
        self.compose = tk.Text(row, height=4, wrap="word", undo=True,
                               font=self._font(10), borderwidth=0, relief="flat",
                               highlightthickness=1)
        self._paint_text(self.compose)
        self.compose.pack(fill="x")
        self.compose.bind("<Control-Return>", self._add_from_event)
        actions = ttk.Frame(row, style="Card.TFrame")
        actions.pack(fill="x", pady=(6, 0))
        ttk.Button(actions, text="Add note", command=self.add_note).pack(side="left")
        ttk.Label(actions, text="Ctrl+Enter", style="CardMuted.TLabel").pack(side="right")

    # -- notes -----------------------------------------------------------
    def _add_from_event(self, _event=None):
        self.add_note()
        return "break"

    def add_note(self):
        task = self.task(self.selected_id)
        if not task or self.compose is None or not self.compose.winfo_exists():
            return
        text = self.compose.get("1.0", "end-1c").strip()
        if not text:
            self.compose.focus_set()
            self.bell()
            return
        now = datetime.now()
        note = {"date": now.strftime("%Y-%m-%d"), "time": now.strftime("%H:%M"), "text": text}

        if self._stale():
            try:
                self.data = load_backlog(self.path)
            except (OSError, ValueError) as error:
                messagebox.showerror("Backlog", "backlog.json changed on disk and could not be "
                                                "reloaded:\n%s" % error)
                return
            self.stamp = self._file_stamp()
            self.level = compute_levels(self.data["tasks"])
            task = self.task(self.selected_id)
            if task is None:
                messagebox.showerror("Backlog", "%s is no longer in the reloaded backlog."
                                                % self.selected_id)
                return

        task["notes"] = notes_of(task) + [note]
        if not self._persist():
            task["notes"] = notes_of(task)[:-1]
            return
        self.refresh()
        self.render_detail(self.task(self.selected_id))
        self.after_idle(self._scroll_to_notes)
        self.stats.configure(text="note added to %s · saved %s · %s"
                                  % (task["id"], now.strftime("%H:%M"), self.path.name))

    def _scroll_to_notes(self):
        if self.compose is not None and self.compose.winfo_exists():
            self.update_idletasks()
            self.detail._sync()
            self.detail.canvas.yview_moveto(1.0)
            self.compose.focus_set()

    def delete_note(self, index):
        task = self.task(self.selected_id)
        if not task:
            return
        notes = notes_of(task)
        if not 0 <= index < len(notes):
            return
        if not messagebox.askyesno("Delete note",
                                   "Delete this note?\n\n%s" % notes[index].get("text", "")[:400],
                                   parent=self):
            return
        if self._stale():
            self._load()
            messagebox.showinfo("Backlog", "backlog.json changed on disk; reloaded. "
                                           "Select the note again to delete it.", parent=self)
            return
        removed = notes.pop(index)
        if not self._persist():
            notes.insert(index, removed)
            return
        self.refresh()
        self.render_detail(self.task(self.selected_id))
        self.after_idle(self._scroll_to_notes)

    # -- misc ------------------------------------------------------------
    def _wheel(self, event):
        widget = self.winfo_containing(event.x_root, event.y_root)
        while widget is not None and widget not in (self.detail.canvas, self.detail.body):
            widget = getattr(widget, "master", None)
        if widget is None:
            return
        if getattr(event, "num", None) == 4:
            self.detail.scroll(-3)
        elif getattr(event, "num", None) == 5:
            self.detail.scroll(3)
        elif getattr(event, "delta", 0):
            self.detail.scroll(-1 if event.delta > 0 else 1)

    def _focus_search(self, _event=None):
        self.search.focus_set()
        self.search.select_range(0, "end")
        return "break"


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("-")]
    if "-h" in argv[1:] or "--help" in argv[1:]:
        print(__doc__.strip())
        return 0
    path = Path(args[0]).expanduser().resolve() if args else project_root() / "backlog.json"
    if not path.exists():
        print("no such backlog: %s" % path, file=sys.stderr)
        return 1
    App(path).mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
