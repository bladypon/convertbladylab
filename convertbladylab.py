"""
Image <-> ICO Converter (Windows 11)

Supports: JPG, PNG, BMP, GIF, WEBP, TIFF, ICO  (input)
          ICO, PNG, JPG, BMP, GIF, WEBP, TIFF  (output)

Requirements:  pip install pillow
Run:           python ico_converter.py
"""

import ctypes
import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps

INPUT_TYPES = [
    ("Images", "*.jpg *.jpeg *.png *.bmp *.gif *.webp *.tif *.tiff *.ico"),
    ("All files", "*.*"),
]

# list name -> (Pillow format, extension)
OUTPUT_FORMATS = {
    "ICO": ("ICO", ".ico"),
    "PNG": ("PNG", ".png"),
    "JPG": ("JPEG", ".jpg"),
    "BMP": ("BMP", ".bmp"),
    "GIF": ("GIF", ".gif"),
    "WEBP": ("WEBP", ".webp"),
    "TIFF": ("TIFF", ".tiff"),
}

ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]
ICO_DEFAULT = {16, 32, 48, 256}


# ---------------------------------------------------------------- logic ---

def load_image(path):
    """Loads an image; selects the largest size for ICO files."""
    img = Image.open(path)
    if img.format == "ICO":
        sizes = img.info.get("sizes") or img.ico.sizes()
        img.size = max(sizes, key=lambda s: s[0] * s[1])
    img.load()
    img = ImageOps.exif_transpose(img)
    return img.convert("RGBA")


