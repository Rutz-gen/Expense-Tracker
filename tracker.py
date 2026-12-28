import csv
import json
import sqlite3
import tkinter as tk
from pathlib import Path
from datetime import date, datetime
from tkinter import ttk, messagebox, filedialog
from collections import defaultdict


# ============================================================
# CONFIG
# ============================================================

DB_FILE = Path(__file__).with_name("expenses.db")
SETTINGS_FILE = Path(__file__).with_name("expense_settings.json")
FONT = "Segoe UI"

CATEGORIES = [
    "Food", "Travel", "Rent", "Bills", "Shopping",
    "Health", "Education", "Entertainment", "Other"
]

COLORS = {
    "bg": "#F5F7FB",
    "card": "#FFFFFF",
    "sidebar": "#111827",
    "sidebar_text": "#CBD5E1",
    "sidebar_active": "#4F46E5",
    "text": "#111827",
    "muted": "#6B7280",
    "border": "#E5E7EB",
    "primary": "#4F46E5",
    "primary_hover": "#4338CA",
    "green": "#10B981",
    "green_bg": "#ECFDF5",
    "orange": "#F59E0B",
    "orange_bg": "#FFFBEB",
    "red": "#EF4444",
    "red_bg": "#FEF2F2",
    "blue": "#3B82F6",
    "blue_bg": "#EFF6FF",
    "table_alt": "#F9FAFB",
}


# ============================================================
# DATABASE
# ============================================================

def get_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            description TEXT DEFAULT ''
        )
    """)
    columns = {
        row[1]
        for row in conn.execute("PRAGMA table_info(expenses)")
    }
    if "description" not in columns:
        conn.execute(
            "ALTER TABLE expenses ADD COLUMN description TEXT DEFAULT ''"
        )
        if "note" in columns:
            conn.execute(
                "UPDATE expenses SET description = note "
                "WHERE description IS NULL OR description = ''"
            )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_expenses_date "
        "ON expenses(date)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_expenses_category "
        "ON expenses(category)"
    )
    conn.commit()
    return conn


def fetch_all(sql, params=()):
    with get_connection() as conn:
        return conn.execute(sql, params).fetchall()


def add_expense(expense_date, amount, category, description):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO expenses
            (date, amount, category, description)
            VALUES (?, ?, ?, ?)
            """,
            (expense_date, amount, category, description)
        )
        conn.commit()


def delete_expenses(ids):
    with get_connection() as conn:
        conn.executemany(
            "DELETE FROM expenses WHERE id = ?",
            [(int(item),) for item in ids]
        )
        conn.commit()


# ============================================================
# HELPERS
# ============================================================

def money(value):
    return f"₹{float(value):,.2f}"


def load_settings():
    try:
        if SETTINGS_FILE.exists():
            with SETTINGS_FILE.open("r", encoding="utf-8") as file:
                data = json.load(file)
                if isinstance(data, dict):
                    return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def save_settings(salary, limit):
    with SETTINGS_FILE.open("w", encoding="utf-8") as file:
        json.dump(
            {
                "salary": salary,
                "expense_limit": limit
            },
            file,
            indent=4
        )


# ============================================================
# APP
# ============================================================

