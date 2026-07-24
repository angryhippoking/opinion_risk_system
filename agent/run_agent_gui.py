"""
智能体管理界面 — 提示词 / 环境配置 / 知识库 / Agent 测试
====================================================
双击即可运行，不写入数据库。
"""
import sys, os, json, re, threading
from pathlib import Path
from datetime import datetime, timedelta

os.chdir(Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog

# ── 配色 ──
C = {
    "bg0": "#16161e", "bg1": "#1e1e2a", "bg2": "#2a2a3a",
    "fg0": "#e2e2f0", "fg1": "#9da0b8", "blue": "#7aa2f7",
    "green": "#9ece6a", "red": "#f7768e", "orange": "#e0af68",
    "purple": "#bb9af7", "border": "#3b3b52", "sel": "#364a82",
    "heading": "#1f2335",
}
FONT_UI = ("Microsoft YaHei UI", 9)
FONT_MONO = ("Cascadia Code", 9)

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
SAMPLES_PATH = Path(__file__).resolve().parent.parent / "data" / "samples" / "historical_cases.json"


class AgentManagerApp:
    def __init__(self, parent=None):
        self._embedded = parent is not None
        if self._embedded:
            self.root = parent
        else:
            self.root = tk.Tk()
            self.root.title("智能体管理平台")
            self.root.geometry("1060x700")
            self.root.minsize(900, 580)

        self.root.configure(bg=C["bg0"])
        self._setup_theme()
        self._build_ui()
        self._load_prompts()
        self._load_env()
        self._load_samples()

    def _setup_theme(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", background=C["bg0"], foreground=C["fg0"], font=FONT_UI)
        style.configure("TFrame", background=C["bg0"])
        style.configure("Card.TFrame", background=C["bg1"])
        style.configure("TLabel", background=C["bg0"], foreground=C["fg0"])
        style.configure("TButton", font=FONT_UI, padding=(10, 4), background=C["bg2"], foreground=C["fg0"], borderwidth=0)
        style.map("TButton", background=[("active", C["border"])])
        style.configure("Accent.TButton", padding=(10, 4), background=C["blue"], foreground=C["bg0"], borderwidth=0)
        style.map("Accent.TButton", background=[("active", "#89b4fa")])
        style.configure("Small.TButton", font=("Microsoft YaHei UI", 8), padding=(6, 2))
        style.configure("TEntry", fieldbackground=C["bg2"], foreground=C["fg0"], borderwidth=1, insertcolor=C["fg0"])
        style.configure("TCombobox", fieldbackground=C["bg2"], foreground=C["fg0"], arrowcolor=C["fg0"])
        style.map("TCombobox", fieldbackground=[("readonly", C["bg2"])])
        self.root.option_add("*TCombobox*Listbox*Background", C["bg2"])
        self.root.option_add("*TCombobox*Listbox*Foreground", C["fg0"])
        style.configure("Treeview", font=FONT_UI, background=C["bg1"], foreground=C["fg0"], fieldbackground=C["bg1"], rowheight=26)
        style.configure("Treeview.Heading", font=("Microsoft YaHei UI", 9, "bold"), background=C["heading"], foreground=C["blue"])
        style.map("Treeview", background=[("selected", C["sel"])])
        style.configure("TNotebook", background=C["bg0"], borderwidth=0)
        style.configure("TNotebook.Tab", padding=(16, 6), font=FONT_UI)
        style.map("TNotebook.Tab", background=[("selected", C["bg1"])], foreground=[("selected", C["blue"])])
        style.configure("TSeparator", background=C["border"])
        style.configure("TScrollbar", background=C["bg1"], troughcolor=C["bg0"], borderwidth=0)

    # ── UI ────────────────────────────────────────────────

    def _build_ui(self):
        hdr = ttk.Frame(self.root, style="Card.TFrame")
        hdr.pack(fill=tk.X, padx=8, pady=(8, 0))
        ttk.Label(hdr, text="🤖 智能体管理平台", font=("Microsoft YaHei UI", 13, "bold"),
                  foreground=C["blue"]).pack(side=tk.LEFT, padx=8, pady=6)
        ttk.Label(hdr, text="提示词 · 配置 · 知识库 · 测试",
                  foreground=C["fg1"]).pack(side=tk.LEFT, padx=8, pady=6)

        self._nb = ttk.Notebook(self.root)
        self._nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)

        self._build_prompt_tab()
        self._build_env_tab()
        self._build_kb_tab()
        self._build_test_tab()

        # 状态栏
        status = ttk.Frame(self.root, style="Card.TFrame")
        status.pack(fill=tk.X, padx=8, pady=(0, 8))
        self._status = ttk.Label(status, text="就绪", foreground=C["fg1"], font=("Microsoft YaHei UI", 8))
        self._status.pack(side=tk.LEFT, padx=6, pady=3)

    # ═══ Tab 1: 提示词管理 ═══════════════════════════════════

    def _build_prompt_tab(self):
        tab = ttk.Frame(self._nb, style="Card.TFrame")
        self._nb.add(tab, text="📝 提示词")

        paned = ttk.PanedWindow(tab, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        left = ttk.Frame(paned, style="Card.TFrame")
        paned.add(left, weight=1)
        ttk.Label(left, text="提示词文件", font=("Microsoft YaHei UI", 10, "bold"),
                  foreground=C["blue"]).pack(anchor=tk.W, padx=6, pady=(6, 2))
        self._prompt_list = tk.Listbox(left, bg=C["bg2"], fg=C["fg0"], font=FONT_MONO,
                                       selectbackground=C["sel"], activestyle="none",
                                       relief=tk.FLAT, highlightthickness=0)
        self._prompt_list.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)
        self._prompt_list.bind("<<ListboxSelect>>", self._on_prompt_select)
        ttk.Button(left, text="💾 保存修改", style="Small.TButton", command=self._save_prompt).pack(padx=6, pady=4)

        right = ttk.Frame(paned, style="Card.TFrame")
        paned.add(right, weight=2)
        ttk.Label(right, text="编辑内容", font=("Microsoft YaHei UI", 10, "bold"),
                  foreground=C["blue"]).pack(anchor=tk.W, padx=6, pady=(6, 2))
        self._prompt_editor = scrolledtext.ScrolledText(
            right, wrap=tk.WORD, font=FONT_MONO, bg=C["bg2"], fg=C["fg0"],
            insertbackground=C["fg0"], relief=tk.FLAT, borderwidth=0, highlightthickness=1,
            highlightbackground=C["border"], highlightcolor=C["blue"], padx=6, pady=4)
        self._prompt_editor.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)

    def _load_prompts(self):
        self._prompt_files = sorted(PROMPT_DIR.glob("*.py"))
        self._prompt_list.delete(0, tk.END)
        for f in self._prompt_files:
            if f.name != "__init__.py" or True:
                self._prompt_list.insert(tk.END, f.name)
        if self._prompt_files:
            self._prompt_list.selection_set(0)

    def _on_prompt_select(self, event):
        sel = self._prompt_list.curselection()
        if not sel:
            return
        name = self._prompt_list.get(sel[0])
        path = PROMPT_DIR / name
        self._prompt_editor.delete("1.0", tk.END)
        self._prompt_editor.insert("1.0", path.read_text(encoding="utf-8"))
        self._set_status(f"📝 已加载: prompt/{name}")

    def _save_prompt(self):
        sel = self._prompt_list.curselection()
        if not sel:
            return
        name = self._prompt_list.get(sel[0])
        path = PROMPT_DIR / name
        content = self._prompt_editor.get("1.0", tk.END)
        path.write_text(content, encoding="utf-8")
        self._set_status(f"✅ 已保存: prompt/{name}")

    # ═══ Tab 2: 环境配置 ═══════════════════════════════════

    def _build_env_tab(self):
        tab = ttk.Frame(self._nb, style="Card.TFrame")
        self._nb.add(tab, text="⚙ 配置")

        tbar = ttk.Frame(tab, style="Card.TFrame")
        tbar.pack(fill=tk.X, padx=4, pady=(4, 0))
        ttk.Label(tbar, text=".env 环境配置 (含注释说明)",
                  font=("Microsoft YaHei UI", 10, "bold"), foreground=C["blue"]).pack(side=tk.LEFT, padx=6, pady=4)
        ttk.Button(tbar, text="💾 保存", command=self._save_env).pack(side=tk.RIGHT, padx=6, pady=4)
        ttk.Button(tbar, text="🔄 重新加载", command=self._load_env).pack(side=tk.RIGHT, padx=2, pady=4)

        self._env_editor = scrolledtext.ScrolledText(
            tab, wrap=tk.WORD, font=FONT_MONO, bg=C["bg2"], fg=C["fg0"],
            insertbackground=C["fg0"], relief=tk.FLAT, borderwidth=0,
            highlightthickness=1, highlightbackground=C["border"],
            highlightcolor=C["blue"], padx=8, pady=6)
        self._env_editor.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        # 语法高亮
        self._env_editor.tag_config("comment", foreground=C["fg1"])
        self._env_editor.tag_config("key", foreground=C["blue"])
        self._env_editor.tag_config("secret", foreground=C["orange"])

    def _load_env(self):
        self._env_editor.delete("1.0", tk.END)
        if not ENV_PATH.exists():
            return
        content = ENV_PATH.read_text(encoding="utf-8")
        for line in content.splitlines():
            start = self._env_editor.index(tk.END)
            s = line.strip()
            if not s:
                self._env_editor.insert(tk.END, line + "\n")
            elif s.startswith("#"):
                self._env_editor.insert(tk.END, line + "\n", "comment")
            elif "=" in s:
                key, _, val = line.partition("=")
                self._env_editor.insert(tk.END, key, "key")
                self._env_editor.insert(tk.END, "=")
                # key 为空或含 "key" → 高亮
                if not val.strip():
                    self._env_editor.insert(tk.END, val + "\n")
                elif any(x in key.upper() for x in ("KEY", "SECRET", "TOKEN", "PASSWORD")):
                    self._env_editor.insert(tk.END, val + "\n", "secret")
                else:
                    self._env_editor.insert(tk.END, val + "\n")
            else:
                self._env_editor.insert(tk.END, line + "\n")
        self._set_status(f"⚙ 已加载 .env")

    def _save_env(self):
        content = self._env_editor.get("1.0", tk.END)
        ENV_PATH.write_text(content, encoding="utf-8")
        self._set_status("✅ .env 已保存")

    # ═══ Tab 3: 知识库管理 ═══════════════════════════════════

    def _build_kb_tab(self):
        tab = ttk.Frame(self._nb, style="Card.TFrame")
        self._nb.add(tab, text="📚 知识库")

        tbar = ttk.Frame(tab, style="Card.TFrame")
        tbar.pack(fill=tk.X, padx=4, pady=(4, 0))
        ttk.Label(tbar, text="RAG 样本案例管理", font=("Microsoft YaHei UI", 10, "bold"),
                  foreground=C["blue"]).pack(side=tk.LEFT, padx=6, pady=4)
        ttk.Button(tbar, text="🔄 重建向量库", command=self._rebuild_kb).pack(side=tk.RIGHT, padx=4, pady=4)
        ttk.Button(tbar, text="🗑 删除选中", style="Small.TButton", command=self._delete_sample).pack(side=tk.RIGHT, padx=2, pady=4)
        ttk.Button(tbar, text="✏ 编辑", style="Small.TButton", command=self._edit_sample).pack(side=tk.RIGHT, padx=2, pady=4)
        ttk.Button(tbar, text="➕ 新增", style="Small.TButton", command=self._add_sample).pack(side=tk.RIGHT, padx=2, pady=4)

        paned = ttk.PanedWindow(tab, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        left = ttk.Frame(paned, style="Card.TFrame")
        paned.add(left, weight=1)
        self._sample_list = tk.Listbox(left, bg=C["bg2"], fg=C["fg0"], font=FONT_UI,
                                       selectbackground=C["sel"], activestyle="none",
                                       relief=tk.FLAT, highlightthickness=0)
        self._sample_list.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)
        self._sample_list.bind("<<ListboxSelect>>", self._on_sample_select)

        right = ttk.Frame(paned, style="Card.TFrame")
        paned.add(right, weight=2)
        self._sample_detail = scrolledtext.ScrolledText(
            right, wrap=tk.WORD, font=FONT_MONO, bg=C["bg2"], fg=C["fg0"],
            insertbackground=C["fg0"], relief=tk.FLAT, borderwidth=0,
            highlightthickness=1, highlightbackground=C["border"],
            highlightcolor=C["blue"], padx=6, pady=4)
        self._sample_detail.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)

        self._kb_info = ttk.Label(tab, text="", foreground=C["fg1"], font=("Microsoft YaHei UI", 8))
        self._kb_info.pack(anchor=tk.W, padx=8, pady=2)

    def _load_samples(self):
        self._samples = []
        if SAMPLES_PATH.exists():
            try:
                self._samples = json.loads(SAMPLES_PATH.read_text(encoding="utf-8"))
            except Exception:
                self._samples = []
        self._refresh_sample_list()
        # 获取知识库状态（不阻塞 UI）
        threading.Thread(target=self._check_kb_status, daemon=True).start()

    def _check_kb_status(self):
        try:
            from model.knowledge_base import KnowledgeBase
            kb = KnowledgeBase()
            kb.initialize()
            info = f"向量库: {'可用' if kb.is_available else '不可用'} · 案例数: {kb.case_count} · 样本: {len(self._samples)} 条"
        except Exception as e:
            import traceback
            info = f"向量库: 未就绪 — {e}\n{traceback.format_exc()}"
        self.root.after(0, lambda: self._kb_info.config(text=info[:300]))

    def _refresh_sample_list(self):
        self._sample_list.delete(0, tk.END)
        for s in self._samples:
            self._sample_list.insert(tk.END, f"[{s.get('id', '?')}] {s.get('title', '')[:50]}")
        self._set_status(f"📚 已加载 {len(self._samples)} 条样本案例")

    def _on_sample_select(self, event):
        sel = self._sample_list.curselection()
        if not sel:
            return
        idx = sel[0]
        s = self._samples[idx]
        self._sample_detail.delete("1.0", tk.END)
        self._sample_detail.insert("1.0", json.dumps(s, ensure_ascii=False, indent=2))

    def _add_sample(self):
        new_case = {
            "id": max((s.get("id", 0) for s in self._samples), default=0) + 1,
            "title": "新案例标题",
            "text": "案例正文内容...",
            "lang": "zh",
            "source": "Unknown",
            "risk_type": "other",
            "risk_level": "low",
            "sentiment_label": "neutral",
            "sentiment_score": 0.5,
            "date": datetime.now().strftime("%Y-%m-%d"),
        }
        self._samples.append(new_case)
        self._save_samples_file()
        self._refresh_sample_list()
        self._sample_list.selection_set(len(self._samples) - 1)
        self._on_sample_select(None)

    def _edit_sample(self):
        sel = self._sample_list.curselection()
        if not sel:
            return
        idx = sel[0]
        try:
            updated = json.loads(self._sample_detail.get("1.0", tk.END))
            self._samples[idx] = updated
            self._save_samples_file()
            self._refresh_sample_list()
            self._sample_list.selection_set(idx)
            self._set_status(f"✅ 已更新案例 ID={updated.get('id')}")
        except json.JSONDecodeError as e:
            messagebox.showerror("JSON 格式错误", str(e))

    def _delete_sample(self):
        sel = self._sample_list.curselection()
        if not sel:
            return
        idx = sel[0]
        s = self._samples[idx]
        if messagebox.askyesno("确认", f"确定要删除案例 [{s.get('id')}] {s.get('title', '')[:40]} 吗？"):
            del self._samples[idx]
            self._save_samples_file()
            self._refresh_sample_list()
            self._sample_detail.delete("1.0", tk.END)
            self._set_status(f"🗑 已删除案例 ID={s.get('id')}")

    def _save_samples_file(self):
        SAMPLES_PATH.parent.mkdir(parents=True, exist_ok=True)
        SAMPLES_PATH.write_text(json.dumps(self._samples, ensure_ascii=False, indent=2), encoding="utf-8")

    def _rebuild_kb(self):
        threading.Thread(target=self._do_rebuild_kb, daemon=True).start()

    def _do_rebuild_kb(self):
        self._set_status("⏳ 正在重建向量库...")
        try:
            from model.knowledge_base import KnowledgeBase
            kb = KnowledgeBase()
            kb.initialize(force_reload=True)
            self.root.after(0, lambda: self._set_status(
                f"✅ 向量库已重建 · 案例数: {kb.case_count}"))
            self.root.after(0, self._load_samples)
        except Exception as e:
            self.root.after(0, lambda err=str(e): self._set_status(f"❌ 重建失败: {err}"))

    # ═══ Tab 4: Agent 测试 ═══════════════════════════════════

    def _build_test_tab(self):
        tab = ttk.Frame(self._nb, style="Card.TFrame")
        self._nb.add(tab, text="🧪 测试")

        # 左侧：Agent 选择 + 输入
        left = ttk.Frame(tab, style="Card.TFrame")
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=4)

        sel_bar = ttk.Frame(left, style="Card.TFrame")
        sel_bar.pack(fill=tk.X, padx=4, pady=(4, 0))
        ttk.Label(sel_bar, text="Agent:", font=FONT_UI).pack(side=tk.LEFT, padx=(4, 4))
        self._agent_combo = ttk.Combobox(sel_bar, state="readonly", width=24, values=[
            "AnalyzerAgent — 情感/风险分析",
            "AlertAgent — 预警评估",
            "ReporterAgent — 报告生成",
            "CollectorAgent — 智能采集",
            "ReActAgent — 推理行动",
            "ConversationalAgent — 对话",
            "RAGAgent — 知识库问答",
        ])
        self._agent_combo.current(0)
        self._agent_combo.bind("<<ComboboxSelected>>", self._on_agent_change)
        self._agent_combo.pack(side=tk.LEFT, padx=4)

        self._collector_active = False   # 采集 Agent 运行中标志

        # 输入区域（根据 Agent 类型切换）
        self._test_input_frame = ttk.Frame(left, style="Card.TFrame")
        self._test_input_frame.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        self._build_analyzer_input()

        # 发送按钮 + 停止按钮
        btn_row = ttk.Frame(left, style="Card.TFrame")
        btn_row.pack(fill=tk.X, padx=4, pady=4)
        ttk.Button(btn_row, text="🚀 发送测试", command=self._run_test).pack(side=tk.LEFT)
        self._btn_stop = ttk.Button(btn_row, text="⏹ 停止", command=self._stop_test,
                                     state=tk.DISABLED)
        self._btn_stop.pack(side=tk.LEFT, padx=4)

        # 右侧：输出
        right = ttk.Frame(tab, style="Card.TFrame")
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=4, pady=4)
        ttk.Label(right, text="📤 输出结果 (DB 格式预览，不写入数据库)",
                  font=("Microsoft YaHei UI", 10, "bold"), foreground=C["green"]).pack(anchor=tk.W, padx=6, pady=(6, 2))
        self._test_output = scrolledtext.ScrolledText(
            right, wrap=tk.WORD, font=FONT_MONO, bg=C["bg2"], fg=C["fg0"],
            insertbackground=C["fg0"], relief=tk.FLAT, borderwidth=0,
            highlightthickness=1, highlightbackground=C["border"],
            highlightcolor=C["blue"], padx=6, pady=4)
        self._test_output.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)

    # ── Agent 输入面板切换 ──

    def _on_agent_change(self, event):
        for w in self._test_input_frame.winfo_children():
            w.destroy()
        agent = self._agent_combo.get()
        if "Analyzer" in agent:
            self._build_analyzer_input()
        elif "Alert" in agent:
            self._build_alerter_input()
        elif "Reporter" in agent:
            self._build_reporter_input()
            self._refresh_reporter_db_info()
        elif "Collector" in agent or "CollectorAgent" in agent:
            self._build_collector_input()
        else:
            self._build_chat_input()

    def _build_analyzer_input(self):
        ttk.Label(self._test_input_frame, text="舆情文本 (任意语言):",
                  font=FONT_UI).pack(anchor=tk.W, padx=6, pady=(6, 2))
        self._input_text = scrolledtext.ScrolledText(
            self._test_input_frame, height=12, wrap=tk.WORD, font=FONT_MONO,
            bg=C["bg2"], fg=C["fg0"], insertbackground=C["fg0"],
            relief=tk.FLAT, borderwidth=0, highlightthickness=1,
            highlightbackground=C["border"], highlightcolor=C["blue"], padx=6, pady=4)
        self._input_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=2)
        self._input_text.insert("1.0", "华为与沙特电信签署5.5G商用合同，助力中东数字化转型。")

    def _build_alerter_input(self):
        ttk.Label(self._test_input_frame, text="模拟分析结果 (JSON 格式):",
                  font=FONT_UI).pack(anchor=tk.W, padx=6, pady=(6, 2))
        self._input_text = scrolledtext.ScrolledText(
            self._test_input_frame, height=12, wrap=tk.WORD, font=FONT_MONO,
            bg=C["bg2"], fg=C["fg0"], insertbackground=C["fg0"],
            relief=tk.FLAT, borderwidth=0, highlightthickness=1,
            highlightbackground=C["border"], highlightcolor=C["blue"], padx=6, pady=4)
        self._input_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=2)
        self._input_text.insert("1.0", json.dumps({
            "sentiment_label": "negative", "sentiment_score": 0.85,
            "risk_level": "high", "risk_type": "environmental",
            "entities": [{"name": "青山矿业", "type": "brand"}],
            "summary": "青山矿业在巴西的镍加工厂因废水污染被环保组织指控",
        }, ensure_ascii=False, indent=2))

    def _build_reporter_input(self):
        f = ttk.Frame(self._test_input_frame, style="Card.TFrame")
        f.pack(fill=tk.X, padx=6, pady=6)

        ttk.Label(f, text="报告类型:").grid(row=0, column=0, sticky=tk.W, pady=3)
        self._report_type = ttk.Combobox(f, values=["daily", "weekly", "adhoc"], state="readonly", width=12)
        self._report_type.current(0)
        self._report_type.grid(row=0, column=1, sticky=tk.W, padx=6, pady=3)

        ttk.Separator(f, orient=tk.HORIZONTAL).grid(row=1, column=0, columnspan=2, sticky=tk.EW, pady=8)

        ttk.Label(f, text="📊 Agent 输入数据（从 DB 读取的分析+预警，可直接编辑）",
                  font=("Microsoft YaHei UI", 9, "bold"), foreground=C["blue"]).grid(
            row=2, column=0, columnspan=2, sticky=tk.W, pady=(0, 2))

        self._report_db_info = ttk.Label(f, text="",
                                         foreground=C["fg1"], font=("Microsoft YaHei UI", 8))
        self._report_db_info.grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=2)

        ttk.Button(f, text="🔄 刷新数据", style="Small.TButton",
                   command=self._refresh_reporter_db_info).grid(
            row=3, column=1, sticky=tk.E, pady=2)

        # Agent 实际输入：分析+预警的格式化文本
        self._input_text = scrolledtext.ScrolledText(
            self._test_input_frame, height=18, wrap=tk.WORD, font=FONT_MONO,
            bg=C["bg2"], fg=C["fg0"], insertbackground=C["fg0"],
            relief=tk.FLAT, borderwidth=0, highlightthickness=1,
            highlightbackground=C["border"], highlightcolor=C["blue"], padx=6, pady=4)
        self._input_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=2)

        # 首次加载
        self._refresh_reporter_db_info()

    def _refresh_reporter_db_info(self):
        """加载数据库中的分析+预警数据，作为 Agent 的输入预览"""
        try:
            from db.database import SessionLocal
            from db.models import OpinionCleaned, Alert
            from sqlalchemy import func

            db = SessionLocal()
            try:
                total_op = db.query(func.count(OpinionCleaned.id)).scalar() or 0
                analyzed = db.query(func.count(OpinionCleaned.id)).filter(
                    OpinionCleaned.sentiment_label.isnot(None)).scalar() or 0
                total_alert = db.query(func.count(Alert.id)).scalar() or 0
                active_alert = db.query(func.count(Alert.id)).filter(
                    Alert.status == "active").scalar() or 0

                # 读取最近的已分析舆情 + 预警
                opinions = (
                    db.query(OpinionCleaned)
                    .filter(OpinionCleaned.sentiment_label.isnot(None))
                    .order_by(OpinionCleaned.id.desc())
                    .limit(30)
                    .all()
                )
                alerts = (
                    db.query(Alert)
                    .order_by(Alert.id.desc())
                    .limit(20)
                    .all()
                )
            finally:
                db.close()

            self._report_db_info.config(
                text=f"DB: 舆情 {total_op} 条 (已分析 {analyzed}) | "
                     f"预警 {total_alert} 条 (活跃 {active_alert})"
            )

            # 格式化为 Agent 可读的输入文本
            lines = []
            lines.append(f"# 舆情分析数据 ({len(opinions)} 条)")
            lines.append("")
            for i, op in enumerate(opinions):
                sentiment_emoji = {"positive": "😊", "negative": "😡", "neutral": "😐"}.get(
                    op.sentiment_label or "", "❓")
                risk_emoji = {"high": "🔴", "medium": "🟠", "low": "🟢"}.get(
                    op.risk_level or "", "⚪")
                lines.append(f"[{i+1}] ID={op.id} {sentiment_emoji} {op.sentiment_label}({op.sentiment_score}) "
                           f"{risk_emoji} {op.risk_level} | {op.risk_type} | {op.lang}")
                lines.append(f"    摘要: {op.summary or '(无)'}")
                lines.append(f"    正文: {(op.text or '')[:120]}{'...' if len(op.text or '') > 120 else ''}")
                lines.append("")

            lines.append("---")
            lines.append("")
            lines.append(f"# 预警数据 ({len(alerts)} 条)")
            lines.append("")
            for i, a in enumerate(alerts):
                level_emoji = {"red": "🔴", "orange": "🟠", "yellow": "🟡"}.get(a.level or "", "⚪")
                lines.append(f"[{i+1}] {level_emoji} {a.level.upper()} | {a.rule} | {a.status}")
                lines.append(f"    标题: {a.title}")
                lines.append(f"    详情: {(a.message or '')[:150]}")
                lines.append("")

            self._input_text.delete("1.0", tk.END)
            self._input_text.insert("1.0", "\n".join(lines))

        except Exception as e:
            self._report_db_info.config(text=f"数据库不可用: {e}")
            self._input_text.delete("1.0", tk.END)
            self._input_text.insert("1.0", f"(数据库读取失败: {e})")

    def _build_collector_input(self):
        f = ttk.Frame(self._test_input_frame, style="Card.TFrame")
        f.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        ttk.Label(f, text="🎯 智能采集 — 历史采集模式（测试不入库）",
                  font=("Microsoft YaHei UI", 10, "bold"), foreground=C["blue"]).pack(anchor=tk.W, pady=(6, 2))

        # 从 collector_config.json 读取公司名
        import json
        config_path = Path(__file__).resolve().parent.parent / "spider" / "collector_config.json"
        company_default = ""
        try:
            with open(config_path, "r", encoding="utf-8") as cf:
                config = json.load(cf)
            companies = config.get("companies", [])
            if companies:
                company_default = companies[0].get("name", "")
            time_range = config.get("collect", {}).get("time_range", "7d")
        except Exception:
            time_range = "7d"
            pass

        ttk.Label(f, text="公司名称 (来自 collector_config.json):",
                  font=FONT_UI).pack(anchor=tk.W, pady=(6, 0))
        self._collect_company = ttk.Entry(f, width=30)
        self._collect_company.insert(0, company_default)
        self._collect_company.pack(anchor=tk.W, pady=1)

        ttk.Label(f, text="历史回溯天数:", font=FONT_UI).pack(anchor=tk.W, pady=(4, 0))
        tr_frame = ttk.Frame(f, style="Card.TFrame")
        tr_frame.pack(anchor=tk.W, fill=tk.X, pady=1)
        self._collect_days = ttk.Combobox(tr_frame, values=["1", "3", "7", "14", "30"], state="readonly", width=8)
        # 从配置的 time_range 解析天数
        default_days = "7"
        try:
            default_days = str(int(''.join(c for c in time_range if c.isdigit()) or 7))
        except Exception:
            pass
        self._collect_days.set(default_days)
        self._collect_days.pack(side=tk.LEFT)
        ttk.Label(tr_frame, text="天（从今天0点往前推）", foreground=C["fg1"],
                  font=("Microsoft YaHei UI", 8)).pack(side=tk.LEFT, padx=4)

        ttk.Label(f, text="附加关键词 (留空=Agent 自动生成):",
                  font=FONT_UI).pack(anchor=tk.W, pady=(10, 0))
        self._collect_keyword = ttk.Entry(f, width=30)
        self._collect_keyword.pack(anchor=tk.W, pady=1)

        ttk.Separator(f, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        ttk.Label(f, text="测试模式 dry_run：多语种搜索 -> 抓取全文 -> 判断相关性 -> 预览（不写入数据库）",
                  foreground=C["fg1"], font=("Microsoft YaHei UI", 8)).pack(anchor=tk.W, pady=4)

    def _build_chat_input(self):
        ttk.Label(self._test_input_frame, text="输入问题或指令:",
                  font=FONT_UI).pack(anchor=tk.W, padx=6, pady=(6, 2))
        self._input_text = scrolledtext.ScrolledText(
            self._test_input_frame, height=8, wrap=tk.WORD, font=FONT_MONO,
            bg=C["bg2"], fg=C["fg0"], insertbackground=C["fg0"],
            relief=tk.FLAT, borderwidth=0, highlightthickness=1,
            highlightbackground=C["border"], highlightcolor=C["blue"], padx=6, pady=4)
        self._input_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=2)
        self._input_text.insert("1.0", "你好，请介绍一下你自己")

    # ── Agent 测试执行 ──

    def _run_test(self):
        self._btn_stop.config(state=tk.NORMAL)
        threading.Thread(target=self._do_run_test, daemon=True).start()

    def _stop_test(self):
        """向运行中的 Agent 发送停止信号"""
        from agent.tools.web_tools import request_stop
        request_stop()
        self._btn_stop.config(state=tk.DISABLED)

    def _test_done(self):
        """测试结束后恢复按钮状态"""
        self._btn_stop.config(state=tk.DISABLED)

    def _do_run_test(self):
        agent_name = self._agent_combo.get()
        self._set_status("⏳ 正在执行...")
        try:
            if "Analyzer" in agent_name:
                result = self._test_analyzer()
            elif "Alert" in agent_name:
                result = self._test_alerter()
            elif "Reporter" in agent_name:
                result = self._test_reporter()
            elif "Collector" in agent_name or "CollectorAgent" in agent_name:
                result = self._test_collector()
            else:
                result = self._test_general(agent_name)

            if not self._collector_active:
                self.root.after(0, lambda: self._show_output(result))
            self.root.after(0, lambda: self._set_status("✅ 测试完成 · 结果未写入数据库"))
        except SystemExit:
            self.root.after(0, lambda: self._set_status("⏹ 已停止"))
        except Exception as e:
            import traceback
            self.root.after(0, lambda: self._show_output(f"❌ 执行失败:\n{traceback.format_exc()}"))
            self.root.after(0, lambda err=str(e): self._set_status(f"❌ 失败: {err}"))
        finally:
            self.root.after(0, self._test_done)
            self._collector_active = False

    def _test_analyzer(self):
        text = self._input_text.get("1.0", tk.END).strip()
        from agent.analyzer import AnalyzerAgent
        agent = AnalyzerAgent(use_knowledge_base=False)
        result = agent.analyze(text)
        # 格式化为 DB opinions_cleaned 字段风格
        return {
            "agent": "AnalyzerAgent",
            "模拟写入 opinions_cleaned 字段": {
                "sentiment_label": result.get("sentiment_label"),
                "sentiment_score": result.get("sentiment_score"),
                "risk_level": result.get("risk_level"),
                "risk_type": result.get("risk_type"),
                "entities": result.get("entities"),
                "summary": result.get("summary"),
                "analyzed_at": datetime.now().isoformat(),
            },
            "完整响应": result,
        }

    def _test_alerter(self):
        raw = self._input_text.get("1.0", tk.END).strip()
        analysis = json.loads(raw)
        from agent.alerter import AlertAgent
        alerter = AlertAgent(use_llm_enhance=False, auto_save=False)
        alert = alerter.evaluate(analysis)
        if alert is None:
            return {"agent": "AlertAgent", "result": "无需预警 (evaluate 返回 None)"}
        # 格式化为 DB alerts 表字段风格
        return {
            "agent": "AlertAgent",
            "模拟写入 alerts 表字段": {
                "level": alert.get("level"),
                "rule": alert.get("rule"),
                "title": alert.get("title"),
                "message": alert.get("message"),
                "suggestion": alert.get("suggestion"),
                "impact_scope": alert.get("impact_scope"),
                "status": "active (模拟，未写入DB)",
                "created_at": datetime.now().isoformat(),
            },
            "完整响应": alert,
        }

    def _test_reporter(self):
        rtype = self._report_type.get()
        input_data = self._input_text.get("1.0", tk.END).strip()

        if not input_data or input_data.startswith("(数据库"):
            return {"agent": "ReporterAgent", "error": "无输入数据，请先确保数据库中有已分析的舆情"}

        from agent.llm import create_llm
        llm = create_llm()
        now = datetime.now()

        # 直接用输入区的数据构建 prompt → LLM 直连，不走 Agent 工具
        type_label = {"daily": "日报", "weekly": "周报", "adhoc": "专项报告"}.get(rtype, "报告")
        prompt = (
            f"你是一个资深的企业出海舆情风险分析报告专家。\n\n"
            f"请根据以下舆情分析数据和预警数据，生成一份专业的**舆情{type_label}**。\n\n"
            f"报告类型: {rtype}\n"
            f"生成时间: {now.strftime('%Y-%m-%d %H:%M')}\n\n"
            f"{input_data}\n\n"
            f"请生成完整的 Markdown 报告。直接输出报告正文，不要输出额外的说明文字。"
        )

        result = llm.invoke(prompt)
        md = result.content if hasattr(result, "content") else str(result)

        return {
            "agent": "ReporterAgent",
            "报告预览": {
                "type": rtype,
                "字符数": len(md),
                "content": md,
                "_注意": "未写入数据库",
            },
        }

    def _test_collector(self):
        """智能采集 — 历史采集模式 dry-run 测试，实时流式输出"""
        self._collector_active = True
        company = self._collect_company.get().strip()
        keyword = self._collect_keyword.get().strip()
        search_text = f"{company} {keyword}".strip() if keyword else company
        if not company:
            self._append_log("ERROR", "请先在公司名称栏输入目标公司")
            return {"error": "请先在公司名称栏输入目标公司"}

        try:
            days = int(self._collect_days.get())
        except (ValueError, AttributeError):
            days = 7

        # 清空输出区
        self._test_output.delete("1.0", tk.END)
        self._append_log("INFO", f"🚀 开始采集 [{search_text}] 回溯 {days} 天（dry-run 不入库）")

        from agent.tools.web_tools import set_progress_callback, clear_progress_callback, reset_stop
        from agent.collector import CollectorAgent
        reset_stop()

        def on_progress(stage, detail):
            self.root.after(0, lambda s=stage, d=detail: self._append_log(s, d))

        set_progress_callback(on_progress)
        try:
            agent = CollectorAgent(dry_run=True)
            result = agent.historical_collect(company_name=search_text, days_back=days, max_items=20)
        except SystemExit:
            self._append_log("INFO", "⏹ 用户请求停止")
            return {"mode": "historical", "status": "stopped"}
        finally:
            clear_progress_callback()

        self._append_log("INFO", f"✅ 完成: 共 {result.get('rounds', 0)} 轮, 保存 {result.get('saved', 0)} 条")
        return {"agent": "CollectorAgent", "模式": "历史采集 (dry-run)", "回溯天数": days, "采集结果": result}

    def _append_log(self, stage, detail):
        """实时追加日志到输出区（模仿流水线样式）"""
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"{ts} [{stage}] {detail}\n"
        self._test_output.insert(tk.END, line)
        self._test_output.see(tk.END)

    def _do_collect_mock(self):
        """使用内置模拟数据展示采集→清洗→入库预览流程"""
        from spider.core.base import BaseSpider, flatten_sources
        from spider.core.cleaner import DataCleaner

        cleaner = DataCleaner()
        # 用 sources.json 中第一个 source 的配置创建 spider
        sources = flatten_sources()
        if not sources:
            return {"error": "sources.json 中无信息源"}

        src = sources[0]
        spider = BaseSpider(src)

        # 模拟抓取数据（不实际发 HTTP 请求）
        mock_items = [
            spider._make_item(
                url=f"{src.get('url', 'https://example.com')}/article/1",
                title="EU considers expanding Huawei 5G ban over security concerns",
                content="The European Union is considering expanding its ban on Huawei 5G equipment "
                       "following renewed security concerns raised by member states. Several countries "
                       "have already restricted the Chinese telecom giant's participation.",
                lang="en",
            ),
            spider._make_item(
                url=f"{src.get('url', 'https://example.com')}/article/2",
                title="BYD faces labor practice allegations in Brazil factory",
                content="Chinese electric vehicle maker BYD is facing allegations of poor labor "
                       "practices at its new factory in Brazil. Local labor inspectors reported "
                       "finding workers in conditions that violate Brazilian labor laws.",
                lang="en",
            ),
            spider._make_item(
                url=f"{src.get('url', 'https://example.com')}/article/3",
                title="中国出海企业品牌形象持续提升",
                content="最新调查显示，中国出海企业在全球市场的品牌形象持续提升。"
                       "在东南亚、中东和非洲市场，中国品牌的认知度和好感度均呈上升趋势。",
                lang="zh",
            ),
        ]

        raw_preview = []
        cleaned_preview = []
        for item in mock_items:
            raw_preview.append({
                "source_name": item["source_name"],
                "source_category": item["source_category"],
                "url": item["url"],
                "title": item["title"],
                "lang": item["lang"],
                "collected_at": datetime.now().isoformat(),
            })
            cleaned = cleaner.clean(item)
            if cleaned:
                cleaned_preview.append({
                    "raw_id": f"<模拟 #{len(cleaned_preview)+1}>",
                    "text": cleaned["text"][:200] + ("..." if len(cleaned["text"]) > 200 else ""),
                    "lang": cleaned["lang"],
                    "word_count": cleaned["word_count"],
                    "cleaned_at": datetime.now().isoformat(),
                })

        return {
            "信息源": src.get("name", "unknown"),
            "模拟抓取条数": len(mock_items),
            "清洗通过": len(cleaned_preview),
            "→ opinions_raw 预览": raw_preview,
            "→ opinions_cleaned 预览": cleaned_preview,
            "_注意": "以上为模拟数据，未实际爬取网页，未写入数据库",
        }

    def _do_collect_real(self, source_name):
        """真实爬取单个信息源（不写入数据库）"""
        from spider.core.base import flatten_sources
        from spider.core.cleaner import DataCleaner

        sources = flatten_sources()
        target = None
        for s in sources:
            if s.get("name", "").lower() == source_name.lower():
                target = s
                break

        if not target:
            return {"error": f"未找到信息源: {source_name}", "可用源": [s.get("name") for s in sources[:10]]}

        # 根据源类别创建对应爬虫
        cat = target.get("source_category", "")
        subgroup = target.get("subgroup", "")

        spider = None
        try:
