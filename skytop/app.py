"""Windows assistant. Tk owns presentation. Workers never touch widgets."""
import ctypes
from ctypes import wintypes
import os
import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox

from .core import Session
from . import desktop, model


def emergency(session, events, ready):
    user = ctypes.windll.user32
    if not user.RegisterHotKey(None, 1, 0x4003, 0x1B):
        ready.put(False)
        return
    ready.put(True)
    msg = wintypes.MSG()
    while user.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == 0x312:
            events.put(("stop", session.stop(), None))


def main():
    desktop.setup()
    root = tk.Tk()
    root.title("Skytop • Notepad sandbox")
    root.geometry("560x530")
    session = Session()
    events = queue.Queue()
    ready = queue.Queue()
    threading.Thread(target=emergency, args=(session, events, ready), daemon=True).start()
    if not ready.get(timeout=3):
        messagebox.showerror("Safety", "Ctrl+Alt+Esc unavailable")
        root.destroy()
        return

    status = tk.StringVar(value="Use a disposable Notepad document only.")
    bar = tk.Frame(root)
    bar.pack(fill="x", padx=8, pady=6)
    panel = tk.Frame(root)
    panel.pack(fill="both", expand=True, padx=12)
    base = tk.StringVar(value="http://127.0.0.1:11434/v1")
    name = tk.StringVar()
    instruction = tk.StringVar()
    for label, var in [("Endpoint", base), ("Vision model", name), ("Instruction", instruction)]:
        tk.Label(panel, text=label).pack(anchor="w")
        entry = tk.Entry(panel, textvariable=var)
        entry.pack(fill="x", pady=4)
    controls = tk.Frame(panel)
    controls.pack(fill="x", pady=6)
    output = tk.Text(panel, wrap="word", state="disabled")
    output.pack(fill="both", expand=True, pady=8)
    pending = None

    def display(text):
        output.config(state="normal")
        output.delete("1.0", "end")
        output.insert("end", text)
        output.config(state="disabled")

    def compact(active):
        if active:
            panel.pack_forget()
            root.geometry("460x82")
        else:
            panel.pack(fill="both", expand=True, padx=12)
            root.geometry("560x530")
        root.attributes("-topmost", active)
        root.deiconify()

    def stop():
        nonlocal pending
        session.stop()
        pending = None
        approve.config(state="disabled")
        compact(False)
        status.set("Stopped. Pending permission cleared.")

    def launch(g, job):
        compact(True)
        status.set("Focus the Notepad editor within 3 seconds. Keep the mouse still.")
        def worker():
            try:
                time.sleep(3)
                if session.generation == g:
                    job()
            except Exception as exc:
                events.put(("done", g, "Stopped. Check focus, editor and connection. " + type(exc).__name__))
        threading.Thread(target=worker, daemon=True).start()

    def ask():
        stop()
        g = session.generation
        endpoint, selected, prompt = (v.get().strip() for v in (base, name, instruction))
        try:
            model.endpoint_url(endpoint)
            if not selected or not prompt:
                raise ValueError("Enter a model and instruction.")
        except ValueError as exc:
            status.set(str(exc))
            return
        if not messagebox.askyesno("Share Notepad", f"Send one whole Notepad window and instruction to {endpoint} using {selected}? Include only disposable data."):
            return

        def observe():
            target = desktop.identify()
            ctx = desktop.capture(target)
            if session.generation != g or desktop.identify() != target:
                return events.put(("done", g, "Focus changed"))
            key = os.getenv("SKYTOP_API_KEY", "") if endpoint == os.getenv("SKYTOP_API_BASE") else ""
            reply, action = model.ask(endpoint, selected, key, prompt, ctx.png, ctx.width, ctx.height)
            events.put(("plan", g, (reply, action, ctx)))
        launch(g, observe)

    def run_action():
        nonlocal pending
        g = session.generation
        if pending is None:
            return
        action, ctx = pending
        if not messagebox.askyesno("Confirm one Notepad edit", f"Window {ctx.target.hwnd}\n{action!r}\nThis may replace selected text. Allow once?", default="no"):
            stop()
            return
        if not session.consume(g):
            stop()
            status.set("Permission expired. Ask again.")
            return
        pending = None
        approve.config(state="disabled")
        def act():
            changed = desktop.execute(action, ctx, lambda: session.generation != g)
            events.put(("done", g, "Pixels changed. Verify manually." if changed else "No visible change. Check manually."))
        launch(g, act)

    def poll():
        nonlocal pending
        while not events.empty():
            kind, g, data = events.get_nowait()
            if g != session.generation:
                continue
            if kind == "stop":
                stop()
                continue
            compact(False)
            if kind == "plan":
                reply, action, ctx = data
                display(reply)
                if action and session.propose(g, action, ctx):
                    pending = action, ctx
                    approve.config(state="normal")
                    status.set("Review one proposed edit within 30 seconds.")
                else:
                    status.set("Read-only answer")
            else:
                status.set(data)
        root.after(50, poll)

    tk.Button(bar, text="STOP  Ctrl+Alt+Esc", command=stop, bg="#a51d36", fg="white").pack(side="left")
    tk.Label(bar, textvariable=status, wraplength=290).pack(side="left")
    tk.Button(controls, text="Ask", command=ask).pack(side="left")
    approve = tk.Button(controls, text="Review edit", command=run_action, state="disabled")
    approve.pack(side="left")
    tk.Button(controls, text="Dictate (Win+H)", command=lambda: entry.focus_set()).pack(side="left")
    root.protocol("WM_DELETE_WINDOW", lambda: (stop(), root.destroy()))
    root.after(50, poll)
    root.mainloop()


if __name__ == "__main__":
    main()
