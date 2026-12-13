import csv
import json
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from typing import Dict, List
from app.modules.fake_data import create_and_save_fake_data, get_user_mock_data
from app.ui.log_detail_modal import LogDetailModal


FIELD_META = {
    "full_name": ("Full Name", 140),
    "email": ("Email", 170),
    "phone_number": ("Phone Number", 130),
    "street_address": ("Street Address", 180),
    "city": ("City", 110),
    "country": ("Country", 120),
    "birthdate": ("Birthdate", 95),
    "job_title": ("Job Title", 140),
    "company": ("Company", 140),
    "national_id": ("National ID", 110),
}


class FakeDataFrame(ttk.Frame):
    def __init__(self, parent, user_id: int):
        super().__init__(parent)
        self.user_id = user_id
        self.field_vars: Dict[str, tk.BooleanVar] = {}
        self.active_generated_cols: List[str] = []
        self.gen_cache: Dict[str, Dict] = {}
        self.hist_cache: Dict[str, Dict] = {}
        self.current_batch: List[Dict] = []
        self._build_ui()

    def _build_ui(self):
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)

        self.gen_tab = ttk.Frame(self.notebook, padding=10)
        self.history_tab = ttk.Frame(self.notebook, padding=10)

        self.notebook.add(self.gen_tab, text="Generate Data")
        self.notebook.add(self.history_tab, text="Saved History")

        self._build_generator_tab()
        self._build_history_tab()

    # ==========================================
    # TAB 1: GENERATOR (DYNAMIC CHECKBOXES)
    # ==========================================
    def _build_generator_tab(self):
        fields_box = ttk.LabelFrame(self.gen_tab, text="Select Fields to Generate", padding=10)
        fields_box.pack(fill="x", pady=(0, 10))

        toggle_row = ttk.Frame(fields_box)
        toggle_row.grid(row=0, column=0, columnspan=5, sticky="w", pady=(0, 8))
        ttk.Button(toggle_row, text="Select All", command=lambda: self._set_all_fields(True)).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(toggle_row, text="Clear All", command=lambda: self._set_all_fields(False)).pack(
            side="left"
        )

        for idx, (key, (label, _)) in enumerate(FIELD_META.items()):
            var = tk.BooleanVar(value=True)
            self.field_vars[key] = var
            row = (idx // 5) + 1
            col = idx % 5
            ttk.Checkbutton(fields_box, text=label, variable=var).grid(
                row=row, column=col, sticky="w", padx=(0, 16), pady=3
            )

        action_row = ttk.Frame(self.gen_tab)
        action_row.pack(fill="x", pady=(0, 10))

        ttk.Label(action_row, text="Records (10–100):").pack(side="left", padx=(0, 8))
        self.count_var = tk.StringVar(value="10")
        ttk.Spinbox(
            action_row, from_=10, to=100, textvariable=self.count_var, width=6
        ).pack(side="left", padx=(0, 12))

        ttk.Button(
            action_row, text="Generate & Save", command=self._handle_generate
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            action_row, text="Copy Selected Row (JSON)", command=self._copy_generated_json
        ).pack(side="right")

        ttk.Button(
            action_row, text="Export Batch...", command=self._export_generated_batch
        ).pack(side="right", padx=(0, 8))

        self.batch_status_label = ttk.Label(
            self.gen_tab, text="Select fields above and click 'Generate & Save' (Double-click any row for details)."
        )
        self.batch_status_label.pack(anchor="w", pady=(0, 6))

        gen_table_container = ttk.Frame(self.gen_tab)
        gen_table_container.pack(fill="both", expand=True)

        self.gen_tree = ttk.Treeview(gen_table_container, show="headings", height=12)
        y_scroll = ttk.Scrollbar(gen_table_container, orient="vertical", command=self.gen_tree.yview)
        x_scroll = ttk.Scrollbar(gen_table_container, orient="horizontal", command=self.gen_tree.xview)
        self.gen_tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.gen_tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        gen_table_container.rowconfigure(0, weight=1)
        gen_table_container.columnconfigure(0, weight=1)

        self.gen_tree.bind("<Double-1>", self._on_gen_row_click)

    def _on_gen_row_click(self, event):
        if self.gen_tree.identify_region(event.x, event.y) != "cell":
            return
        selected = self.gen_tree.selection()
        if not selected or not self.active_generated_cols:
            return
        record = self.gen_cache.get(selected[0])
        if not record:
            return
        details = {
            FIELD_META[col][0]: record.get(col, "")
            for col in self.active_generated_cols
        }
        LogDetailModal(self, "Generated Record Details", details)

    def _set_all_fields(self, state: bool):
        for var in self.field_vars.values():
            var.set(state)

    def _handle_generate(self):
        selected_fields = [k for k, var in self.field_vars.items() if var.get()]
        if not selected_fields:
            messagebox.showwarning("No Fields Selected", "Check at least one data field first.")
            return

        try:
            count = int(self.count_var.get())
        except ValueError:
            messagebox.showerror("Invalid Input", "Enter a valid integer between 10 and 100.")
            return

        success, result = create_and_save_fake_data(self.user_id, selected_fields, count)
        if not success:
            messagebox.showerror("Error", str(result))
            return

        self.active_generated_cols = list(selected_fields)
        self.current_batch = list(result)
        self.gen_cache.clear()
        self.gen_tree.delete(*self.gen_tree.get_children())
        self.gen_tree["columns"] = selected_fields

        for col in selected_fields:
            label, width = FIELD_META[col]
            self.gen_tree.heading(col, text=label)
            self.gen_tree.column(col, width=width, minwidth=80)

        for record in result:
            item_id = self.gen_tree.insert(
                "", "end", values=[record[col] for col in selected_fields]
            )
            self.gen_cache[item_id] = dict(record)

        batch_id = result[0]["batch_id"]
        self.batch_status_label.config(
            text=f"Generated {len(result)} records (Batch ID: {batch_id}) — Double-click any row to inspect."
        )
        self._refresh_history_table()

    def _copy_generated_json(self):
        selected = self.gen_tree.selection()
        if not selected or not self.active_generated_cols:
            messagebox.showwarning("No Selection", "Select a generated row first.")
            return

        record = self.gen_cache.get(selected[0])
        if not record:
            messagebox.showwarning("No Selection", "Select a generated row first.")
            return

        record_dict = {col: record.get(col, "") for col in self.active_generated_cols}
        self.clipboard_clear()
        self.clipboard_append(json.dumps(record_dict, indent=2))
        messagebox.showinfo("Copied", "Selected generated row copied as JSON.")

    def _export_generated_batch(self):
        if not self.current_batch or not self.active_generated_cols:
            messagebox.showwarning("Nothing to Export", "Generate a batch of records first.")
            return

        export_rows = [
            {col: rec.get(col, "") for col in self.active_generated_cols}
            for rec in self.current_batch
        ]
        default_name = f"mock_batch_{self.current_batch[0].get('batch_id', 'data')}.csv"
        self._export_records(export_rows, self.active_generated_cols, default_name)

    # ==========================================
    # TAB 2: SAVED HISTORY (ALL STORED RECORDS)
    # ==========================================
    def _build_history_tab(self):
        top_bar = ttk.Frame(self.history_tab)
        top_bar.pack(fill="x", pady=(0, 8))

        ttk.Label(top_bar, text="All Stored Mock Data Batches (Double-click any row to view):").pack(
            side="left"
        )

        ttk.Button(
            top_bar, text="Copy Selected Row (JSON)", command=self._copy_history_json
        ).pack(side="right")

        ttk.Button(
            top_bar, text="Export History...", command=self._export_history
        ).pack(side="right", padx=(0, 8))

        ttk.Button(
            top_bar, text="Refresh", command=self._refresh_history_table
        ).pack(side="right", padx=(0, 8))

        hist_container = ttk.Frame(self.history_tab)
        hist_container.pack(fill="both", expand=True)

        cols = ("batch_id", *FIELD_META.keys(), "created_at")
        self.hist_tree = ttk.Treeview(hist_container, columns=cols, show="headings", height=15)

        self.hist_tree.heading("batch_id", text="Batch ID")
        self.hist_tree.column("batch_id", width=80, minwidth=70)

        for key, (label, width) in FIELD_META.items():
            self.hist_tree.heading(key, text=label)
            self.hist_tree.column(key, width=width, minwidth=75)

        self.hist_tree.heading("created_at", text="Created At")
        self.hist_tree.column("created_at", width=140, minwidth=110)

        y_scroll = ttk.Scrollbar(hist_container, orient="vertical", command=self.hist_tree.yview)
        x_scroll = ttk.Scrollbar(hist_container, orient="horizontal", command=self.hist_tree.xview)
        self.hist_tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.hist_tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        hist_container.rowconfigure(0, weight=1)
        hist_container.columnconfigure(0, weight=1)

        self.hist_tree.bind("<Double-1>", self._on_hist_row_click)

        self._refresh_history_table()

    def _on_hist_row_click(self, event):
        if self.hist_tree.identify_region(event.x, event.y) != "cell":
            return
        selected = self.hist_tree.selection()
        if not selected:
            return
        record = self.hist_cache.get(selected[0])
        if not record:
            return
        details = {"Batch ID": record.get("batch_id", "")}
        for key, (label, _) in FIELD_META.items():
            val = record.get(key, "")
            if val:
                details[label] = val
        details["Created At"] = str(record.get("created_at", ""))
        LogDetailModal(self, "Stored Mock Record Details", details)

    def _refresh_history_table(self):
        self.hist_cache.clear()
        for row in self.hist_tree.get_children():
            self.hist_tree.delete(row)

        for record in get_user_mock_data(self.user_id):
            item_id = self.hist_tree.insert(
                "",
                "end",
                values=(
                    record["batch_id"],
                    record["full_name"] or "—",
                    record["email"] or "—",
                    record["phone_number"] or "—",
                    record["street_address"] or "—",
                    record["city"] or "—",
                    record["country"] or "—",
                    record["birthdate"] or "—",
                    record["job_title"] or "—",
                    record["company"] or "—",
                    record["national_id"] or "—",
                    record["created_at"],
                ),
            )
            self.hist_cache[item_id] = dict(record)

    def _copy_history_json(self):
        selected = self.hist_tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Select a row in History first.")
            return

        record = self.hist_cache.get(selected[0])
        if not record:
            messagebox.showwarning("No Selection", "Select a row in History first.")
            return

        record_dict = {"batch_id": record.get("batch_id", "")}
        for key in FIELD_META:
            val = record.get(key, "")
            if val:
                record_dict[key] = val
        record_dict["created_at"] = record.get("created_at", "")
        self.clipboard_clear()
        self.clipboard_append(json.dumps(record_dict, indent=2))
        messagebox.showinfo("Copied", "History record copied as JSON.")

    def _export_history(self):
        records = list(self.hist_cache.values())
        if not records:
            messagebox.showwarning(
                "Nothing to Export", "There are no saved history records to export."
            )
            return

        columns = ["batch_id", *FIELD_META.keys(), "created_at"]
        export_rows = [{col: rec.get(col, "") for col in columns} for rec in records]
        self._export_records(export_rows, columns, "mock_data_history.csv")

    def _export_records(self, rows: List[Dict], columns: List[str], default_name: str):
        filepath = filedialog.asksaveasfilename(
            parent=self,
            title="Export Fake Data",
            initialfile=default_name,
            defaultextension=".csv",
            filetypes=[("CSV files (*.csv)", "*.csv"), ("JSON files (*.json)", "*.json")],
        )
        if not filepath:
            return

        try:
            if filepath.lower().endswith(".json"):
                with open(filepath, "w", encoding="utf-8") as f:
                    json.dump(rows, f, indent=2, ensure_ascii=False)
            else:
                with open(filepath, "w", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
                    writer.writeheader()
                    writer.writerows(rows)
            messagebox.showinfo(
                "Export Complete", f"Exported {len(rows)} record(s) to:\n{filepath}"
            )
        except OSError as e:
            messagebox.showerror("Export Error", f"Could not write file:\n{e}")