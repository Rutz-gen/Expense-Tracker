import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
from tkcalendar import DateEntry
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import calendar



# ---------------- Database Setup ----------------
conn = sqlite3.connect("expenses.db")
cur = conn.cursor()

# Expenses table
cur.execute("""
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    amount REAL NOT NULL,
    category TEXT NOT NULL,
    note TEXT,
    date TEXT NOT NULL
)
""")

# Income table
cur.execute("""
CREATE TABLE IF NOT EXISTS income (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    amount REAL NOT NULL,
    date TEXT NOT NULL
)
""")

# Budget table
cur.execute("""
CREATE TABLE IF NOT EXISTS budget (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    amount REAL NOT NULL,
    month TEXT NOT NULL,
    year TEXT NOT NULL
)
""")

conn.commit()

categories = ["Food", "Rent", "Travel", "Shopping", "Other"]
months = list(calendar.month_name)[1:]  # ['January', 'February', ...]

# ---------------- Helper: Validation ----------------
def validate_numeric(P):
    """Allow only numbers and one decimal point"""
    if P == "" or P.replace(".", "", 1).isdigit():
        return True
    return False

# ---------------- Functions ----------------
def add_budget():
    def submit():
        cat = cat_var.get().strip()
        amt_str = amount_var.get().strip()
        selected_month = month_var.get().strip()
        year = year_var.get().strip()

        # Validation checks
        if not (cat and amt_str and selected_month and year):
            messagebox.showwarning("Validation Error", "All fields are required")
            return

        # Check valid amount
        try:
            amt = float(amt_str)
            if amt <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Enter valid budget amount")
            return

        # Convert month name → number string
        month_num = months.index(selected_month) + 1
        month_str = f"{month_num:02d}"

        # Duplicate check
        cur.execute("SELECT * FROM budget WHERE category=? AND month=? AND year=?", (cat, month_str, year))
        if cur.fetchone():
            messagebox.showwarning("Duplicate Budget", f"Budget already set for {cat} in {selected_month} {year}")
            return

        # Insert budget
        cur.execute("INSERT INTO budget (category, amount, month, year) VALUES (?, ?, ?, ?)", (cat, amt, month_str, year))
        conn.commit()
        messagebox.showinfo("Success", f"Budget of ₹{amt:.2f} added for {cat} ✅")
        win.destroy()

    # UI for Add Budget
    win = tk.Toplevel(root)
    win.title("Add Budget")
    win.grab_set()

    tk.Label(win, text="Category:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
    cat_var = tk.StringVar()
    cat_dropdown = ttk.Combobox(win, textvariable=cat_var, values=categories, state="readonly")
    cat_dropdown.grid(row=0, column=1, padx=5, pady=5)
    cat_dropdown.set(categories[0])

    tk.Label(win, text="Month:").grid(row=1, column=0, padx=5, pady=5, sticky="e")
    month_var = tk.StringVar()
    month_dropdown = ttk.Combobox(win, textvariable=month_var, values=months, state="readonly")
    month_dropdown.grid(row=1, column=1, padx=5, pady=5)
    month_dropdown.set(months[0])

    tk.Label(win, text="Year:").grid(row=2, column=0, padx=5, pady=5, sticky="e")
    year_var = tk.StringVar(value=str(date.today().year))
    tk.Entry(win, textvariable=year_var).grid(row=2, column=1, padx=5, pady=5)

    tk.Label(win, text="Amount:").grid(row=3, column=0, padx=5, pady=5, sticky="e")
    amount_var = tk.StringVar()
    vcmd = (win.register(validate_numeric), "%P")
    tk.Entry(win, textvariable=amount_var, validate="key", validatecommand=vcmd).grid(row=3, column=1, padx=5, pady=5)

    tk.Button(win, text="Add", command=submit).grid(row=4, column=0, columnspan=2, pady=10)


def view_budget():
    def delete_budget():
        selected = tree.selection()
        if not selected:
            return
        item = tree.item(selected[0])
        bid = item['values'][0]
        confirm = messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this budget?")
        if not confirm:
            return
        cur.execute("DELETE FROM budget WHERE id=?", (bid,))
        conn.commit()
        messagebox.showinfo("Deleted", "Budget deleted successfully ✅")
        refresh()

    def edit_budget():
        selected = tree.selection()
        if not selected:
            return
        item = tree.item(selected[0])
        bid, cat, amt, m, y = item['values']

        def update():
            new_cat = edit_cat.get()
            new_amt = edit_amt.get()
            new_month = edit_month.get()
            new_year = edit_year.get()

            try:
                amt_val = float(new_amt)
                if amt_val <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Error", "Enter valid amount")
                return

            # Convert month name to number
            month_num = months.index(new_month) + 1
            month_str = f"{month_num:02d}"

            # Duplicate check (ignore same ID)
            cur.execute("SELECT id FROM budget WHERE category=? AND month=? AND year=? AND id!=?", 
                        (new_cat, month_str, new_year, bid))
            if cur.fetchone():
                messagebox.showwarning("Duplicate", f"Budget already exists for {new_cat} in {new_month} {new_year}")
                return

            cur.execute("UPDATE budget SET category=?, amount=?, month=?, year=? WHERE id=?", 
                        (new_cat, amt_val, month_str, new_year, bid))
            conn.commit()
            messagebox.showinfo("Updated", "Budget updated successfully ✅")
            edit_win.destroy()
            refresh()

        edit_win = tk.Toplevel(win)
        edit_win.title("Edit Budget")
        edit_win.grab_set()

        tk.Label(edit_win, text="Category:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        edit_cat = ttk.Combobox(edit_win, values=categories, state="readonly")
        edit_cat.set(cat)
        edit_cat.grid(row=0, column=1, padx=5, pady=5)

        tk.Label(edit_win, text="Amount:").grid(row=1, column=0, padx=5, pady=5, sticky="e")
        edit_amt = tk.Entry(edit_win)
        edit_amt.insert(0, amt)
        edit_amt.grid(row=1, column=1, padx=5, pady=5)

        tk.Label(edit_win, text="Month:").grid(row=2, column=0, padx=5, pady=5, sticky="e")
        edit_month = ttk.Combobox(edit_win, values=months, state="readonly")
        edit_month.set(months[int(m)-1])
        edit_month.grid(row=2, column=1, padx=5, pady=5)

        tk.Label(edit_win, text="Year:").grid(row=3, column=0, padx=5, pady=5, sticky="e")
        edit_year = tk.Entry(edit_win)
        edit_year.insert(0, y)
        edit_year.grid(row=3, column=1, padx=5, pady=5)

        tk.Button(edit_win, text="Update", command=update).grid(row=4, column=0, columnspan=2, pady=10)

    def refresh():
        for row in tree.get_children():
            tree.delete(row)
        cur.execute("SELECT * FROM budget")
        for r in cur.fetchall():
            bid, cat, amt, m, y = r
            month_name = months[int(m)-1]
            tree.insert("", tk.END, values=(bid, cat, amt, month_name, y))

    win = tk.Toplevel(root)
    win.title("View Budgets")

    columns = ("ID", "Category", "Amount", "Month", "Year")
    tree = ttk.Treeview(win, columns=columns, show="headings")
    for col in columns:
        tree.heading(col, text=col)
    tree.pack(fill=tk.BOTH, expand=True)

    btn_frame = tk.Frame(win)
    btn_frame.pack(pady=5)
    tk.Button(btn_frame, text="Edit", command=edit_budget).pack(side=tk.LEFT, padx=10)
    tk.Button(btn_frame, text="Delete", command=delete_budget).pack(side=tk.LEFT, padx=10)

    refresh()


# Expense functions
def add_expense():
    def submit():
        try:
            amt = float(amount_var.get())
            cat = cat_var.get()
            d = str(date_entry.get_date())
            note = note_var.get()
            cur.execute("INSERT INTO expenses (amount, category, note, date) VALUES (?, ?, ?, ?)", (amt, cat, note, d))
            conn.commit()
            messagebox.showinfo("Success", f"Expense of ₹{amt:.2f} added ✅")
            win.destroy()
        except:
            messagebox.showerror("Error", "Enter valid expense amount")

    win = tk.Toplevel(root)
    win.title("Add Expense")

    tk.Label(win, text="Amount:").grid(row=0, column=0)
    amount_var = tk.StringVar()
    vcmd = (win.register(validate_numeric), "%P")
    tk.Entry(win, textvariable=amount_var, validate="key", validatecommand=vcmd).grid(row=0, column=1)

    tk.Label(win, text="Category:").grid(row=1, column=0)
    cat_var = tk.StringVar()
    cat_dropdown = ttk.Combobox(win, textvariable=cat_var, values=categories, state="readonly")
    cat_dropdown.grid(row=1, column=1)
    cat_dropdown.set(categories[0])

    tk.Label(win, text="Date:").grid(row=2, column=0)
    date_entry = DateEntry(win, width=12, date_pattern="yyyy-mm-dd")
    date_entry.grid(row=2, column=1)

    tk.Label(win, text="Note:").grid(row=3, column=0)
    note_var = tk.StringVar()
    tk.Entry(win, textvariable=note_var).grid(row=3, column=1)

    tk.Button(win, text="Add", command=submit).grid(row=4, column=0, columnspan=2, pady=10)


def view_expenses():
    def delete_expense():
        selected = tree.selection()
        if not selected:
            return
        item = tree.item(selected[0])
        eid = item['values'][0]
        confirm = messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this expense?")
        if not confirm:
            return
        cur.execute("DELETE FROM expenses WHERE id=?", (eid,))
        conn.commit()
        messagebox.showinfo("Deleted", "Expense deleted successfully ✅")
        refresh()

    def edit_expense():
        selected = tree.selection()
        if not selected:
            return
        item = tree.item(selected[0])
        eid, amt, cat, note, d = item['values']

        def update():
            try:
                new_amt = float(edit_amt.get())
                cur.execute("UPDATE expenses SET amount=?, note=? WHERE id=?", (new_amt, edit_note.get(), eid))
                conn.commit()
                messagebox.showinfo("Updated", "Expense updated successfully ✅")
                edit_win.destroy()
                refresh()
            except:
                messagebox.showerror("Error", "Invalid amount")

        edit_win = tk.Toplevel(win)
        tk.Label(edit_win, text="Amount:").pack(pady=5)
        edit_amt = tk.Entry(edit_win)
        edit_amt.insert(0, amt)
        edit_amt.pack(pady=5)
        tk.Label(edit_win, text="Note:").pack(pady=5)
        edit_note = tk.Entry(edit_win)
        edit_note.insert(0, note)
        edit_note.pack(pady=5)
        tk.Button(edit_win, text="Update", command=update).pack(pady=5)

    def refresh():
        for row in tree.get_children():
            tree.delete(row)
        cur.execute("SELECT * FROM expenses")
        for r in cur.fetchall():
            tree.insert("", tk.END, values=r)

    win = tk.Toplevel(root)
    win.title("View Expenses")

    columns = ("ID", "Amount", "Category", "Note", "Date")
    tree = ttk.Treeview(win, columns=columns, show="headings")
    for col in columns:
        tree.heading(col, text=col)
    tree.pack(fill=tk.BOTH, expand=True)

    btn_frame = tk.Frame(win)
    btn_frame.pack(pady=5)
    tk.Button(btn_frame, text="Edit", command=edit_expense).pack(side=tk.LEFT, padx=10)
    tk.Button(btn_frame, text="Delete", command=delete_expense).pack(side=tk.LEFT, padx=10)

    refresh()


# Report functions
def show_pie_chart():
    cur.execute("SELECT category, SUM(amount) FROM expenses GROUP BY category")
    data = cur.fetchall()
    if not data:
        messagebox.showinfo("No Data", "No expenses to show")
        return

    categories, amounts = zip(*data)

    plt.figure(figsize=(6, 6))
    plt.pie(amounts, autopct="%1.1f%%", startangle=90)
    plt.legend(categories, title="Categories", bbox_to_anchor=(1.05, 1), loc="upper left")
    plt.title("Expenses by Category")
    plt.axis("equal")  # Equal aspect ratio
    plt.tight_layout()
    plt.show()


def show_dashboard():
    cur.execute("SELECT category, SUM(amount) FROM expenses GROUP BY category")
    data = cur.fetchall()
    fig, ax = plt.subplots()
    if data:
        cats, amts = zip(*data)
        ax.bar(cats, amts)
        ax.set_title("Dashboard: Category-wise Expenses")
        ax.set_ylabel("Amount (₹)")
    else:
        ax.text(0.5, 0.5, "No data", ha='center')
    canvas = FigureCanvasTkAgg(fig, master=root)
    canvas.draw()
    canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)


# ---------------- UI ----------------
root = tk.Tk()
root.title("Smart Expense Tracker 💸")

# Fullscreen
root.state("zoomed")

# Menu
menubar = tk.Menu(root)
root.config(menu=menubar)

budget_menu = tk.Menu(menubar, tearoff=0)
menubar.add_cascade(label="Budget", menu=budget_menu)
budget_menu.add_command(label="Add", command=add_budget)
budget_menu.add_command(label="View", command=view_budget)

expense_menu = tk.Menu(menubar, tearoff=0)
menubar.add_cascade(label="Expense", menu=expense_menu)
expense_menu.add_command(label="Add", command=add_expense)
expense_menu.add_command(label="View", command=view_expenses)

report_menu = tk.Menu(menubar, tearoff=0)
menubar.add_cascade(label="Report", menu=report_menu)
report_menu.add_command(label="Pie Chart", command=show_pie_chart)

# Default dashboard
show_dashboard()

root.mainloop()
