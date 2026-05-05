"""tkinter GUI for the Boolean Algebra Question Generator."""
from __future__ import annotations

import json
import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# Ensure project root is on the path when run directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from output.pdf_builder import build_paper


# ── constants ─────────────────────────────────────────────────────────────────

_SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'settings.json')

TOPICS = [
    ('truth_tables',    'Truth Tables'),
    ('boolean_algebra', 'Boolean Algebra'),
    ('karnaugh_maps',   'Karnaugh Maps'),
    ('logic_gates',     'Logic Gates'),
    ('flip_flops',      'D-Type Flip-Flops'),
]

DIFFICULTIES = ['easy', 'medium', 'hard']

_PAD = dict(padx=6, pady=4)


# ── main window ───────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Boolean Algebra Question Generator")
        self.resizable(False, False)
        self._build_ui()
        self._load_settings()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self):
        # Spinbox variables: {topic_key: {diff: IntVar}}
        self._counts: dict[str, dict[str, tk.IntVar]] = {}

        main = ttk.Frame(self, padding=12)
        main.grid(row=0, column=0, sticky='nsew')

        # ── topic/difficulty grid ─────────────────────────────────────────────
        grid = ttk.LabelFrame(main, text="Questions per difficulty", padding=8)
        grid.grid(row=0, column=0, columnspan=2, sticky='ew', **_PAD)

        # Header row
        for col, diff in enumerate(DIFFICULTIES, start=1):
            ttk.Label(grid, text=diff.capitalize(), anchor='center',
                      width=8).grid(row=0, column=col, **_PAD)

        for row_idx, (topic_key, topic_label) in enumerate(TOPICS, start=1):
            ttk.Label(grid, text=topic_label, anchor='w',
                      width=18).grid(row=row_idx, column=0, sticky='w', **_PAD)
            self._counts[topic_key] = {}
            for col, diff in enumerate(DIFFICULTIES, start=1):
                var = tk.IntVar(value=0)
                self._counts[topic_key][diff] = var
                sb = ttk.Spinbox(grid, from_=0, to=20, width=5,
                                 textvariable=var)
                sb.grid(row=row_idx, column=col, **_PAD)

        # ── seed + output ─────────────────────────────────────────────────────
        opts = ttk.Frame(main, padding=4)
        opts.grid(row=1, column=0, columnspan=2, sticky='ew', **_PAD)

        ttk.Label(opts, text="Seed:").grid(row=0, column=0, sticky='e', **_PAD)
        self._seed_var = tk.IntVar(value=42)
        ttk.Spinbox(opts, from_=0, to=99999, width=8,
                    textvariable=self._seed_var).grid(row=0, column=1, sticky='w', **_PAD)

        ttk.Label(opts, text="Output folder:").grid(row=1, column=0, sticky='e', **_PAD)
        self._out_var = tk.StringVar(value=os.path.expanduser("~\\Desktop"))
        ttk.Entry(opts, textvariable=self._out_var,
                  width=32).grid(row=1, column=1, sticky='ew', **_PAD)
        ttk.Button(opts, text="Browse…",
                   command=self._browse).grid(row=1, column=2, **_PAD)

        # ── generate button + status ──────────────────────────────────────────
        btn_frame = ttk.Frame(main, padding=4)
        btn_frame.grid(row=2, column=0, columnspan=2, sticky='ew', **_PAD)

        self._gen_btn = ttk.Button(btn_frame, text="Generate PDFs",
                                   command=self._on_generate)
        self._gen_btn.grid(row=0, column=0, **_PAD)

        self._status_var = tk.StringVar(value="Ready")
        self._status_lbl = ttk.Label(btn_frame, textvariable=self._status_var,
                                     foreground='grey')
        self._status_lbl.grid(row=0, column=1, sticky='w', **_PAD)

        self._progress = ttk.Progressbar(main, mode='indeterminate', length=200)
        self._progress.grid(row=3, column=0, columnspan=2, sticky='ew', **_PAD)

    # ── settings persistence ──────────────────────────────────────────────────

    def _load_settings(self):
        try:
            with open(_SETTINGS_PATH, 'r', encoding='utf-8') as f:
                s = json.load(f)
            for topic_key, diff_vars in self._counts.items():
                for diff, var in diff_vars.items():
                    var.set(s.get('counts', {}).get(topic_key, {}).get(diff, 0))
            if 'seed' in s:
                self._seed_var.set(s['seed'])
            if 'output_folder' in s:
                self._out_var.set(s['output_folder'])
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            pass  # first run or corrupt file — use defaults

    def _save_settings(self):
        s = {
            'counts': {
                topic_key: {diff: var.get() for diff, var in diff_vars.items()}
                for topic_key, diff_vars in self._counts.items()
            },
            'seed': self._seed_var.get(),
            'output_folder': self._out_var.get(),
        }
        try:
            with open(_SETTINGS_PATH, 'w', encoding='utf-8') as f:
                json.dump(s, f, indent=2)
        except OSError:
            pass

    def _on_close(self):
        self._save_settings()
        self.destroy()

    # ── actions ───────────────────────────────────────────────────────────────

    def _browse(self):
        folder = filedialog.askdirectory(title="Select output folder",
                                         initialdir=self._out_var.get())
        if folder:
            self._out_var.set(folder)

    def _on_generate(self):
        config = {
            topic_key: {diff: var.get() for diff, var in diff_vars.items()}
            for topic_key, diff_vars in self._counts.items()
        }
        total = sum(n for dv in config.values() for n in dv.values())
        if total == 0:
            messagebox.showwarning("Nothing to generate",
                                   "Set at least one question count above zero.")
            return

        seed = self._seed_var.get()
        out_dir = self._out_var.get()
        if not os.path.isdir(out_dir):
            messagebox.showerror("Invalid folder",
                                  f"Output folder does not exist:\n{out_dir}")
            return

        q_path = os.path.join(out_dir, "questions.pdf")
        a_path = os.path.join(out_dir, "answers.pdf")

        self._gen_btn.configure(state='disabled')
        self._progress.start(12)
        self._status_var.set("Generating…")

        def _worker():
            try:
                build_paper(config, q_path, a_path, seed=seed)
                self.after(0, self._on_done, q_path, a_path)
            except PermissionError as exc:
                fname = os.path.basename(exc.filename) if exc.filename else "the output file"
                msg = (
                    f"Could not write '{fname}' — it is open in another program "
                    f"(e.g. a PDF viewer).\n\nClose the file and try again."
                )
                self.after(0, self._on_error, msg)
            except Exception as exc:
                self.after(0, self._on_error, str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_done(self, q_path: str, a_path: str):
        self._progress.stop()
        self._gen_btn.configure(state='normal')
        self._status_var.set("Done!")
        messagebox.showinfo(
            "PDFs generated",
            f"Questions: {q_path}\nAnswers:   {a_path}",
        )

    def _on_error(self, msg: str):
        self._progress.stop()
        self._gen_btn.configure(state='normal')
        self._status_var.set("Error — see message")
        messagebox.showerror("Generation failed", msg)


# ── entry point ───────────────────────────────────────────────────────────────

def main():
    app = App()
    app.mainloop()


if __name__ == '__main__':
    main()