class ExpenseApp:

    def __init__(self, root):
        self.root = root
        self.root.title("ExpenseFlow - Personal Finance")
        self.root.geometry("1280x800")
        self.root.minsize(1050, 680)
        self.root.configure(bg=COLORS["bg"])

        self.style = ttk.Style()
        self.style.theme_use("clam")

        self.sort_col = "Date"
        self.sort_reverse = True
        self.rows = []
        self.status_job = None
        self.filter_job = None
        self.month_spending = 0.0

        # Form
        self.date_var = tk.StringVar(value=date.today().isoformat())
        self.amount_var = tk.StringVar()
        self.category_var = tk.StringVar()
        self.description_var = tk.StringVar()

        # Filters
        self.search_var = tk.StringVar()
        self.filter_category_var = tk.StringVar(value="All")
        self.from_var = tk.StringVar()
        self.to_var = tk.StringVar()

        # Budget
        settings = load_settings()
        self.salary_var = tk.StringVar(
            value=str(settings.get("salary", ""))
        )
        self.limit_var = tk.StringVar(
            value=str(settings.get("expense_limit", ""))
        )

        # Dashboard
        self.salary_display = tk.StringVar(value="Not set")
        self.spending_display = tk.StringVar(value="₹0.00")
        self.remaining_display = tk.StringVar(value="Not set")
        self.limit_display = tk.StringVar(value="Not set")
        self.top_category_display = tk.StringVar(value="—")
        self.budget_message = tk.StringVar(
            value="Set your salary and monthly expense limit."
        )

        self.setup_styles()
        self.build_ui()

        self.refresh_categories()
        self.refresh()

        for variable in (
            self.search_var,
            self.filter_category_var,
            self.from_var,
            self.to_var
        ):
            variable.trace_add(
                "write",
                lambda *_: self.schedule_refresh()
            )

        self.root.bind(
            "<Delete>",
            lambda event: self.delete_selected()
        )

        self.root.bind(
            "<Control-n>",
            lambda event: self.amount_entry.focus_set()
        )

    # ========================================================
    # STYLE
    # ========================================================

    def setup_styles(self):
        s = self.style
        c = COLORS

        s.configure(
            ".",
            font=(FONT, 10),
            background=c["bg"],
            foreground=c["text"]
        )

        s.configure(
            "TFrame",
            background=c["bg"]
        )

        s.configure(
            "Title.TLabel",
            background=c["bg"],
            foreground=c["text"],
            font=(FONT, 23, "bold")
        )

        s.configure(
            "Subtitle.TLabel",
            background=c["bg"],
            foreground=c["muted"],
            font=(FONT, 10)
        )

        s.configure(
            "Accent.TButton",
            background=c["primary"],
            foreground="#FFFFFF",
            borderwidth=0,
            padding=(14, 9),
            font=(FONT, 10, "bold")
        )

        s.map(
            "Accent.TButton",
            background=[("active", c["primary_hover"])]
        )

        s.configure(
            "Secondary.TButton",
            background=c["card"],
            foreground=c["text"],
            borderwidth=1,
            bordercolor=c["border"],
            padding=(12, 8),
            font=(FONT, 9, "bold")
        )

        s.configure(
            "Danger.TButton",
            background=c["red"],
            foreground="#FFFFFF",
            borderwidth=0,
            padding=(12, 8),
            font=(FONT, 9, "bold")
        )

        s.map(
            "Danger.TButton",
            background=[("active", "#DC2626")]
        )

        s.configure(
            "TEntry",
            fieldbackground="#FFFFFF",
            foreground=c["text"],
            insertcolor=c["text"],
            bordercolor=c["border"],
            lightcolor=c["border"],
            darkcolor=c["border"],
            padding=8
        )

        s.configure(
            "TCombobox",
            fieldbackground="#FFFFFF",
            background="#FFFFFF",
            foreground=c["text"],
            arrowcolor=c["muted"],
            bordercolor=c["border"],
            padding=8
        )

        s.map(
            "TCombobox",
            fieldbackground=[("readonly", "#FFFFFF")],
            foreground=[("readonly", c["text"])]
        )

        s.configure(
            "Treeview",
            background=c["card"],
            fieldbackground=c["card"],
            foreground=c["text"],
            rowheight=36,
            borderwidth=0,
            font=(FONT, 9)
        )

        s.map(
            "Treeview",
            background=[("selected", "#E0E7FF")],
            foreground=[("selected", c["text"])]
        )

        s.configure(
            "Treeview.Heading",
            background="#F8FAFC",
            foreground=c["muted"],
            relief="flat",
            font=(FONT, 9, "bold"),
            padding=(8, 10)
        )

    # ========================================================
    # UI
    # ========================================================

    def build_ui(self):
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(0, weight=1)

        self.build_sidebar()
        self.build_content()

    def build_sidebar(self):
        sidebar = tk.Frame(
            self.root,
            bg=COLORS["sidebar"],
            width=225
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        tk.Label(
            sidebar,
            text="◈  ExpenseFlow",
            bg=COLORS["sidebar"],
            fg="#FFFFFF",
            font=(FONT, 18, "bold")
        ).pack(anchor="w", padx=22, pady=(28, 4))

        tk.Label(
            sidebar,
            text="PERSONAL FINANCE",
            bg=COLORS["sidebar"],
            fg="#64748B",
            font=(FONT, 8, "bold")
        ).pack(anchor="w", padx=23, pady=(0, 30))

        self.sidebar_item(sidebar, "⌂", "Dashboard", True)
        self.sidebar_item(sidebar, "＋", "Add Expense")
        self.sidebar_item(sidebar, "▤", "Transactions")
        self.sidebar_item(sidebar, "◔", "Budget & Reports")

        tk.Frame(
            sidebar,
            bg=COLORS["sidebar"]
        ).pack(fill="both", expand=True)

        tip = tk.Frame(
            sidebar,
            bg="#1E293B"
        )
        tip.pack(fill="x", padx=14, pady=18)

        tk.Label(
            tip,
            text="SMART SPENDING",
            bg="#1E293B",
            fg="#818CF8",
            font=(FONT, 8, "bold")
        ).pack(anchor="w", padx=13, pady=(12, 4))

        tk.Label(
            tip,
            text=(
                "Set your salary and spending limit. "
                "The app will warn you before you overspend."
            ),
            bg="#1E293B",
            fg="#CBD5E1",
            font=(FONT, 9),
            wraplength=175,
            justify="left"
        ).pack(anchor="w", padx=13, pady=(0, 12))

        tk.Label(
            sidebar,
            text="Local • Private • SQLite",
            bg=COLORS["sidebar"],
            fg="#64748B",
            font=(FONT, 8)
        ).pack(anchor="w", padx=23, pady=(0, 20))

    def sidebar_item(self, parent, icon, text, active=False):
        bg = COLORS["sidebar_active"] if active else COLORS["sidebar"]

        frame = tk.Frame(
            parent,
            bg=bg,
            cursor="hand2"
        )
        frame.pack(fill="x", padx=12, pady=3, ipady=5)

        tk.Label(
            frame,
            text=icon,
            bg=bg,
            fg="#FFFFFF" if active else COLORS["sidebar_text"],
            font=(FONT, 13)
        ).pack(side="left", padx=(12, 12))

        tk.Label(
            frame,
            text=text,
            bg=bg,
            fg="#FFFFFF" if active else COLORS["sidebar_text"],
            font=(FONT, 10, "bold" if active else "normal")
        ).pack(side="left")

    def build_content(self):
        content = ttk.Frame(
            self.root,
            padding=(28, 24, 28, 18)
        )
        content.grid(row=0, column=1, sticky="nsew")

        content.columnconfigure(0, weight=1)
        content.rowconfigure(4, weight=1)

        # Header
        header = ttk.Frame(content)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 18))
        header.columnconfigure(0, weight=1)

        ttk.Label(
            header,
            text="Good to see you 👋",
            style="Subtitle.TLabel"
        ).grid(row=0, column=0, sticky="w")

        ttk.Label(
            header,
            text="Financial Overview",
            style="Title.TLabel"
        ).grid(row=1, column=0, sticky="w", pady=(3, 2))

        ttk.Label(
            header,
            text="Track your spending and stay within your limits.",
            style="Subtitle.TLabel"
        ).grid(row=2, column=0, sticky="w")

        ttk.Button(
            header,
            text="＋  Add Expense",
            style="Accent.TButton",
            command=lambda: self.amount_entry.focus_set()
        ).grid(row=1, column=1, rowspan=2, sticky="e")

        # KPI
        stats = ttk.Frame(content)
        stats.grid(row=1, column=0, sticky="ew", pady=(0, 14))

        for i in range(5):
            stats.columnconfigure(i, weight=1)

        self.kpi(
            stats, 0, "MONTHLY SALARY",
            self.salary_display,
            "Your income",
            COLORS["primary"], "#EEF2FF"
        )

        self.kpi(
            stats, 1, "THIS MONTH",
            self.spending_display,
            "Current spending",
            COLORS["orange"], COLORS["orange_bg"]
        )

        self.kpi(
            stats, 2, "REMAINING",
            self.remaining_display,
            "After expenses",
            COLORS["green"], COLORS["green_bg"]
        )

        self.kpi(
            stats, 3, "EXPENSE LIMIT",
            self.limit_display,
            "Monthly cap",
            COLORS["red"], COLORS["red_bg"]
        )

        self.kpi(
            stats, 4, "TOP CATEGORY",
            self.top_category_display,
            "Highest spending",
            COLORS["blue"], COLORS["blue_bg"]
        )

        # Budget progress
        self.build_progress(content)

        # Three cards
        cards = ttk.Frame(content)
        cards.grid(row=3, column=0, sticky="ew", pady=(0, 14))

        for i in range(3):
            cards.columnconfigure(i, weight=1)

        self.build_budget_card(cards)
        self.build_add_card(cards)
        self.build_filter_card(cards)

        # Transactions
        self.build_transactions(content)

        self.status = ttk.Label(
            content,
            text="Ready",
            style="Subtitle.TLabel"
        )
        self.status.grid(row=5, column=0, sticky="w", pady=(8, 0))

    def kpi(
        self,
        parent,
        column,
        title,
        variable,
        subtitle,
        accent,
        accent_bg
    ):
        card = tk.Frame(
            parent,
            bg=COLORS["card"],
            highlightthickness=1,
            highlightbackground=COLORS["border"]
        )
        card.grid(
            row=0,
            column=column,
            sticky="ew",
            padx=(0 if column == 0 else 5, 0)
        )

        left = tk.Frame(card, bg=COLORS["card"])
        left.pack(
            side="left",
            fill="both",
            expand=True,
            padx=13,
            pady=10
        )

        tk.Label(
            left,
            text=title,
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8, "bold")
        ).pack(anchor="w")

        tk.Label(
            left,
            textvariable=variable,
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=(FONT, 15, "bold")
        ).pack(anchor="w", pady=(4, 1))

        tk.Label(
            left,
            text=subtitle,
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8)
        ).pack(anchor="w")

        tk.Label(
            card,
            text="●",
            bg=accent_bg,
            fg=accent,
            font=(FONT, 12, "bold"),
            width=3,
            height=2
        ).pack(side="right", padx=(0, 10))

    # ========================================================
    # BUDGET PROGRESS
    # ========================================================

    def build_progress(self, parent):
        card = tk.Frame(
            parent,
            bg=COLORS["card"],
            highlightthickness=1,
            highlightbackground=COLORS["border"]
        )
        card.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        card.columnconfigure(0, weight=1)

        top = tk.Frame(card, bg=COLORS["card"])
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(11, 4))
        top.columnconfigure(0, weight=1)

        tk.Label(
            top,
            text="Monthly Expense Limit",
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=(FONT, 10, "bold")
        ).grid(row=0, column=0, sticky="w")

        self.percent_label = tk.Label(
            top,
            text="0%",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 9, "bold")
        )
        self.percent_label.grid(row=0, column=1, sticky="e")

        self.progress = ttk.Progressbar(
            card,
            orient="horizontal",
            mode="determinate",
            maximum=100
        )
        self.progress.grid(
            row=1, column=0, sticky="ew",
            padx=16, pady=(0, 5)
        )

        self.progress_label = tk.Label(
            card,
            text="Set a monthly limit to track your budget.",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8),
            anchor="w"
        )
        self.progress_label.grid(
            row=2, column=0, sticky="ew",
            padx=16, pady=(0, 10)
        )

    def update_progress(self):
        _, limit = self.get_budget()
        spending = self.month_spending

        if limit <= 0:
            self.progress["value"] = 0
            self.percent_label.config(text="0%")
            self.progress_label.config(
                text="Set a monthly limit to track your budget.",
                fg=COLORS["muted"]
            )
            return

        percent = spending / limit * 100
        self.progress["value"] = min(percent, 100)
        self.percent_label.config(text=f"{percent:.0f}%")

        remaining = limit - spending

        if percent >= 100:
            text = f"⚠ Limit exceeded by {money(abs(remaining))}."
            color = COLORS["red"]
        elif percent >= 90:
            text = f"⚠ Very close to your limit. {money(remaining)} remaining."
            color = COLORS["red"]
        elif percent >= 80:
            text = f"⚠ {percent:.0f}% used. {money(remaining)} remaining."
            color = COLORS["orange"]
        else:
            text = f"✓ {money(remaining)} remaining within your limit."
            color = COLORS["green"]

        self.progress_label.config(
            text=text,
            fg=color
        )

    # ========================================================
    # BUDGET CARD
    # ========================================================

    def build_budget_card(self, parent):
        card = tk.Frame(
            parent,
            bg=COLORS["card"],
            highlightthickness=1,
            highlightbackground=COLORS["border"]
        )
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        inner = tk.Frame(card, bg=COLORS["card"])
        inner.pack(fill="both", expand=True, padx=15, pady=12)

        tk.Label(
            inner,
            text="Budget & Salary",
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=(FONT, 11, "bold")
        ).pack(anchor="w")

        tk.Label(
            inner,
            text="Set your monthly financial boundaries.",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8)
        ).pack(anchor="w", pady=(2, 7))

        self.label_field(
            inner,
            "MONTHLY SALARY",
            self.salary_var
        )

        self.label_field(
            inner,
            "MONTHLY EXPENSE LIMIT",
            self.limit_var
        )

        ttk.Button(
            inner,
            text="✓  Save Budget",
            style="Accent.TButton",
            command=self.save_budget
        ).pack(fill="x", pady=(1, 5))

        self.budget_status_label = tk.Label(
            inner,
            textvariable=self.budget_message,
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8),
            wraplength=230,
            justify="left"
        )
        self.budget_status_label.pack(anchor="w")

    def label_field(self, parent, label, variable):
        tk.Label(
            parent,
            text=label,
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8, "bold")
        ).pack(anchor="w")

        ttk.Entry(
            parent,
            textvariable=variable
        ).pack(fill="x", pady=(2, 6))

    # ========================================================
    # ADD CARD
    # ========================================================

    def build_add_card(self, parent):
        card = tk.Frame(
            parent,
            bg=COLORS["card"],
            highlightthickness=1,
            highlightbackground=COLORS["border"]
        )
        card.grid(row=0, column=1, sticky="nsew", padx=6)

        inner = tk.Frame(card, bg=COLORS["card"])
        inner.pack(fill="both", expand=True, padx=15, pady=12)

        tk.Label(
            inner,
            text="Add Expense",
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=(FONT, 11, "bold")
        ).pack(anchor="w")

        tk.Label(
            inner,
            text="Record your spending quickly.",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8)
        ).pack(anchor="w", pady=(2, 7))

        self.small_field(inner, "DATE", self.date_var)

        self.amount_entry = self.small_field(
            inner,
            "AMOUNT",
            self.amount_var
        )

        tk.Label(
            inner,
            text="CATEGORY",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8, "bold")
        ).pack(anchor="w")

        self.category_combo = ttk.Combobox(
            inner,
            textvariable=self.category_var
        )
        self.category_combo.pack(fill="x", pady=(2, 6))

        tk.Label(
            inner,
            text="DESCRIPTION",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8, "bold")
        ).pack(anchor="w")

        self.description_entry = ttk.Entry(
            inner,
            textvariable=self.description_var
        )
        self.description_entry.pack(fill="x", pady=(2, 6))

        row = tk.Frame(inner, bg=COLORS["card"])
        row.pack(fill="x")

        ttk.Button(
            row,
            text="Clear",
            style="Secondary.TButton",
            command=self.clear_form
        ).pack(
            side="left",
            fill="x",
            expand=True,
            padx=(0, 4)
        )

        ttk.Button(
            row,
            text="＋ Save",
            style="Accent.TButton",
            command=self.add_expense
        ).pack(
            side="left",
            fill="x",
            expand=True,
            padx=(4, 0)
        )

        self.amount_entry.bind(
            "<Return>",
            lambda event: self.add_expense()
        )

        self.description_entry.bind(
            "<Return>",
            lambda event: self.add_expense()
        )

    def small_field(self, parent, label, variable):
        tk.Label(
            parent,
            text=label,
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8, "bold")
        ).pack(anchor="w")

        entry = ttk.Entry(
            parent,
            textvariable=variable
        )
        entry.pack(fill="x", pady=(2, 6))
        return entry

    # ========================================================
    # FILTER CARD
    # ========================================================

    def build_filter_card(self, parent):
        card = tk.Frame(
            parent,
            bg=COLORS["card"],
            highlightthickness=1,
            highlightbackground=COLORS["border"]
        )
        card.grid(row=0, column=2, sticky="nsew", padx=(6, 0))

        inner = tk.Frame(card, bg=COLORS["card"])
        inner.pack(fill="both", expand=True, padx=15, pady=12)

        tk.Label(
            inner,
            text="Find Transactions",
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=(FONT, 11, "bold")
        ).pack(anchor="w")

        tk.Label(
            inner,
            text="Search and filter your records.",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8)
        ).pack(anchor="w", pady=(2, 7))

        ttk.Entry(
            inner,
            textvariable=self.search_var
        ).pack(fill="x", pady=(0, 6))

        self.filter_combo = ttk.Combobox(
            inner,
            textvariable=self.filter_category_var,
            state="readonly"
        )
        self.filter_combo.pack(fill="x", pady=(0, 6))

        date_row = tk.Frame(inner, bg=COLORS["card"])
        date_row.pack(fill="x")

        ttk.Entry(
            date_row,
            textvariable=self.from_var
        ).pack(
            side="left",
            fill="x",
            expand=True,
            padx=(0, 3)
        )

        ttk.Entry(
            date_row,
            textvariable=self.to_var
        ).pack(
            side="left",
            fill="x",
            expand=True,
            padx=(3, 0)
        )

        ttk.Button(
            inner,
            text="Reset Filters",
            style="Secondary.TButton",
            command=self.reset_filters
        ).pack(fill="x", pady=(7, 0))

    # ========================================================
    # TRANSACTION TABLE
    # ========================================================

    def build_transactions(self, parent):
        card = tk.Frame(
            parent,
            bg=COLORS["card"],
            highlightthickness=1,
            highlightbackground=COLORS["border"]
        )
        card.grid(row=4, column=0, sticky="nsew")

        card.columnconfigure(0, weight=1)
        card.rowconfigure(1, weight=1)

        top = tk.Frame(card, bg=COLORS["card"])
        top.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=16,
            pady=(12, 8)
        )
        top.columnconfigure(0, weight=1)

        tk.Label(
            top,
            text="Recent Transactions",
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=(FONT, 11, "bold")
        ).grid(row=0, column=0, sticky="w")

        tk.Label(
            top,
            text="Select rows and press Delete to remove.",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT, 8)
        ).grid(row=1, column=0, sticky="w")

        ttk.Button(
            top,
            text="⬇ Export CSV",
            style="Secondary.TButton",
            command=self.export_csv
        ).grid(row=0, column=1, rowspan=2, padx=5)

        ttk.Button(
            top,
            text="🗑 Delete",
            style="Danger.TButton",
            command=self.delete_selected
        ).grid(row=0, column=2, rowspan=2)

        frame = ttk.Frame(card)
        frame.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=12,
            pady=(0, 12)
        )

        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        columns = (
            "Date",
            "Amount",
            "Category",
            "Description"
        )

        self.tree = ttk.Treeview(
            frame,
            columns=columns,
            show="headings",
            selectmode="extended"
        )

        widths = {
            "Date": 130,
            "Amount": 130,
            "Category": 170,
            "Description": 450
        }

        for column in columns:
            self.tree.heading(
                column,
                text=column,
                command=lambda c=column: self.sort_by(c)
            )

            self.tree.column(
                column,
                width=widths[column],
                anchor="e" if column == "Amount" else "w",
                stretch=column == "Description"
            )

        scrollbar = ttk.Scrollbar(
            frame,
            orient="vertical",
            command=self.tree.yview
        )

        self.tree.configure(
            yscrollcommand=scrollbar.set
        )

        self.tree.grid(
            row=0,
            column=0,
            sticky="nsew"
        )

        scrollbar.grid(
            row=0,
            column=1,
            sticky="ns"
        )

        self.tree.tag_configure(
            "odd",
            background=COLORS["card"]
        )

        self.tree.tag_configure(
            "even",
            background=COLORS["table_alt"]
        )

    # ========================================================
    # BUDGET LOGIC
    # ========================================================

    def get_budget(self):
        try:
            salary = float(
                self.salary_var.get()
                .strip()
                .replace(",", "")
                or 0
            )
        except ValueError:
            salary = 0.0

        try:
            limit = float(
                self.limit_var.get()
                .strip()
                .replace(",", "")
                or 0
            )
        except ValueError:
            limit = 0.0

        return max(0, salary), max(0, limit)

    def save_budget_settings(self):
        salary, limit = self.get_budget()

        if salary < 0 or limit < 0:
            messagebox.showwarning(
                "Invalid amount",
                "Salary and limit cannot be negative."
            )
            return False

        if salary > 0 and limit > salary:
            answer = messagebox.askyesno(
                "Budget warning",
                (
                    "Your expense limit is higher than your salary.\n\n"
                    "Do you still want to save it?"
                )
            )

            if not answer:
                return False

        try:
            save_settings(salary, limit)
        except OSError as error:
            messagebox.showerror(
                "Save Error",
                str(error)
            )
            return False

        self.salary_var.set(
            f"{salary:.2f}" if salary else ""
        )
        self.limit_var.set(
            f"{limit:.2f}" if limit else ""
        )

        self.refresh()
        self.set_status("✓ Salary and expense limit saved.")
        return True

    def save_budget(self):
        self.save_budget_settings()

    # ========================================================
    # DATA
    # ========================================================

    def current_month_total(self):
        month = date.today().strftime("%Y-%m")

        result = fetch_all(
            """
            SELECT COALESCE(SUM(amount), 0)
            FROM expenses
            WHERE SUBSTR(date, 1, 7) = ?
            """,
            (month,)
        )

        return float(result[0][0] or 0)

    def refresh_categories(self):
        used = [
            row[0]
            for row in fetch_all(
                """
                SELECT DISTINCT category
                FROM expenses
                ORDER BY category
                """
            )
            if row[0]
        ]

        categories = sorted(
            set(CATEGORIES) | set(used)
        )

        self.category_combo["values"] = categories
        self.filter_combo["values"] = ["All"] + categories

    def schedule_refresh(self):
        if self.filter_job:
            try:
                self.root.after_cancel(self.filter_job)
            except tk.TclError:
                pass

        self.filter_job = self.root.after(250, self.run_scheduled_refresh)

    def run_scheduled_refresh(self):
        self.filter_job = None
        self.refresh()

    def refresh(self):
        sql = """
            SELECT id, date, amount, category, description
            FROM expenses
            WHERE 1 = 1
        """

        params = []

        search = self.search_var.get().strip()

        if search:
            sql += """
                AND (
                    category LIKE ?
                    OR description LIKE ?
                )
            """
            params.extend([
                f"%{search}%",
                f"%{search}%"
            ])

        category = self.filter_category_var.get()

        if category and category != "All":
            sql += " AND category = ?"
            params.append(category)

        from_date = self.from_var.get().strip()
        to_date = self.to_var.get().strip()

        if from_date:
            try:
                datetime.strptime(
                    from_date,
                    "%Y-%m-%d"
                )
            except ValueError:
                self.set_status(
                    "Invalid From date. Use YYYY-MM-DD."
                )
                return

            sql += " AND date >= ?"
            params.append(from_date)

        if to_date:
            try:
                datetime.strptime(
                    to_date,
                    "%Y-%m-%d"
                )
            except ValueError:
                self.set_status(
                    "Invalid To date. Use YYYY-MM-DD."
                )
                return

            sql += " AND date <= ?"
            params.append(to_date)

        self.rows = fetch_all(
            sql,
            params
        )

        self.render_table()
        self.month_spending = self.current_month_total()
        self.update_dashboard()

    def render_table(self):
        index_map = {
            "Date": 1,
            "Amount": 2,
            "Category": 3,
            "Description": 4
        }

        index = index_map[self.sort_col]

        def key(row):
            value = row[index]

            if self.sort_col == "Amount":
                try:
                    return float(value or 0)
                except (TypeError, ValueError):
                    return 0

            return str(value or "").lower()

        rows = sorted(
            self.rows,
            key=key,
            reverse=self.sort_reverse
        )

        self.tree.delete(
            *self.tree.get_children()
        )

        for i, row in enumerate(rows):
            expense_id, d, amount, category, description = row

            self.tree.insert(
                "",
                "end",
                iid=str(expense_id),
                values=(
                    d,
                    money(amount),
                    category or "Other",
                    description or "—"
                ),
                tags=("even" if i % 2 else "odd",)
            )

        for column in index_map:
            arrow = ""

            if column == self.sort_col:
                arrow = (
                    " ▼"
                    if self.sort_reverse
                    else " ▲"
                )

            self.tree.heading(
                column,
                text=column + arrow
            )

    def update_dashboard(self):
        salary, limit = self.get_budget()
        spending = self.month_spending

        by_category = defaultdict(float)

        for row in self.rows:
            by_category[row[3] or "Other"] += float(row[2])

        top_category = (
            max(by_category, key=by_category.get)
            if by_category
            else "—"
        )

        remaining = salary - spending

        self.salary_display.set(
            money(salary) if salary else "Not set"
        )

        self.spending_display.set(
            money(spending)
        )

        self.limit_display.set(
            money(limit) if limit else "Not set"
        )

        self.top_category_display.set(
            top_category
        )

        self.remaining_display.set(
            money(remaining) if salary else "Set salary"
        )

        if salary <= 0:
            self.budget_message.set(
                "Set your salary to calculate your remaining balance."
            )
            self.budget_status_label.config(
                fg=COLORS["muted"]
            )

        elif remaining < 0:
            self.budget_message.set(
                f"⚠ Salary exceeded by {money(abs(remaining))}."
            )
            self.budget_status_label.config(
                fg=COLORS["red"]
            )

        elif limit > 0:
            limit_remaining = limit - spending
            percent = spending / limit * 100

            if limit_remaining < 0:
                self.budget_message.set(
                    f"⚠ Limit exceeded by {money(abs(limit_remaining))}."
                )
                self.budget_status_label.config(
                    fg=COLORS["red"]
                )
            else:
                self.budget_message.set(
                    f"{percent:.0f}% used • "
                    f"{money(limit_remaining)} remaining."
                )
                self.budget_status_label.config(
                    fg=(
                        COLORS["orange"]
                        if percent >= 80
                        else COLORS["green"]
                    )
                )

        else:
            self.budget_message.set(
                f"{money(remaining)} remaining from salary."
            )
            self.budget_status_label.config(
                fg=COLORS["green"]
            )

        self.update_progress()

    # ========================================================
    # ADD EXPENSE
    # ========================================================

    def add_expense(self):
        d = self.date_var.get().strip()
        amount_text = (
            self.amount_var.get()
            .strip()
            .replace(",", "")
        )
        category = self.category_var.get().strip()
        description = self.description_var.get().strip()

        if not d or not amount_text or not category:
            messagebox.showwarning(
                "Missing information",
                "Date, amount and category are required."
            )
            return

        try:
            parsed_date = datetime.strptime(
                d,
                "%Y-%m-%d"
            ).date()
        except ValueError:
            messagebox.showwarning(
                "Invalid date",
                "Use YYYY-MM-DD."
            )
            return

        try:
            amount = float(amount_text)

            if amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning(
                "Invalid amount",
                "Enter a positive amount."
            )
            return

        salary, limit = self.get_budget()

        today_month = date.today().strftime("%Y-%m")
        expense_month = parsed_date.strftime("%Y-%m")

        current = self.current_month_total()
        new_total = current

        if expense_month == today_month:
            new_total += amount

        # Limit warning
        if (
            limit > 0
            and expense_month == today_month
            and new_total > limit
        ):
            exceeded = new_total - limit

            answer = messagebox.askyesno(
                "⚠ Expense Limit Warning",
                (
                    f"This expense will make your monthly spending "
                    f"{money(new_total)}.\n\n"
                    f"Limit: {money(limit)}\n"
                    f"Over limit: {money(exceeded)}\n\n"
                    "Record this expense anyway?"
                )
            )

            if not answer:
                return

        # Salary warning
        if (
            salary > 0
            and expense_month == today_month
            and new_total > salary
        ):
            exceeded = new_total - salary

            answer = messagebox.askyesno(
                "⚠ Salary Warning",
                (
                    f"Monthly spending will become "
                    f"{money(new_total)}.\n\n"
                    f"Salary: {money(salary)}\n"
                    f"Above salary: {money(exceeded)}\n\n"
                    "Record this expense anyway?"
                )
            )

            if not answer:
                return

        try:
            add_expense(
                d,
                amount,
                category,
                description
            )
        except sqlite3.Error as error:
            messagebox.showerror(
                "Database Error",
                str(error)
            )
            return

        self.clear_form(True)
        self.refresh_categories()
        self.refresh()

        self.set_status(
            f"✓ Added {money(amount)} to {category}"
        )

    def clear_form(self, keep_category=False):
        self.date_var.set(
            date.today().isoformat()
        )
        self.amount_var.set("")
        self.description_var.set("")

        if not keep_category:
            self.category_var.set("")

        self.amount_entry.focus_set()

    # ========================================================
    # FILTERS
    # ========================================================

    def reset_filters(self):
        self.search_var.set("")
        self.filter_category_var.set("All")
        self.from_var.set("")
        self.to_var.set("")
        self.set_status("✓ Filters cleared.")

    # ========================================================
    # DELETE
    # ========================================================

    def delete_selected(self):
        selected = self.tree.selection()

        if not selected:
            messagebox.showinfo(
                "No selection",
                "Select one or more expenses first."
            )
            return

        answer = messagebox.askyesno(
            "Confirm Delete",
            f"Delete {len(selected)} selected expense(s)?"
        )

        if not answer:
            return

        try:
            delete_expenses(selected)
        except sqlite3.Error as error:
            messagebox.showerror(
                "Database Error",
                str(error)
            )
            return

        self.refresh_categories()
        self.refresh()

        self.set_status(
            f"✓ Deleted {len(selected)} expense(s)"
        )

    # ========================================================
    # SORT
    # ========================================================

    def sort_by(self, column):
        if column == self.sort_col:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_col = column
            self.sort_reverse = False

        self.render_table()

    # ========================================================
    # CSV
    # ========================================================

    def export_csv(self):
        if not self.rows:
            messagebox.showinfo(
                "Nothing to export",
                "There are no transactions to export."
            )
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="expenses.csv"
        )

        if not path:
            return

        try:
            with open(
                path,
                "w",
                newline="",
                encoding="utf-8"
            ) as file:
                writer = csv.writer(file)

                writer.writerow([
                    "Date",
                    "Amount",
                    "Category",
                    "Description"
                ])

                for row in self.rows:
                    writer.writerow([
                        row[1],
                        row[2],
                        row[3],
                        row[4]
                    ])

        except OSError as error:
            messagebox.showerror(
                "Export Error",
                str(error)
            )
            return

        self.set_status(
            f"✓ Exported {len(self.rows)} transactions."
        )

    # ========================================================
    # STATUS
    # ========================================================

    def set_status(self, text):
        self.status.config(text=text)

        if self.status_job:
            try:
                self.root.after_cancel(
                    self.status_job
                )
            except tk.TclError:
                pass

        self.status_job = self.root.after(
            5000,
            lambda: self.status.config(text="Ready")
        )


# ============================================================
# START
# ============================================================

if __name__ == "__main__":
    try:
        get_connection().close()

        root = tk.Tk()
        app = ExpenseApp(root)
        root.mainloop()

    except Exception as error:
        try:
            error_root = tk.Tk()
            error_root.withdraw()

            messagebox.showerror(
                "Application Error",
                f"{type(error).__name__}: {error}"
            )

            error_root.destroy()
        except Exception:
            print(
                f"Application Error: "
                f"{type(error).__name__}: {error}"
            )
        raise