def to_square(img, size=256):
    """Fits the image into a square (transparent background, no distortion)."""
    fitted = ImageOps.contain(img, (size, size), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(fitted, ((size - fitted.width) // 2, (size - fitted.height) // 2), fitted)
    return canvas


def resize_image(img, mode, width, height, keep_ratio, percent):
    iw, ih = img.size
    if mode == "percent":
        f = max(percent, 1) / 100.0
        new = (max(1, round(iw * f)), max(1, round(ih * f)))
    elif mode == "px":
        if keep_ratio:
            if width and height:
                f = min(width / iw, height / ih)
            elif width:
                f = width / iw
            elif height:
                f = height / ih
            else:
                return img
            new = (max(1, round(iw * f)), max(1, round(ih * f)))
        else:
            new = (width or iw, height or ih)
    else:
        return img
    if new == img.size:
        return img
    return img.resize(new, Image.LANCZOS)


def unique_path(folder, name, ext):
    path = os.path.join(folder, name + ext)
    i = 1
    while os.path.exists(path):
        path = os.path.join(folder, f"{name}_{i}{ext}")
        i += 1
    return path


def convert_one(src, o):
    img = load_image(src)
    fmt, ext = OUTPUT_FORMATS[o["format"]]
    folder = o["outdir"] or os.path.dirname(src)
    name = os.path.splitext(os.path.basename(src))[0]
    out = unique_path(folder, name, ext)

    if fmt == "ICO":
        sq = to_square(img, 256)
        sq.save(out, format="ICO", sizes=[(s, s) for s in o["ico_sizes"]])
        return out

    img = resize_image(img, o["mode"], o["width"], o["height"], o["keep_ratio"], o["percent"])
    kwargs = {}
    if o["dpi"]:
        if fmt in ("PNG", "JPEG", "TIFF", "BMP"):
            kwargs["dpi"] = (o["dpi"], o["dpi"])
    if fmt == "JPEG":
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        img = bg
        kwargs.update(quality=o["quality"], optimize=True)
    elif fmt == "WEBP":
        kwargs["quality"] = o["quality"]
    img.save(out, format=fmt, **kwargs)
    return out


# -------------------------------------------------------------- interface ---

class App(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=10)
        self.root = root
        self.pack(fill="both", expand=True)
        self.files = []
        self.q = queue.Queue()
        self.busy = False
        self._build()
        self._on_format()
        self.after(100, self._poll)

    # ---- window layout
    def _build(self):
        # Input files
        lf = ttk.LabelFrame(self, text="1. Files to convert", padding=8)
        lf.pack(fill="both", expand=True)
        box = ttk.Frame(lf)
        box.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(box, height=6, selectmode="extended")
        sb = ttk.Scrollbar(box, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        bt = ttk.Frame(lf)
        bt.pack(fill="x", pady=(6, 0))
        ttk.Button(bt, text="Add files…", command=self.add_files).pack(side="left")
        ttk.Button(bt, text="Remove selected", command=self.remove_selected).pack(side="left", padx=6)
        ttk.Button(bt, text="Clear", command=self.clear_files).pack(side="left")

        # Output
        of = ttk.LabelFrame(self, text="2. Output", padding=8)
        of.pack(fill="x", pady=8)
        ttk.Label(of, text="Output format:").grid(row=0, column=0, sticky="w")
        self.fmt = tk.StringVar(value="ICO")
        cb = ttk.Combobox(of, textvariable=self.fmt, values=list(OUTPUT_FORMATS),
                          state="readonly", width=8)
        cb.grid(row=0, column=1, sticky="w", padx=6)
        cb.bind("<<ComboboxSelected>>", lambda e: self._on_format())
        ttk.Label(of, text="Destination folder:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.outdir = tk.StringVar()
        ttk.Entry(of, textvariable=self.outdir).grid(row=1, column=1, columnspan=2,
                                                      sticky="ew", padx=6, pady=(6, 0))
        ttk.Button(of, text="Browse…", command=self.pick_outdir).grid(row=1, column=3, pady=(6, 0))
        ttk.Label(of, text="(empty = next to original)", foreground="gray").grid(
            row=2, column=1, sticky="w", padx=6)
        of.columnconfigure(2, weight=1)

        # Size and resolution (raster formats)
        self.rf = ttk.LabelFrame(self, text="3. Size and resolution", padding=8)
        self.rf.pack(fill="x")
        self.mode = tk.StringVar(value="none")
        ttk.Radiobutton(self.rf, text="Keep original size", variable=self.mode,
                        value="none").grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Radiobutton(self.rf, text="Custom size (px):", variable=self.mode,
                        value="px").grid(row=1, column=0, sticky="w")
        self.w = tk.StringVar()
        self.h = tk.StringVar()
        ttk.Entry(self.rf, textvariable=self.w, width=7).grid(row=1, column=1, padx=(6, 2))
        ttk.Label(self.rf, text="×").grid(row=1, column=2)
        ttk.Entry(self.rf, textvariable=self.h, width=7).grid(row=1, column=3, padx=2)
        self.keep = tk.BooleanVar(value=True)
        ttk.Checkbutton(self.rf, text="Keep aspect ratio", variable=self.keep).grid(
            row=1, column=4, padx=10)
        ttk.Radiobutton(self.rf, text="Scale (%):", variable=self.mode,
                        value="percent").grid(row=2, column=0, sticky="w", pady=(4, 0))
        self.pct = tk.IntVar(value=100)
        ttk.Spinbox(self.rf, from_=1, to=1000, textvariable=self.pct, width=6).grid(
            row=2, column=1, padx=(6, 2), pady=(4, 0))
        ttk.Label(self.rf, text="Resolution (DPI):").grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.dpi = tk.StringVar()
        ttk.Entry(self.rf, textvariable=self.dpi, width=7).grid(row=3, column=1, padx=(6, 2), pady=(8, 0))
        ttk.Label(self.rf, text="(empty = unchanged; e.g. 72, 96, 300)", foreground="gray").grid(
            row=3, column=2, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Label(self.rf, text="JPG/WEBP quality:").grid(row=4, column=0, sticky="w", pady=(4, 0))
        self.quality = tk.IntVar(value=90)
        ttk.Spinbox(self.rf, from_=1, to=100, textvariable=self.quality, width=6).grid(
            row=4, column=1, padx=(6, 2), pady=(4, 0))

        # Icon sizes (ICO)
        self.icof = ttk.LabelFrame(self, text="3. ICO icon sizes (px)", padding=8)
        self.icof.pack(fill="x", pady=(0, 0))
        self.ico_vars = {}
        for i, s in enumerate(ICO_SIZES):
            v = tk.BooleanVar(value=s in ICO_DEFAULT)
            self.ico_vars[s] = v
            ttk.Checkbutton(self.icof, text=f"{s}×{s}", variable=v).grid(row=0, column=i, padx=4)

        # Start + progress
        self.btn = ttk.Button(self, text="Convert", command=self.start)
        self.btn.pack(fill="x", pady=(10, 4))
        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.pack(fill="x")
        self.log = tk.Text(self, height=6, state="disabled", wrap="word")
        self.log.pack(fill="both", expand=True, pady=(6, 0))

    # ---- event handling
    def _on_format(self):
        ico = self.fmt.get() == "ICO"
        # show only the relevant settings panel
        if ico:
            self.rf.pack_forget()
            self.icof.pack(fill="x", before=self.btn)
        else:
            self.icof.pack_forget()
            self.rf.pack(fill="x", before=self.btn)

    def add_files(self):
        paths = filedialog.askopenfilenames(title="Select images", filetypes=INPUT_TYPES)
        for p in paths:
            if p not in self.files:
                self.files.append(p)
                self.listbox.insert("end", p)

    def remove_selected(self):
        for i in reversed(self.listbox.curselection()):
            self.listbox.delete(i)
            del self.files[i]

    def clear_files(self):
        self.listbox.delete(0, "end")
        self.files.clear()

    def pick_outdir(self):
        d = filedialog.askdirectory(title="Destination folder")
        if d:
            self.outdir.set(d)

    def write_log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    @staticmethod
    def _int(value, name, minimum=1, allow_empty=True):
        value = value.strip()
        if not value:
            if allow_empty:
                return None
            raise ValueError(f'The "{name}" field cannot be empty.')
        if not value.isdigit() or int(value) < minimum:
            raise ValueError(f'The "{name}" field must be an integer ≥ {minimum}.')
        return int(value)

    def start(self):
        if self.busy:
            return
        if not self.files:
            messagebox.showwarning("No files", "Add at least one file.")
            return
        try:
            opts = {
                "format": self.fmt.get(),
                "outdir": self.outdir.get().strip(),
                "mode": self.mode.get(),
                "width": self._int(self.w.get(), "Width"),
                "height": self._int(self.h.get(), "Height"),
                "keep_ratio": self.keep.get(),
                "percent": int(self.pct.get()),
                "dpi": self._int(self.dpi.get(), "DPI"),
                "quality": max(1, min(100, int(self.quality.get()))),
                "ico_sizes": sorted(s for s, v in self.ico_vars.items() if v.get()),
            }
        except (ValueError, tk.TclError) as e:
            messagebox.showerror("Invalid input", str(e))
            return
        if opts["format"] == "ICO" and not opts["ico_sizes"]:
            messagebox.showerror("Invalid input", "Select at least one icon size.")
            return
        if opts["mode"] == "px" and not (opts["width"] or opts["height"]):
            messagebox.showerror("Invalid input", "Enter width and/or height.")
            return
        if opts["outdir"] and not os.path.isdir(opts["outdir"]):
            messagebox.showerror("Invalid input", "Destination folder does not exist.")
            return

        self.busy = True
        self.btn.configure(state="disabled")
        self.progress.configure(maximum=len(self.files), value=0)
        threading.Thread(target=self._worker, args=(list(self.files), opts), daemon=True).start()

    def _worker(self, files, opts):
        ok = 0
        for src in files:
            try:
                out = convert_one(src, opts)
                ok += 1
                self.q.put(("log", f"OK: {os.path.basename(src)} → {out}"))
            except Exception as e:  # noqa: BLE001
                self.q.put(("log", f"ERROR: {os.path.basename(src)} — {e}"))
            self.q.put(("step", None))
        self.q.put(("done", (ok, len(files))))

    def _poll(self):
        try:
            while True:
                kind, data = self.q.get_nowait()
                if kind == "log":
                    self.write_log(data)
                elif kind == "step":
                    self.progress.step(1)
                elif kind == "done":
                    ok, total = data
                    self.write_log(f"Finished: {ok}/{total} files.")
                    self.busy = False
                    self.btn.configure(state="normal")
        except queue.Empty:
            pass
        self.after(100, self._poll)


def main():
    try:  # sharp fonts on HiDPI displays
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        pass
    root = tk.Tk()
    root.title("Image ⇄ ICO Converter")
    root.geometry("620x700")
    root.minsize(560, 620)
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()