##             from spider.crawlers.news_spider import NewsSpider
##             from spider.crawlers.social_spider import SocialSpider
##             from spider.crawlers.ngo_spider import NgoSpider
##             from spider.crawlers.thinktank_spider import ThinktankSpider

            if cat in ("official_domestic",) or (cat == "overseas_primary" and subgroup == "news_agencies"):
                spider = NewsSpider(target)
            elif cat == "overseas_primary" and subgroup == "social_platforms":
                spider = SocialSpider(target)
            elif cat == "overseas_primary" and subgroup == "ngo_watchdogs":
                spider = NgoSpider(target)
            elif cat == "international_thinktanks":
                spider = ThinktankSpider(target)
            else:
                from spider.core.base import BaseSpider
                spider = BaseSpider(target)
        except Exception as e:
            return {"error": f"创建爬虫失败: {e}"}

        try:
            items = spider.crawl()
        except Exception as e:
            import traceback
            return {"error": f"爬取失败: {e}", "traceback": traceback.format_exc()[:500]}

        if not items:
            return {"source": source_name, "result": "未采集到数据（可能被反爬或源无新内容）"}

        cleaner = DataCleaner()
        raw_preview = []
        cleaned_preview = []

        for item in items:
            raw_preview.append({
                "source_name": item.get("source_name", ""),
                "source_category": item.get("source_category", ""),
                "url": item.get("url", "")[:100],
                "title": (item.get("title", "") or "")[:100],
                "lang": item.get("lang", ""),
            })
            cleaned = cleaner.clean(item)
            if cleaned:
                cleaned_preview.append({
                    "text": cleaned["text"][:200] + ("..." if len(cleaned["text"]) > 200 else ""),
                    "lang": cleaned["lang"],
                    "word_count": cleaned["word_count"],
                })

        return {
            "信息源": source_name,
            "采集条数": len(items),
            "清洗通过": len(cleaned_preview),
            "→ opinions_raw 预览": raw_preview[:5],
            "→ opinions_cleaned 预览": cleaned_preview[:5],
            "_注意": "以上数据未写入数据库，仅预览",
        }

    def _test_general(self, name):
        from agent import create_agent, create_llm
        text = self._input_text.get("1.0", tk.END).strip()
        if "ReAct" in name:
            agent = create_agent("react")
            reply = agent.run(text)
        elif "Conversational" in name:
            agent = create_agent("conversational")
            reply = agent.run(text)
        elif "RAG" in name:
            reply = self._test_rag_fallback(text)
        else:
            reply = f"未知 Agent: {name}"
        return {"agent": name.split("—")[0].strip(), "输出": reply}

    def _test_rag_fallback(self, question):
        """RAG 测试 — 先用向量库，失败则直接 LLM + 上下文"""
        from agent import create_llm
        logs = []
        samples = []
        if SAMPLES_PATH.exists():
            try:
                samples = json.loads(SAMPLES_PATH.read_text(encoding="utf-8"))
            except Exception as e:
                return f"读取样本文件失败: {e}"
        if not samples:
            return "样本数据为空，无法测试 RAG。"

        # ── 方式 1: 尝试真正的向量 RAG ──
        try:
            from agent import RAGAgent
            agent = RAGAgent()
            texts = [s.get("text", "") for s in samples[:5]]
            metas = [{"title": s.get("title", ""), "risk_level": s.get("risk_level", "")} for s in samples[:5]]
            agent.add_texts(texts=texts, metadatas=metas)
            info = agent.get_store_info()
            if info.get("has_store"):
                reply = agent.query(question)
                if reply and "知识库为空" not in str(reply):
                    return reply
                logs.append(f"向量库已初始化但查询为空")
            else:
                logs.append(f"向量库未就绪(chunks={info.get('total_chunks')})")
        except Exception as e:
            import traceback
            logs.append(f"向量RAG异常: {e}\n{traceback.format_exc()[:300]}")

        # ── 方式 2: LLM + 上下文直通车 ──
        try:
            context_parts = []
            for i, s in enumerate(samples[:3], 1):
                ctx = f"[案例{i}] {s.get('title','')}\n"
                ctx += f"风险:{s.get('risk_level','')} 类型:{s.get('risk_type','')} 情感:{s.get('sentiment_label','')}\n"
                ctx += f"内容: {s.get('text','')[:400]}"
                context_parts.append(ctx)
            context = "\n\n---\n\n".join(context_parts)

            llm = create_llm()
            prompt = (
                f"你是一个知识库问答助手。请基于以下文档内容回答问题。\n\n"
                f"## 知识库内容\n{context}\n\n"
                f"## 问题\n{question}\n\n"
                f"## 要求\n- 基于上述文档内容回答，引用具体案例\n"
                f"- 如果文档中没有相关信息，明确说明\n- 使用中文回答"
            )
            result = llm.invoke(prompt)
            reply = result.content if hasattr(result, "content") else str(result)
            return f"[⚠ 向量库不可用，LLM 直通模式]\n{'; '.join(logs)}\n\n---\n{reply}"
        except Exception as e:
            import traceback
            return f"均失败。日志: {'; '.join(logs)}\n直通错误: {e}\n{traceback.format_exc()[:500]}"

    def _show_output(self, result):
        self._test_output.delete("1.0", tk.END)
        self._test_output.insert("1.0", json.dumps(result, ensure_ascii=False, indent=2))

    def _set_status(self, text):
        self._status.config(text=text)


def main():
    app = AgentManagerApp()  # 无参=独立窗口
    app.root.mainloop()


if __name__ == "__main__":
    main()
