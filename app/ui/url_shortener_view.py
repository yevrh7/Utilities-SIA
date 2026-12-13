import threading
import tkinter as tk
from tkinter import ttk, messagebox
from app.modules.url_shortener import shorten_url, get_user_urls
from app.ui.log_detail_modal import LogDetailModal


class UrlShortenerFrame(ttk.Frame):
    def __init__(self, parent, user_id: int):
        super().__init__(parent)
        self.user_id = user_id
        self._is_shortening = False
        self._build_ui()

    def _build_ui(self):
        # Input section
        input_frame = ttk.Frame(self)
        input_frame.pack(fill="x", pady=(0, 10))

        ttk.Label(input_frame, text="Enter Long URL:").pack(anchor="w")

        entry_row = ttk.Frame(input_frame)
        entry_row.pack(fill="x", pady=(4, 0))

        self.url_entry = ttk.Entry(entry_row, font=("Segoe UI", 10))
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.url_entry.bind("<Return>", self._handle_shorten)

        self.shorten_btn = ttk.Button(
            entry_row,
            text="Shorten URL",
            command=self._handle_shorten,
        )
        self.shorten_btn.pack(side="right")

        # Result + Copy row
        result_frame = ttk.Frame(self)
        result_frame.pack(fill="x", pady=(0, 15))

        ttk.Label(result_frame, text="Shortened Link:").pack(side="left", padx=(0, 8))
        self.short_url_var = tk.StringVar()
        self.result_entry = ttk.Entry(
            result_frame, textvariable=self.short_url_var, state="readonly", width=40
        )
        self.result_entry.pack(side="left", padx=(0, 8))

        ttk.Button(
            result_frame,
            text="Copy",
            command=self._copy_short_url,
        ).pack(side="left")

        # History table
        ttk.Label(self, text="Your Shortened URLs (Double-click a row to view full details):").pack(
            anchor="w", pady=(0, 5)
        )

        tree_container = ttk.Frame(self)
        tree_container.pack(fill="both", expand=True)
        tree_container.rowconfigure(0, weight=1)
        tree_container.columnconfigure(0, weight=1)

        columns = ("original", "short", "date")
        self.url_tree = ttk.Treeview(tree_container, columns=columns, show="headings", height=12)
        self.url_tree.heading("original", text="Original URL")
        self.url_tree.heading("short", text="Short URL")
        self.url_tree.heading("date", text="Created At")

        self.url_tree.column("original", width=380)
        self.url_tree.column("short", width=180)
        self.url_tree.column("date", width=160)

        v_scroll = ttk.Scrollbar(tree_container, orient="vertical", command=self.url_tree.yview)
        h_scroll = ttk.Scrollbar(tree_container, orient="horizontal", command=self.url_tree.xview)
        self.url_tree.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        self.url_tree.grid(row=0, column=0, sticky="nsew")
        v_scroll.grid(row=0, column=1, sticky="ns")
        h_scroll.grid(row=1, column=0, sticky="ew")

        self.url_tree.bind("<Double-1>", self._on_url_log_click)

        self._refresh_url_history()

    def _on_url_log_click(self, event):
        if self.url_tree.identify_region(event.x, event.y) != "cell":
            return
        selected = self.url_tree.selection()
        if not selected:
            return
        orig, short, created = self.url_tree.item(selected[0], "values")
        LogDetailModal(
            self,
            "URL Shortener Log Details",
            {
                "Original URL": orig,
                "Shortened URL": short,
                "Created At": created,
            },
        )

    def _handle_shorten(self, _event=None):
        if self._is_shortening:
            return

        long_url = self.url_entry.get()
        self._is_shortening = True
        self.shorten_btn.config(state="disabled", text="Shortening...")

        threading.Thread(
            target=self._shorten_worker,
            args=(long_url,),
            daemon=True,
        ).start()

    def _shorten_worker(self, long_url: str):
        try:
            success, result = shorten_url(self.user_id, long_url)
        except Exception as e:
            success, result = False, f"Unexpected error: {e}"

        try:
            self.after(0, lambda s=success, r=result: self._on_shorten_complete(s, r))
        except (tk.TclError, RuntimeError):
            pass

    def _on_shorten_complete(self, success: bool, result: str):
        self._is_shortening = False
        if not self.winfo_exists():
            return

        self.shorten_btn.config(state="normal", text="Shorten URL")
        if success:
            self.short_url_var.set(result)
            self.url_entry.delete(0, tk.END)
            self._refresh_url_history()
        else:
            messagebox.showerror("Error", result)

    def _copy_short_url(self):
        val = self.short_url_var.get().strip()
        if not val:
            messagebox.showwarning("Nothing to Copy", "Shorten a URL first.")
            return
        self.clipboard_clear()
        self.clipboard_append(val)
        messagebox.showinfo("Copied", "Short URL copied to clipboard.")

    def _refresh_url_history(self):
        for row in self.url_tree.get_children():
            self.url_tree.delete(row)

        for record in get_user_urls(self.user_id):
            self.url_tree.insert(
                "", "end", values=(record["original_url"], record["short_url"], record["created_at"])
            )