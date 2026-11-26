"""
Simple PDF Viewer for PC
------------------------
Install:  pip install pymupdf pillow
Run:      python pdf_viewer.py [file.pdf]

Features: open, page navigation, zoom, fit-width, rotate, text search with
highlights, go-to-page, keyboard shortcuts, mouse-wheel scroll / Ctrl+wheel zoom.
"""
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    import fitz  # PyMuPDF
    from PIL import Image, ImageTk
except ImportError:
    print("Pehle install karein:  pip install pymupdf pillow")
    sys.exit(1)


class PDFViewer(tk.Tk):
    def __init__(self, path=None):
        super().__init__()
        self.title("PDF Viewer")
        self.geometry("1000x750")
        self.doc = None
        self.page_no = 0
        self.zoom = 1.2
        self.rotation = 0
        self.hits = []        # list of (page_no, fitz.Rect)
        self.hit_index = -1
        self._photo = None
        # hidden auto page-turn timer
        self.timer_id = None
        self.timer_seconds = 300      # default 5 minute
        self.timer_loop = False
        self.timer_dialog = None
        # slow auto-scroll
        self.scroll_id = None
        self.scroll_speed = 40        # pixels per second
        self.scroll_loop = False
        self.scroll_dialog = None
        self._scroll_acc = 0.0
        self._scroll_dwell = 0.0

        self._build_ui()
        self._bind_keys()
        if path:
            self.open_pdf(path)

    # ---------- UI ----------
    def _build_ui(self):
        menubar = tk.Menu(self)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Open...", accelerator="Ctrl+O", command=self.ask_open)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menubar.add_cascade(label="File", menu=file_menu)
        tools_menu = tk.Menu(menubar, tearoff=0)
        tools_menu.add_command(label="Auto Page Timer...", accelerator="Ctrl+T",
                               command=self.open_timer_dialog)
        tools_menu.add_command(label="Auto Scroll (slow)...", accelerator="Ctrl+E",
                               command=self.open_scroll_dialog)
        tools_menu.add_command(label="Start / Stop Auto Scroll", accelerator="Ctrl+Space",
                               command=self.toggle_autoscroll)
        menubar.add_cascade(label="Tools", menu=tools_menu)
        self.config(menu=menubar)

        bar = ttk.Frame(self, padding=4)
        bar.pack(side=tk.TOP, fill=tk.X)

        ttk.Button(bar, text="Open", command=self.ask_open).pack(side=tk.LEFT, padx=2)
        ttk.Button(bar, text="◀", width=3, command=self.prev_page).pack(side=tk.LEFT, padx=2)

        self.page_var = tk.StringVar(value="0")
        entry = ttk.Entry(bar, textvariable=self.page_var, width=5, justify="center")
        entry.pack(side=tk.LEFT)
        entry.bind("<Return>", lambda e: self.goto_page(self.page_var.get()))
        self.total_lbl = ttk.Label(bar, text="/ 0")
        self.total_lbl.pack(side=tk.LEFT, padx=(2, 6))

        ttk.Button(bar, text="▶", width=3, command=self.next_page).pack(side=tk.LEFT, padx=2)
        ttk.Separator(bar, orient="vertical").pack(side=tk.LEFT, fill=tk.Y, padx=6)

        ttk.Button(bar, text="−", width=3, command=lambda: self.change_zoom(0.8)).pack(side=tk.LEFT)
        self.zoom_lbl = ttk.Label(bar, text="120%", width=6, anchor="center")
        self.zoom_lbl.pack(side=tk.LEFT)
        ttk.Button(bar, text="+", width=3, command=lambda: self.change_zoom(1.25)).pack(side=tk.LEFT)
        ttk.Button(bar, text="Fit width", command=self.fit_width).pack(side=tk.LEFT, padx=4)
        ttk.Button(bar, text="Rotate", command=self.rotate).pack(side=tk.LEFT, padx=2)
        ttk.Separator(bar, orient="vertical").pack(side=tk.LEFT, fill=tk.Y, padx=6)

        self.search_var = tk.StringVar()
        s_entry = ttk.Entry(bar, textvariable=self.search_var, width=22)
        s_entry.pack(side=tk.LEFT)
        s_entry.bind("<Return>", lambda e: self.search())
        ttk.Button(bar, text="Find", command=self.search).pack(side=tk.LEFT, padx=2)
        ttk.Button(bar, text="Next ▸", command=self.next_hit).pack(side=tk.LEFT)
        self.hit_lbl = ttk.Label(bar, text="")
        self.hit_lbl.pack(side=tk.LEFT, padx=6)

        body = ttk.Frame(self)
        body.pack(fill=tk.BOTH, expand=True)
        # yscrollincrement=1 -> 1 "unit" = 1 pixel (smooth, slow scrolling possible)
        self.canvas = tk.Canvas(body, bg="#5a5a5a", highlightthickness=0, yscrollincrement=1)
        vbar = ttk.Scrollbar(body, orient="vertical", command=self.canvas.yview)
        hbar = ttk.Scrollbar(body, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vbar.set, xscrollcommand=hbar.set)
        vbar.pack(side=tk.RIGHT, fill=tk.Y)
        hbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.status = ttk.Label(self, text="File kholne ke liye Ctrl+O dabayein", anchor="w", padding=3)
        self.status.pack(side=tk.BOTTOM, fill=tk.X)

    def _bind_keys(self):
        self.bind("<Control-o>", lambda e: self.ask_open())
        self.bind("<Control-f>", lambda e: self.search_focus())
        self.bind("<Right>", lambda e: self.next_page())
        self.bind("<Left>", lambda e: self.prev_page())
        self.bind("<Prior>", lambda e: self.prev_page())   # PageUp
        self.bind("<Next>", lambda e: self.next_page())    # PageDown
        self.bind("<Control-plus>", lambda e: self.change_zoom(1.25))
        self.bind("<Control-equal>", lambda e: self.change_zoom(1.25))
        self.bind("<Control-minus>", lambda e: self.change_zoom(0.8))
        self.bind("<F3>", lambda e: self.next_hit())
        self.bind("<Control-t>", lambda e: self.open_timer_dialog())
        self.bind("<Control-e>", lambda e: self.open_scroll_dialog())
        self.bind("<Control-space>", lambda e: self.toggle_autoscroll())
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-60, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(60, "units"))
        self.canvas.bind("<Configure>", lambda e: None)

    def search_focus(self):
        for w in self.winfo_children()[0].winfo_children():
            if isinstance(w, ttk.Entry) and w.cget("textvariable") == str(self.search_var):
                w.focus_set()
                w.selection_range(0, tk.END)

    def _on_wheel(self, e):
        if e.state & 0x4:  # Ctrl held
            self.change_zoom(1.1 if e.delta > 0 else 0.9)
        else:
            self.canvas.yview_scroll(int(-e.delta / 120) * 60, "units")

    # ---------- File ----------
    def ask_open(self):
        path = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")])
        if path:
            self.open_pdf(path)

    def open_pdf(self, path):
        try:
            doc = fitz.open(path)
            if doc.needs_pass:
                pw = self._ask_password()
                if pw is None or not doc.authenticate(pw):
                    messagebox.showerror("Error", "Galat password.")
                    return
        except Exception as ex:
            messagebox.showerror("Error", f"PDF open nahi ho saki:\n{ex}")
            return
        if self.doc:
            self.doc.close()
        self.doc = doc
        self.page_no = 0
        self.rotation = 0
        self.hits, self.hit_index = [], -1
        self.hit_lbl.config(text="")
        self.title(f"PDF Viewer - {path.split('/')[-1].split(chr(92))[-1]}")
        self.total_lbl.config(text=f"/ {len(doc)}")
        self.render()

    def _ask_password(self):
        win = tk.Toplevel(self)
        win.title("Password")
        win.transient(self)
        win.grab_set()
        ttk.Label(win, text="Ye PDF password protected hai:").pack(padx=12, pady=(12, 4))
        var = tk.StringVar()
        e = ttk.Entry(win, textvariable=var, show="*")
        e.pack(padx=12, pady=4)
        e.focus_set()
        result = {"v": None}

        def ok(_=None):
            result["v"] = var.get()
            win.destroy()

        e.bind("<Return>", ok)
        ttk.Button(win, text="OK", command=ok).pack(pady=10)
        self.wait_window(win)
        return result["v"]

    # ---------- Rendering ----------
    def render(self):
        if not self.doc:
            return
        page = self.doc[self.page_no]
        page.set_rotation((page.rotation + self.rotation) % 360) if self.rotation else None
        mat = fitz.Matrix(self.zoom, self.zoom)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        self._photo = ImageTk.PhotoImage(img)

        self.canvas.delete("all")
        cw = max(self.canvas.winfo_width(), pix.width)
        x = (cw - pix.width) // 2
        self.canvas.create_image(x + 0, 10, anchor="nw", image=self._photo)
        self.canvas.configure(scrollregion=(0, 0, cw, pix.height + 20))

        # highlights for current page
        for pno, rect in self.hits:
            if pno != self.page_no:
                continue
            r = rect * page.rotation_matrix * mat
            is_cur = self.hit_index >= 0 and self.hits[self.hit_index] == (pno, rect)
            self.canvas.create_rectangle(
                x + r.x0, 10 + r.y0, x + r.x1, 10 + r.y1,
                outline="orange" if is_cur else "",
                fill="#ffe14d" if not is_cur else "#ff9d2e",
                stipple="gray50",
            )

        if self.rotation:
            page.set_rotation((page.rotation - self.rotation) % 360)  # restore

        self.page_var.set(str(self.page_no + 1))
        self.zoom_lbl.config(text=f"{int(self.zoom * 100)}%")
        self.status.config(text=f"Page {self.page_no + 1} of {len(self.doc)}")

    # ---------- Navigation ----------
    def goto_page(self, value):
        if not self.doc:
            return
        try:
            n = int(value) - 1
        except ValueError:
            return
        self.page_no = min(max(n, 0), len(self.doc) - 1)
        self.canvas.yview_moveto(0)
        self.render()

    def next_page(self):
        if self.doc and self.page_no < len(self.doc) - 1:
            self.page_no += 1
            self.canvas.yview_moveto(0)
            self.render()

    def prev_page(self):
        if self.doc and self.page_no > 0:
            self.page_no -= 1
            self.canvas.yview_moveto(0)
            self.render()

    def change_zoom(self, factor):
        self.zoom = min(max(self.zoom * factor, 0.2), 6.0)
        self.render()

    def fit_width(self):
        if not self.doc:
            return
        page = self.doc[self.page_no]
        w = page.rect.height if (page.rotation + self.rotation) % 180 else page.rect.width
        self.zoom = max((self.canvas.winfo_width() - 30) / w, 0.2)
        self.render()

    def rotate(self):
        self.rotation = (self.rotation + 90) % 360
        self.render()

    # ---------- Hidden auto page timer ----------
    # Timer chalne par screen par kuch nahi dikhta. Sirf Tools > Auto Page
    # Timer (Ctrl+T) se set / stop hota hai.
    def open_timer_dialog(self):
        if self.timer_dialog and self.timer_dialog.winfo_exists():
            self.timer_dialog.lift()
            return
        win = tk.Toplevel(self)
        self.timer_dialog = win
        win.title("Auto Page Timer")
        win.transient(self)
        win.resizable(False, False)

        frm = ttk.Frame(win, padding=14)
        frm.pack()
        ttk.Label(frm, text="Har kitne time baad page badle:").grid(row=0, column=0, columnspan=4, sticky="w")

        mins = tk.IntVar(value=self.timer_seconds // 60)
        secs = tk.IntVar(value=self.timer_seconds % 60)
        ttk.Spinbox(frm, from_=0, to=999, width=5, textvariable=mins).grid(row=1, column=0, pady=8)
        ttk.Label(frm, text="min").grid(row=1, column=1, padx=(2, 10))
        ttk.Spinbox(frm, from_=0, to=59, width=5, textvariable=secs).grid(row=1, column=2)
        ttk.Label(frm, text="sec").grid(row=1, column=3, padx=2)

        loop = tk.BooleanVar(value=self.timer_loop)
        ttk.Checkbutton(frm, text="Last page ke baad page 1 par wapas jao (loop)",
                        variable=loop).grid(row=2, column=0, columnspan=4, sticky="w")

        state = ttk.Label(frm, text="")
        state.grid(row=3, column=0, columnspan=4, sticky="w", pady=(8, 0))

        def refresh():
            state.config(text="Status: ON (chal raha hai)" if self.timer_id else "Status: OFF")

        def start():
            try:
                total = int(mins.get()) * 60 + int(secs.get())
            except (tk.TclError, ValueError):
                messagebox.showerror("Error", "Sahi number daalein.", parent=win)
                return
            if total < 1:
                messagebox.showerror("Error", "Time kam se kam 1 second ho.", parent=win)
                return
            if not self.doc:
                messagebox.showinfo("Timer", "Pehle koi PDF open karein.", parent=win)
                return
            self.timer_seconds = total
            self.timer_loop = loop.get()
            self.start_timer()
            refresh()
            win.destroy()   # dialog band, timer background mein chalta rahega

        def stop():
            self.stop_timer()
            refresh()

        btns = ttk.Frame(frm)
        btns.grid(row=4, column=0, columnspan=4, pady=(12, 0))
        ttk.Button(btns, text="Start", command=start).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Stop", command=stop).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Close", command=win.destroy).pack(side=tk.LEFT, padx=4)
        refresh()

    def start_timer(self):
        self.stop_timer()
        self.timer_id = self.after(self.timer_seconds * 1000, self._timer_tick)

    def stop_timer(self):
        if self.timer_id:
            self.after_cancel(self.timer_id)
            self.timer_id = None

    def _timer_tick(self):
        self.timer_id = None
        if not self.doc:
            return
        if self.page_no < len(self.doc) - 1:
            self.next_page()
        elif self.timer_loop:
            self.goto_page(1)
        else:
            return  # last page par timer band
        self.timer_id = self.after(self.timer_seconds * 1000, self._timer_tick)

    # ---------- Slow auto-scroll ----------
    def open_scroll_dialog(self):
        if self.scroll_dialog and self.scroll_dialog.winfo_exists():
            self.scroll_dialog.lift()
            return
        win = tk.Toplevel(self)
        self.scroll_dialog = win
        win.title("Auto Scroll")
        win.transient(self)
        win.resizable(False, False)

        frm = ttk.Frame(win, padding=14)
        frm.pack()
        ttk.Label(frm, text="Scroll speed (kam = dheere, zyada = tez):").pack(anchor="w")

        speed = tk.IntVar(value=int(self.scroll_speed))
        val_lbl = ttk.Label(frm, text=f"{speed.get()} px/sec")

        def on_speed(_=None):
            self.scroll_speed = max(1, int(float(speed.get())))
            val_lbl.config(text=f"{self.scroll_speed} px/sec")

        ttk.Scale(frm, from_=5, to=200, orient="horizontal", length=260,
                  variable=speed, command=on_speed).pack(pady=(8, 0))
        val_lbl.pack()

        loop = tk.BooleanVar(value=self.scroll_loop)
        ttk.Checkbutton(frm, text="Last page ke baad page 1 par wapas jao (loop)",
                        variable=loop,
                        command=lambda: setattr(self, "scroll_loop", loop.get())
                        ).pack(anchor="w", pady=(8, 0))

        state = ttk.Label(frm, text="")
        state.pack(anchor="w", pady=(6, 0))

        def refresh():
            state.config(text="Status: ON" if self.scroll_id else "Status: OFF")

        def start():
            if not self.doc:
                messagebox.showinfo("Auto Scroll", "Pehle koi PDF open karein.", parent=win)
                return
            on_speed()
            self.start_autoscroll()
            refresh()
            win.destroy()

        def stop():
            self.stop_autoscroll()
            refresh()

        btns = ttk.Frame(frm)
        btns.pack(pady=(12, 0))
        ttk.Button(btns, text="Start", command=start).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Stop", command=stop).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Close", command=win.destroy).pack(side=tk.LEFT, padx=4)
        refresh()

    def toggle_autoscroll(self):
        if self.scroll_id:
            self.stop_autoscroll()
        elif self.doc:
            self.start_autoscroll()

    def start_autoscroll(self):
        self.stop_autoscroll()
        self._scroll_acc = 0.0
        self._scroll_dwell = 0.0
        self.scroll_id = self.after(20, self._scroll_tick)

    def stop_autoscroll(self):
        if self.scroll_id:
            self.after_cancel(self.scroll_id)
            self.scroll_id = None

    def _scroll_tick(self):
        self.scroll_id = None
        if not self.doc:
            return
        dt = 0.02
        _, last = self.canvas.yview()
        if last >= 0.9999:                      # page ke end par
            self._scroll_dwell += dt
            if self._scroll_dwell >= 1.0:       # 1 sec ruk kar agla page
                self._scroll_dwell = 0.0
                if self.page_no < len(self.doc) - 1:
                    self.next_page()
                elif self.scroll_loop:
                    self.goto_page(1)
                else:
                    return                      # last page: scroll band
        else:
            self._scroll_dwell = 0.0
            self._scroll_acc += self.scroll_speed * dt
            step = int(self._scroll_acc)
            if step > 0:
                self._scroll_acc -= step
                self.canvas.yview_scroll(step, "units")
        self.scroll_id = self.after(20, self._scroll_tick)

    # ---------- Search ----------
    def search(self):
        if not self.doc:
            return
        text = self.search_var.get().strip()
        self.hits, self.hit_index = [], -1
        if not text:
            self.hit_lbl.config(text="")
            self.render()
            return
        for i, page in enumerate(self.doc):
            for r in page.search_for(text):
                self.hits.append((i, r))
        if not self.hits:
            self.hit_lbl.config(text="Nahi mila")
            self.render()
            return
        self.next_hit()

    def next_hit(self):
        if not self.hits:
            return
        self.hit_index = (self.hit_index + 1) % len(self.hits)
        self.page_no = self.hits[self.hit_index][0]
        self.hit_lbl.config(text=f"{self.hit_index + 1} / {len(self.hits)}")
        self.render()


if __name__ == "__main__":
    PDFViewer(sys.argv[1] if len(sys.argv) > 1 else None).mainloop()
