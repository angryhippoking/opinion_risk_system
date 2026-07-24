"""
数据库后台管理界面 — 双击即可运行
==============================
功能：浏览 / 新增 / 编辑 / 删除 / 搜索 / 统计
默认操作 db/config.json 指向的数据库，可随时切换到其他 .db 文件
"""
import sys
import os
import json
import threading
from pathlib import Path
from datetime import datetime

os.chdir(Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker

from db.models import Base, OpinionRaw, OpinionCleaned, Alert, Report, SourceStatus

PAGE_SIZE = 50
MAX_TEXT_LEN = 60
FONT_UI = ("Microsoft YaHei UI", 9)
FONT_MONO = ("Cascadia Code", 9)

# ── 配色方案 ────────────────────────────────────────────────
C = {
    "bg0":      "#16161e",   # 主背景
    "bg1":      "#1e1e2a",   # 次级背景
    "bg2":      "#2a2a3a",   # 输入框背景
    "fg0":      "#e2e2f0",   # 主文字
    "fg1":      "#9da0b8",   # 次级文字
    "blue":     "#7aa2f7",   # 强调蓝
    "green":    "#9ece6a",   # 成功绿
    "red":      "#f7768e",   # 错误红
    "orange":   "#e0af68",   # 警告橙
    "purple":   "#bb9af7",   # 紫色
    "border":   "#3b3b52",   # 边框
    "sel":      "#364a82",   # 选中行
    "heading":  "#1f2335",   # 表头背景
}

MODELS = {
    "原始舆情 (raw)":        OpinionRaw,
    "清洗舆情 (cleaned)":    OpinionCleaned,
    "预警 (alerts)":          Alert,
    "报告 (reports)":         Report,
    "信息源状态 (sources)":   SourceStatus,
}

TABLE_ICONS = {
    "原始舆情 (raw)":        "📥",
    "清洗舆情 (cleaned)":    "🧹",
    "预警 (alerts)":          "🚨",
    "报告 (reports)":         "📊",
    "信息源状态 (sources)":   "📡",
}


def _default_db_path():
    cfg = Path(__file__).resolve().parent / "config.json"
    if cfg.exists():
        with open(cfg, "r", encoding="utf-8") as f:
            rel = json.load(f).get("db_path", "data/opinion_risk.db")
        return str(Path(__file__).resolve().parent.parent / rel)
    return str(Path(__file__).resolve().parent.parent / "data" / "opinion_risk.db")


def _col_type(col) -> str:
    name = col.name.lower()
    t = str(col.type).upper()
    if col.primary_key:
        return "pk"
    if name in ("cleaned",):
        return "bool"
    if "BOOLEAN" in t:
        return "bool"
    if any(x in t for x in ("INTEGER", "INT")):
        return "int"
    if any(x in t for x in ("FLOAT", "REAL", "NUMERIC")):
        return "float"
    if any(x in t for x in ("TEXT", "VARCHAR", "STRING", "CLOB")):
        return "text"
    if any(x in t for x in ("DATETIME", "DATE", "TIMESTAMP")):
        return "datetime"
    return "text"


def _col_default(col, for_new: bool) -> str:
    t = _col_type(col)
    if t == "pk":
        return "(自增)"
    if t == "datetime":
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S") if for_new else ""
    if t == "bool":
        return "0"
    return ""


class DBManagerApp:
    def __init__(self, parent=None):
        self._embedded = parent is not None
        if self._embedded:
            self.root = parent
        else:
            self.root = tk.Tk()
            self.root.title("数据库后台管理")
            self.root.geometry("1024x680")
            self.root.minsize(800, 500)
            self.root.resizable(True, True)

        self.root.configure(bg=C["bg0"])

        self._setup_theme()
        self._db_path = _default_db_path()
        self._engine = None
        self._Session = None
        self._current_rows = []
        self._page = 0
        self._filter_text = tk.StringVar()

        self._build_engine()
        Base.metadata.create_all(bind=self._engine)
        self._build_ui()
        self._refresh()

    # ── 主题 ────────────────────────────────────────────────

    def _setup_theme(self):
        style = ttk.Style()
        style.theme_use("clam")

        # 全局默认
        style.configure(".", background=C["bg0"], foreground=C["fg0"], font=FONT_UI)

        # Frame
        style.configure("TFrame", background=C["bg0"])
        style.configure("Card.TFrame", background=C["bg1"], relief="flat")

        # Label
        style.configure("TLabel", background=C["bg0"], foreground=C["fg0"], font=FONT_UI)
        style.configure("Title.TLabel", font=("Microsoft YaHei UI", 13, "bold"), foreground=C["fg0"])
        style.configure("Subtitle.TLabel", font=("Microsoft YaHei UI", 9), foreground=C["fg1"])
        style.configure("PathLabel.TLabel", font=FONT_MONO, foreground=C["blue"], background=C["bg0"])
        style.configure("Count.TLabel", foreground=C["purple"], font=("Microsoft YaHei UI", 9, "bold"))

        # Button
        style.configure("TButton", font=FONT_UI, padding=(12, 5),
                        background=C["bg2"], foreground=C["fg0"],
                        borderwidth=0, focusthickness=0)
        style.map("TButton", background=[("active", C["border"]), ("pressed", C["sel"])])
        style.configure("Accent.TButton", font=FONT_UI, padding=(12, 5),
                        background=C["blue"], foreground=C["bg0"],
                        borderwidth=0, focusthickness=0)
        style.map("Accent.TButton", background=[("active", "#89b4fa"), ("pressed", "#6c9cf5")])
        style.configure("Danger.TButton", font=FONT_UI, padding=(12, 5),
                        background=C["bg2"], foreground=C["red"],
                        borderwidth=0, focusthickness=0)
        style.map("Danger.TButton", background=[("active", C["border"]), ("pressed", C["sel"])])
        style.configure("Small.TButton", font=("Microsoft YaHei UI", 8), padding=(8, 3))

        # Entry
        style.configure("TEntry", fieldbackground=C["bg2"], foreground=C["fg0"],
                        borderwidth=1, relief="flat", insertcolor=C["fg0"])
        style.map("TEntry", fieldbackground=[("focus", C["bg2"])],
                  bordercolor=[("focus", C["blue"])])

        # Combobox
        style.configure("TCombobox", fieldbackground=C["bg2"], foreground=C["fg0"],
                        arrowcolor=C["fg0"], borderwidth=1)
        style.map("TCombobox", fieldbackground=[("readonly", C["bg2"]), ("focus", C["bg2"])],
                  bordercolor=[("focus", C["blue"])])
        self.root.option_add("*TCombobox*Listbox*Font", FONT_UI)
        self.root.option_add("*TCombobox*Listbox*Background", C["bg2"])
        self.root.option_add("*TCombobox*Listbox*Foreground", C["fg0"])
        self.root.option_add("*TCombobox*Listbox*SelectBackground", C["sel"])
        self.root.option_add("*TCombobox*Listbox*SelectForeground", C["fg0"])

        # Separator
        style.configure("TSeparator", background=C["border"])

        # Treeview
        style.configure("Treeview", font=FONT_UI, background=C["bg1"], foreground=C["fg0"],
                        fieldbackground=C["bg1"], borderwidth=0, rowheight=28)
        style.configure("Treeview.Heading", font=("Microsoft YaHei UI", 9, "bold"),
                        background=C["heading"], foreground=C["blue"],
                        borderwidth=0, relief="flat", padding=(6, 4))
        style.map("Treeview.Heading", background=[("active", C["border"])])
        style.map("Treeview", background=[("selected", C["sel"])],
                  foreground=[("selected", C["fg0"])])

        # Scrollbar
        style.configure("TScrollbar", background=C["bg1"], troughcolor=C["bg0"],
                        borderwidth=0, arrowsize=14)
        style.map("TScrollbar", background=[("active", C["border"])])

        # Scrollbar for Canvas (form)
        style.configure("Vertical.TScrollbar", background=C["bg1"], troughcolor=C["bg0"])

        # Progressbar
        style.configure("TProgressbar", troughcolor=C["bg0"], background=C["blue"], borderwidth=0)

        # Panes
        style.configure("TPanedwindow", background=C["bg0"])

    # ── 引擎管理 ────────────────────────────────────────────

    def _build_engine(self):
        self._engine = create_engine(
            f"sqlite:///{self._db_path}", echo=False,
            connect_args={"check_same_thread": False},
        )
        self._Session = sessionmaker(bind=self._engine, autocommit=False, autoflush=False)

    def _get_session(self):
        return self._Session()

    def _switch_db(self, new_path):
        old = self._db_path
        try:
            self._db_path = new_path
            self._build_engine()
            Base.metadata.create_all(bind=self._engine)
            self._db_label.config(text=self._db_path)
            self._page = 0
            self._filter_text.set("")
            self._refresh()
            self._set_status(f"✅ 已切换到 {Path(self._db_path).name}")
        except Exception as e:
            self._db_path = old
            self._build_engine()
            messagebox.showerror("切换失败", f"无法打开数据库:\n{new_path}\n\n{str(e)}")

    # ── UI 布局 ────────────────────────────────────────────

    def _build_ui(self):
        # === 顶部标题栏 ===
        header = ttk.Frame(self.root)
        header.pack(fill=tk.X, padx=0, pady=0)

        header_inner = ttk.Frame(header, style="Card.TFrame")
        header_inner.pack(fill=tk.X, padx=8, pady=(8, 0))

        left = ttk.Frame(header_inner, style="Card.TFrame")
        left.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4, pady=6)

        ttk.Label(left, text="🗄 数据库后台管理", style="Title.TLabel").pack(anchor=tk.W)
        self._db_label = ttk.Label(left, text=self._db_path, style="PathLabel.TLabel")
        self._db_label.pack(anchor=tk.W, pady=(1, 0))

        # 数据库操作
        db_actions = ttk.Frame(header_inner, style="Card.TFrame")
        db_actions.pack(side=tk.RIGHT, padx=4, pady=6)
        ttk.Button(db_actions, text="📂 选择数据库", style="Small.TButton", command=self._choose_db).pack(side=tk.LEFT, padx=2)
        ttk.Button(db_actions, text="🔄 恢复默认", style="Small.TButton", command=self._reset_db).pack(side=tk.LEFT, padx=2)

        # === 工具栏 ===
        toolbar = ttk.Frame(self.root, style="Card.TFrame")
        toolbar.pack(fill=tk.X, padx=8, pady=(6, 0))

        # 左: 表选择 + 筛选
        ttk.Label(toolbar, text="📋 表", font=FONT_UI).pack(side=tk.LEFT, padx=(8, 4))
        self._table_combo = ttk.Combobox(
            toolbar, values=list(MODELS.keys()), state="readonly", width=22,
        )
        self._table_combo.current(0)
        self._table_combo.bind("<<ComboboxSelected>>", self._on_table_change)
        self._table_combo.pack(side=tk.LEFT, padx=2)

        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=4)

        ttk.Label(toolbar, text="🔍", font=FONT_UI).pack(side=tk.LEFT, padx=(0, 2))
        self._filter_entry = ttk.Entry(toolbar, textvariable=self._filter_text, width=18)
        self._filter_entry.bind("<Return>", lambda e: self._refresh())
        self._filter_entry.pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="搜索", style="Small.TButton", command=self._refresh).pack(side=tk.LEFT, padx=2)

        self._count_label = ttk.Label(toolbar, text="0 条", style="Count.TLabel")
        self._count_label.pack(side=tk.LEFT, padx=(12, 4))

        # 右: 操作按钮
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.RIGHT, fill=tk.Y, padx=4, pady=4)
        ttk.Button(toolbar, text="📊 统计", style="Small.TButton", command=self._show_stats).pack(side=tk.RIGHT, padx=2)
        ttk.Button(toolbar, text="📐 表结构", style="Small.TButton", command=self._show_schema).pack(side=tk.RIGHT, padx=2)
        ttk.Button(toolbar, text="🔄 刷新", style="Small.TButton", command=self._refresh).pack(side=tk.RIGHT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.RIGHT, fill=tk.Y, padx=6, pady=4)
        ttk.Button(toolbar, text="🗑 批量删除", style="Small.TButton", command=self._delete_row).pack(side=tk.RIGHT, padx=2)
        ttk.Button(toolbar, text="✏ 编辑", style="Small.TButton", command=self._edit_row).pack(side=tk.RIGHT, padx=2)
        ttk.Button(toolbar, text="➕ 新增", style="Small.TButton", command=self._add_row).pack(side=tk.RIGHT, padx=2)

        # === 表格 ===
        tree_frame = ttk.Frame(self.root, style="Card.TFrame")
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)

        self._tree = ttk.Treeview(tree_frame, show="headings", selectmode="extended")
        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL)
        hsb = ttk.Scrollbar(tree_frame, orient=tk.HORIZONTAL)
        self._tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.configure(command=self._tree.yview)
        hsb.configure(command=self._tree.xview)

        self._tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)

        self._tree.bind("<Double-1>", self._on_double_click)
        self._tree.bind("<Delete>", lambda e: self._delete_row())

        # 交替行色
        self._tree.tag_configure("even", background=C["bg1"])
        self._tree.tag_configure("odd", background="#1c1c28")

        # === 底部分页栏 ===
        pager = ttk.Frame(self.root, style="Card.TFrame")
        pager.pack(fill=tk.X, padx=8, pady=(0, 6))

        pager_inner = ttk.Frame(pager, style="Card.TFrame")
        pager_inner.pack(padx=4, pady=4)

        ttk.Button(pager_inner, text="◀ 上一页", style="Small.TButton", command=self._prev_page).pack(side=tk.LEFT, padx=2)
        self._page_label = ttk.Label(pager_inner, text="第 1 页", foreground=C["fg1"])
        self._page_label.pack(side=tk.LEFT, padx=10)
        ttk.Button(pager_inner, text="下一页 ▶", style="Small.TButton", command=self._next_page).pack(side=tk.LEFT, padx=2)

        ttk.Separator(pager_inner, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=12)

        ttk.Button(pager_inner, text="⏮ 首页", style="Small.TButton", command=self._first_page).pack(side=tk.LEFT, padx=2)
        ttk.Button(pager_inner, text="尾页 ⏭", style="Small.TButton", command=self._last_page).pack(side=tk.LEFT, padx=2)

        ttk.Label(pager_inner, text="每页", foreground=C["fg1"]).pack(side=tk.RIGHT, padx=(0, 2))
        self._page_size_var = tk.StringVar(value=str(PAGE_SIZE))
        ps_combo = ttk.Combobox(pager_inner, textvariable=self._page_size_var,
                                values=["20", "50", "100", "200"], state="readonly", width=5)
        ps_combo.bind("<<ComboboxSelected>>", lambda e: self._refresh())
        ps_combo.pack(side=tk.RIGHT, padx=4)

        # === 状态栏 ===
        status_frame = ttk.Frame(self.root, style="Card.TFrame")
        status_frame.pack(fill=tk.X, padx=8, pady=(0, 8))

        status_inner = ttk.Frame(status_frame, style="Card.TFrame")
        status_inner.pack(fill=tk.X, padx=6, pady=3)

        self._status = ttk.Label(status_inner, text="就绪", foreground=C["fg1"], font=("Microsoft YaHei UI", 8))
        self._status.pack(side=tk.LEFT)

        ttk.Label(status_inner, text="Ctrl/Shift 多选 · 双击编辑 · Delete 删除 · 滚轮翻页",
                  foreground=C["border"], font=("Microsoft YaHei UI", 8)).pack(side=tk.RIGHT)

    # ── 数据库选择 ──────────────────────────────────────────

    def _choose_db(self):
        path = filedialog.askopenfilename(
            title="选择 SQLite 数据库",
            filetypes=[("SQLite 数据库", "*.db"), ("所有文件", "*.*")],
            initialdir=str(Path(self._db_path).parent),
        )
        if path:
            self._switch_db(path)

    def _reset_db(self):
        self._switch_db(_default_db_path())

    # ── 数据加载 ────────────────────────────────────────────

    def _get_model(self):
        return MODELS.get(self._table_combo.get(), OpinionRaw)

    def _on_table_change(self, event):
        self._page = 0
        self._filter_text.set("")
        self._refresh()

    def _refresh(self):
        """在主线程执行 SQLite 查询，无需线程（本地数据库毫秒级响应）"""
        self._set_status("⏳ 加载中...")
        model = MODELS.get(self._table_combo.get(), OpinionRaw)
        keyword = self._filter_text.get().strip()
        page_size = int(self._page_size_var.get())
        offset = self._page * page_size

        db = self._get_session()
        try:
            q = db.query(model)
            total_before = q.count()

            if keyword:
                filters = []
                for c in model.__table__.columns:
                    t = str(c.type)
                    if any(x in t for x in ("TEXT", "VARCHAR", "String")):
                        filters.append(c.contains(keyword))
                    elif any(x in t for x in ("INTEGER", "Integer", "INT")):
                        try:
                            filters.append(c == int(keyword))
                        except ValueError:
                            pass
                if filters:
                    from sqlalchemy import or_
                    q = q.filter(or_(*filters))

            total = q.count() if keyword else total_before
            rows = q.order_by(model.id.desc()).offset(offset).limit(page_size).all()
            self._current_rows = rows
            cols = [c.name for c in model.__table__.columns]
            self._populate_tree(cols, rows, total)
        except Exception as e:
            self._set_status(f"❌ 查询出错: {e}")
        finally:
            db.close()

    def _populate_tree(self, cols, rows, total):
        self._tree.delete(*self._tree.get_children())
        self._tree["columns"] = cols

        for c in cols:
            self._tree.heading(c, text=c, command=lambda col=c: self._sort_by(col))
            self._tree.column(c, width=120, minwidth=60, stretch=True)

        for i, row in enumerate(rows):
            values = []
            for c in cols:
                val = getattr(row, c, "")
                if val is None:
                    val = ""
                elif isinstance(val, datetime):
                    val = val.strftime("%m-%d %H:%M")
                elif isinstance(val, str) and len(val) > MAX_TEXT_LEN:
                    val = val[:MAX_TEXT_LEN] + "..."
                values.append(val)
            tag = "even" if i % 2 == 0 else "odd"
            self._tree.insert("", tk.END, values=values, iid=str(row.id), tags=(tag,))

        ps = int(self._page_size_var.get())
        total_pages = max(1, (total + ps - 1) // ps)
        self._count_label.config(text=f"{total} 条")
        self._page_label.config(text=f"第 {self._page + 1} / {total_pages} 页")
        icon = TABLE_ICONS.get(self._table_combo.get(), "")
        self._set_status(f"{icon} 已加载 {len(rows)} 条 · 共 {total} 条")

    # ── 分页 ────────────────────────────────────────────────

    def _first_page(self):
        self._page = 0
        self._refresh()

    def _last_page(self):
        model = self._get_model()
        page_size = int(self._page_size_var.get())
        db = self._get_session()
        try:
            total = db.query(func.count(model.id)).scalar()
            self._page = max(0, (total - 1) // page_size)
            self._refresh()
        finally:
            db.close()

    def _prev_page(self):
        if self._page > 0:
            self._page -= 1
            self._refresh()

    def _next_page(self):
        self._page += 1
        self._refresh()

    def _sort_by(self, col):
        self._refresh()

    # ── 新增 / 编辑 / 删除 ──────────────────────────────────

    def _get_selected_ids(self):
        sel = self._tree.selection()
        if not sel:
            messagebox.showinfo("提示", "请先在表格中选中至少一行")
            return []
        return [int(s) for s in sel]

    def _add_row(self):
        self._open_edit_form(row=None)

    def _edit_row(self):
        sel = self._tree.selection()
        if not sel:
            messagebox.showinfo("提示", "请先选中一行")
            return
        if len(sel) > 1:
            messagebox.showinfo("提示", "编辑仅支持单行，请取消多选后重试")
            return
        rid = int(sel[0])
        model = self._get_model()
        db = self._get_session()
        try:
            row = db.query(model).filter(model.id == rid).first()
            if row:
                self._open_edit_form(row=row)
        finally:
            db.close()

    def _on_double_click(self, event):
        self._edit_row()

    def _delete_row(self):
        sel = self._tree.selection()
        if not sel:
            messagebox.showinfo("提示", "请先选中至少一行")
            return
        ids = [int(s) for s in sel]
        n = len(ids)
        msg = f"确定要删除选中的 {n} 条记录吗？" if n > 1 else f"确定要删除 ID={ids[0]} 吗？"
        if not messagebox.askyesno("确认删除", f"{msg}\n\n此操作不可恢复。"):
            return

        model = self._get_model()
        db = self._get_session()
        try:
            db.query(model).filter(model.id.in_(ids)).delete(synchronize_session="fetch")
            db.commit()
            self._refresh()
            self._set_status(f"🗑 已删除 {n} 条记录")
        except Exception as e:
            db.rollback()
            messagebox.showerror("删除失败", str(e))
        finally:
            db.close()

    # ── 编辑表单 ────────────────────────────────────────────

    def _open_edit_form(self, row=None):
        model = self._get_model()
        cols = [c for c in model.__table__.columns]
        is_new = (row is None)

        # ── 窗口尺寸：固定 720×560，字段少时自动缩小 ──
        BASE_W, BASE_H = 720, 560
        n_fields = len(cols)
        if n_fields <= 5:
            form_h = BASE_H - 160
        elif n_fields <= 8:
            form_h = BASE_H
        else:
            # 字段多时，text 内容加高度
            extra = 0
            for c in cols:
                if _col_type(c) == "text":
                    val_temp = getattr(row, c.name, "") if row is not None else ""
                    extra += min(140, max(0, ((val_temp or "").count("\n") + 1) * 12))
            form_h = min(BASE_H + extra, self.root.winfo_screenheight() - 120)

        title = "➕ 新增记录" if is_new else f"✏ 编辑记录 — ID {row.id}"
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry(f"{BASE_W}x{int(form_h)}")
        win.minsize(460, 320)
        win.transient(self.root)
        win.grab_set()
        win.configure(bg=C["bg0"])

        # 标题
        hdr = ttk.Frame(win, style="Card.TFrame")
        hdr.pack(fill=tk.X, padx=8, pady=(8, 4))

        icon = "➕" if is_new else "✏"
        label = "新增记录" if is_new else f"编辑记录 #{row.id}  —  {model.__tablename__}"
        ttk.Label(hdr, text=f"{icon}  {label}", font=("Microsoft YaHei UI", 12, "bold"),
                  foreground=C["blue"]).pack(side=tk.LEFT, padx=4, pady=4)

        # 滚动区域
        canvas = tk.Canvas(win, bg=C["bg0"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(win, orient=tk.VERTICAL)
        form_frame = ttk.Frame(canvas, style="Card.TFrame")
        form_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=form_frame, anchor="nw", tags="form")
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.configure(command=canvas.yview)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 鼠标滚轮
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel, add="+")
        win.bind("<Destroy>", lambda e: canvas.unbind_all("<MouseWheel>"))

        # 自适应画布宽度
        def _resize_canvas(event):
            canvas.itemconfig("form", width=event.width)
        canvas.bind("<Configure>", _resize_canvas)

        entries = {}
        row_num = 0

        for col in cols:
            ct = _col_type(col)
            val = getattr(row, col.name, "") if row is not None else _col_default(col, for_new=True)
            if val is None:
                val = ""

            lbl_text = col.name
            if col.primary_key:
                lbl_text += "  🔒"
            elif not col.nullable:
                lbl_text += "  *"

            # 标签颜色
            fg = C["fg1"] if col.primary_key else (C["orange"] if not col.nullable else C["fg0"])
            lbl = ttk.Label(form_frame, text=lbl_text, font=FONT_UI, foreground=fg)
            lbl.grid(row=row_num, column=0, sticky=tk.NE, padx=(12, 6), pady=4)

            if ct == "pk":
                e = tk.Entry(form_frame, font=FONT_MONO, width=60, readonlybackground=C["bg2"],
                             fg=C["fg1"], bg=C["bg2"], insertbackground=C["fg0"],
                             relief=tk.FLAT, borderwidth=0, highlightthickness=0, state="readonly")
                e.insert(0, str(val))
                e.grid(row=row_num, column=1, sticky=tk.EW, padx=(0, 12), pady=4, ipady=3)

            elif ct == "bool":
                var = tk.StringVar(value="1" if val else "0")
                cb = ttk.Combobox(form_frame, textvariable=var, values=["0", "1"], width=58, state="readonly")
                cb.grid(row=row_num, column=1, sticky=tk.EW, padx=(0, 12), pady=4)
                cb.bind("<<ComboboxSelected>>", lambda e: None)
                entries[col.name] = var

            elif ct == "text":
                text_lines = str(val).count("\n") + 1 if val else 1
                text_h = max(3, min(15, int(text_lines * 1.5)))
                text_widget = tk.Text(form_frame, width=60, height=text_h, wrap=tk.WORD,
                                      font=FONT_MONO, fg=C["fg0"], bg=C["bg2"],
                                      insertbackground=C["fg0"],
                                      relief=tk.FLAT, borderwidth=0, highlightthickness=1,
                                      highlightbackground=C["border"],
                                      highlightcolor=C["blue"],
                                      padx=6, pady=4)
                text_widget.insert("1.0", str(val))
                text_widget.grid(row=row_num, column=1, sticky=tk.EW, padx=(0, 12), pady=4)
                entries[col.name] = text_widget

            else:
                e = tk.Entry(form_frame, font=FONT_MONO, width=60,
                             fg=C["fg0"], bg=C["bg2"], insertbackground=C["fg0"],
                             relief=tk.FLAT, borderwidth=0, highlightthickness=1,
                             highlightbackground=C["border"],
                             highlightcolor=C["blue"])
                e.insert(0, str(val))
                e.grid(row=row_num, column=1, sticky=tk.EW, padx=(0, 12), pady=4, ipady=3)
                entries[col.name] = e

            row_num += 1

        # ── 按钮：置于数据字段下方、右对齐 ──
        btn_row = ttk.Frame(form_frame, style="Card.TFrame")
        btn_row.grid(row=row_num, column=1, sticky=tk.E, padx=(0, 12), pady=(8, 4))
        row_num += 1

        # 错误提示 — 置左，仅出错时可见
        status_lbl = tk.Label(form_frame, text="", font=("Microsoft YaHei UI", 8),
                              fg=C["red"], bg=C["bg1"], anchor=tk.W)

        _orig_cfg = status_lbl.config
        def _auto_cfg(**kw):
            _orig_cfg(**kw)
            if kw.get("text"):
                status_lbl.grid(row=row_num, column=0, columnspan=2, sticky=tk.W, padx=12, pady=(2, 0))
            else:
                status_lbl.grid_remove()
        status_lbl.config = _auto_cfg

        save_text = "💾 保存" if is_new else "💾 更新"
        ttk.Button(btn_row, text=save_text, command=lambda: self._save_record(
            win, model, cols, entries, is_new, row, status_lbl)).pack(side=tk.RIGHT, padx=3)
        ttk.Button(btn_row, text="取消", command=win.destroy).pack(side=tk.RIGHT, padx=3)

        form_frame.columnconfigure(1, weight=1)

    def _save_record(self, win, model, cols, entries, is_new, existing_row, status_lbl):
        values = {}
        for col in cols:
            w = entries.get(col.name)
            if w is None:
                continue
            ct = _col_type(col)
            raw = w.get("1.0", tk.END).strip() if isinstance(w, tk.Text) else w.get().strip()

            try:
                if ct == "int":
                    values[col.name] = int(raw) if raw else None
                elif ct == "float":
                    values[col.name] = float(raw) if raw else None
                elif ct == "bool":
                    values[col.name] = bool(int(raw)) if raw else False
                elif ct == "datetime":
                    values[col.name] = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S") if raw else None
                else:
                    values[col.name] = raw if raw else None
            except ValueError as e:
                status_lbl.config(text=f"✖ 字段 [{col.name}] 格式错误: {e}", fg=C["red"])
                return

        for col in cols:
            if not col.nullable and not col.primary_key:
                v = values.get(col.name)
                if v is None or v == "":
                    status_lbl.config(text=f"✖ 字段 [{col.name}] 为必填", fg=C["red"])
                    return

        db = self._get_session()
        try:
            if is_new:
                new_row = model(**values)
                db.add(new_row)
                db.flush()
                new_id = new_row.id
                db.commit()
                self._set_status(f"✅ 已新增 ID={new_id}")
            else:
                update_dict = {col.name: values[col.name] for col in cols if not col.primary_key}
                db.query(model).filter(model.id == existing_row.id).update(update_dict)
                db.commit()
                self._set_status(f"✅ 已更新 ID={existing_row.id}")

            win.destroy()
            self._refresh()
        except Exception as e:
            db.rollback()
            status_lbl.config(text=f"✖ 保存失败: {e}", fg=C["red"])

    # ── 统计 ────────────────────────────────────────────────

    def _show_stats(self):
        db = self._get_session()
        try:
            lines = []
            sep = "─" * 50

            lines.append("📊  数据库统计")
            lines.append(sep)
            lines.append(f"  文件: {Path(self._db_path).name}")
            lines.append(sep)

            tables = [
                ("📥 opinions_raw",    OpinionRaw),
                ("🧹 opinions_cleaned", OpinionCleaned),
                ("🚨 alerts",           Alert),
                ("📊 reports",          Report),
                ("📡 sources_status",   SourceStatus),
            ]
            for name, model in tables:
                cnt = db.query(func.count(model.id)).scalar()
                lines.append(f"  {name:<30s} {cnt:>8,d}")

            cleaned_cnt = db.query(func.count(OpinionCleaned.id)).scalar()
            if cleaned_cnt > 0:
                lines.append("")
                lines.append("📈  情感分布 (sentiment_label)")
                rows = db.query(OpinionCleaned.sentiment_label, func.count()).group_by(
                    OpinionCleaned.sentiment_label).all()
                for label, cnt in rows:
                    emoji = {"positive": "🟢", "negative": "🔴", "neutral": "🟡"}.get(label, "⚪")
                    lines.append(f"      {emoji} {label or '(未分析)':<24s} {cnt:>8,d}")

                lines.append("")
                lines.append("⚠  风险分布 (risk_level)")
                rows = db.query(OpinionCleaned.risk_level, func.count()).group_by(
                    OpinionCleaned.risk_level).all()
                for level, cnt in rows:
                    emoji = {"high": "🔴", "medium": "🟠", "low": "🟢"}.get(level, "⚪")
                    lines.append(f"      {emoji} {level or '(未评估)':<24s} {cnt:>8,d}")

                lines.append("")
                lines.append("🌐  语种 Top 5 (lang)")
                rows = db.query(OpinionCleaned.lang, func.count()).group_by(
                    OpinionCleaned.lang).order_by(func.count().desc()).limit(5).all()
                for lang, cnt in rows:
                    lines.append(f"      {lang:<26s} {cnt:>8,d}")

            alert_cnt = db.query(func.count(Alert.id)).scalar()
            if alert_cnt > 0:
                lines.append("")
                lines.append("🚨  预警状态 (alerts)")
                rows = db.query(Alert.status, func.count()).group_by(Alert.status).all()
                for s, cnt in rows:
                    lines.append(f"      {s:<26s} {cnt:>8,d}")

            lines.append("")
            lines.append(sep)
            self._show_text_window("📊 数据库统计", "\n".join(lines))
        finally:
            db.close()

    def _show_schema(self):
        schemas = {
            "📥 opinions_raw": [
                ("id", "INTEGER PK"), ("source_name", "VARCHAR(200) *"), ("source_category", "VARCHAR(50) *"),
                ("url", "VARCHAR(2048) *"), ("title", "VARCHAR(1000)"), ("content", "TEXT *"),
                ("lang", "VARCHAR(10) *"), ("raw_html", "TEXT"), ("collected_at", "DATETIME *"), ("published_at", "DATETIME"), ("cleaned", "BOOLEAN *"),
            ],
            "🧹 opinions_cleaned": [
                ("id", "INTEGER PK"), ("raw_id", "INTEGER FK *"), ("text", "TEXT *"), ("lang", "VARCHAR(10) *"),
                ("word_count", "INTEGER *"), ("cleaned_at", "DATETIME *"),
                ("sentiment_label", "VARCHAR(10)"), ("sentiment_score", "FLOAT"),
                ("risk_level", "VARCHAR(10)"), ("risk_type", "VARCHAR(30)"),
                ("entities", "TEXT JSON"), ("summary", "TEXT"), ("analyzed_at", "DATETIME"),
            ],
            "🚨 alerts": [
                ("id", "INTEGER PK"), ("opinion_id", "INTEGER FK *"), ("level", "VARCHAR(10) *"),
                ("rule", "VARCHAR(100) *"), ("title", "VARCHAR(500) *"), ("message", "TEXT *"),
                ("status", "VARCHAR(20) *"), ("created_at", "DATETIME *"), ("resolved_at", "DATETIME"),
            ],
            "📊 reports": [
                ("id", "INTEGER PK"), ("title", "VARCHAR(500) *"), ("type", "VARCHAR(20) *"),
                ("time_start", "DATETIME *"), ("time_end", "DATETIME *"),
                ("content", "TEXT Markdown *"), ("generated_at", "DATETIME *"),
            ],
            "📡 sources_status": [
                ("id", "INTEGER PK"), ("name", "VARCHAR(200) UNIQUE *"), ("category", "VARCHAR(50) *"),
                ("last_crawl_at", "DATETIME"), ("last_success_at", "DATETIME"),
                ("articles_collected", "INTEGER *"), ("status", "VARCHAR(20) *"), ("error_log", "TEXT"),
            ],
        }
        lines = []
        for table, cols in schemas.items():
            lines.append(f"\n┌─ {table} {'─' * (46 - len(table))}")
            for name, typ in cols:
                lines.append(f"│  {name:<25s} {typ}")
            lines.append("└" + "─" * 52)
        self._show_text_window("📐 表结构", "\n".join(lines))

    def _show_text_window(self, title, content):
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry("640x520")
        win.transient(self.root)
        win.configure(bg=C["bg0"])

        text = scrolledtext.ScrolledText(win, wrap=tk.WORD, font=FONT_MONO,
                                         bg=C["bg1"], fg=C["fg0"],
                                         insertbackground=C["fg0"],
                                         relief=tk.FLAT, borderwidth=0,
                                         highlightthickness=0,
                                         padx=10, pady=8)
        text.pack(fill=tk.BOTH, expand=True)

        # 颜色高亮
        text.tag_config("accent", foreground=C["blue"])
        text.tag_config("danger", foreground=C["red"])
        text.tag_config("warn", foreground=C["orange"])
        text.tag_config("dim", foreground=C["fg1"])
        text.tag_config("header", foreground=C["purple"], font=("Microsoft YaHei UI", 11, "bold"))

        text.insert(tk.END, content)
        text.config(state=tk.DISABLED)

    def _set_status(self, text):
        self._status.config(text=text)


def main():
    app = DBManagerApp()  # 无参=独立窗口
    app.root.mainloop()


if __name__ == "__main__":
    main()
