"""Windows assistant. Tk owns presentation. Workers never touch widgets."""
import ctypes
from ctypes import wintypes
import os
import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from .core import Session
from .guide import Guide
from .transport import Transport
from . import desktop, model, watch, voice, diagnostics, inspect_window, calculator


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
    root.title("Skytop • Windows preview")
    root.configure(bg="#f5f7fb")
    root.option_add("*Font", "{Segoe UI} 10")
    root.option_add("*Label.Background", "#f5f7fb")
    root.option_add("*Frame.Background", "#f5f7fb")
    root.option_add("*Label.Foreground", "#172437")
    scale = max(1, root.winfo_fpixels("1i") / 96)
    width = min(int(640*scale), root.winfo_screenwidth()-40)
    height = min(int(670*scale), root.winfo_screenheight()-80)
    expanded = f"{width}x{height}"
    root.geometry(expanded)
    session = Session()
    events = queue.Queue()
    ready = queue.Queue()
    threading.Thread(target=emergency, args=(session, events, ready), daemon=True).start()
    if not ready.get(timeout=3):
        messagebox.showerror("Safety", "Ctrl+Alt+Esc unavailable")
        root.destroy()
        return

    status = tk.StringVar(value="Use a disposable Notepad document only.")
    activity = tk.StringVar(value="Idle")
    bar = tk.Frame(root)
    bar.pack(fill="x", padx=8, pady=6)
    panel = tk.Frame(root)
    panel.pack(fill="both", expand=True, padx=12)
    tk.Label(panel, text="Skytop", font=("Segoe UI", 17, "bold")).pack(anchor="w")
    tk.Label(panel, text="Notepad assistant   •   Inspect a window   •   Calculator button",
             fg="#425774").pack(anchor="w", pady=(0, 6))
    base = tk.StringVar(value="http://127.0.0.1:11434/v1")
    name = tk.StringVar()
    instruction = tk.StringVar()
    advisor = tk.StringVar()
    for label, var in [("Endpoint", base), ("Vision model", name), ("Optional review model on same endpoint", advisor), ("Instruction", instruction)]:
        tk.Label(panel, text=label).pack(anchor="w")
        entry = ttk.Entry(panel, textvariable=var)
        entry.pack(fill="x", pady=4)
    controls = tk.Frame(panel)
    controls.pack(fill="x", pady=6)
    audio = tk.Frame(panel)
    audio.pack(fill="x")
    preview = tk.Label(panel)
    preview.pack()
    tk.Label(panel, text="Assistant response", fg="#425774").pack(anchor="w")
    output = tk.Text(panel, wrap="word", state="disabled", padx=10, pady=8, relief="flat",
                     background="#ffffff", foreground="#172437", height=5)
    output.pack(fill="both", expand=True, pady=8)
    pending = None
    continuation = None

    def display(text):
        output.config(state="normal")
        output.delete("1.0", "end")
        output.insert("end", text)
        output.config(state="disabled")

    def compact(active):
        if active:
            panel.pack_forget()
            root.geometry(f"{min(width, int(530*scale))}x{int(108*scale)}")
        else:
            panel.pack(fill="both", expand=True, padx=12)
            root.geometry(expanded)
        root.attributes("-topmost", active)
        root.deiconify()

    def stop():
        nonlocal pending, continuation
        session.stop()
        continuation = None
        next_button.config(state="disabled")
        pending = None
        preview.configure(image="")
        preview.image = None
        approve.config(state="disabled")
        compact(False)
        activity.set("Idle")
        status.set("Stopped. Pending permission cleared.")

    def stop_if_hidden(event):
        if event.widget == root and not panel.winfo_manager():
            root.after_idle(stop)

    root.bind("<Unmap>", stop_if_hidden)

    def launch(g, job, probe=desktop.identify, expected=None):
        compact(True)
        activity.set("Waiting")
        status.set("Focus Notepad and pause briefly.")
        def worker():
            try:
                try:
                    focused = desktop.await_focus(probe, lambda: session.generation != g, expected)
                except TimeoutError:
                    events.put(("done", g, "No matching window settled within 8 seconds. Try again."))
                    return
                if session.generation == g:
                    import pythoncom
                    pythoncom.CoInitialize()
                    try:
                        if probe() != focused or session.generation != g:
                            raise InterruptedError()
                        job(focused)
                    finally:
                        from .accessibility import clear_client
                        clear_client()
                        pythoncom.CoUninitialize()
            except Exception as exc:
                events.put(("done", g, "Stopped. Check focus, editor and connection. " + type(exc).__name__))
        threading.Thread(target=worker, daemon=True).start()

    native = tk.BooleanVar()

    def calculator_button():
        stop()
        g = session.generation
        try:
            key = calculator.parse(instruction.get())
        except ValueError as exc:
            status.set(str(exc))
            return
        if not messagebox.askokcancel("Local Calculator command",
                f"Focus Microsoft Calculator and pause briefly to locate {key}. "
                "No image or network request. Confirm separately before pressing.", default="cancel"):
            return

        def inspect_button(focused):
            proposal, _ = calculator.resolve(key)
            if proposal.target == focused:
                events.put(("calculator", g, proposal))
            else:
                raise InterruptedError()
        launch(g, inspect_button, calculator.target_window)
        status.set("Focus Calculator and pause briefly.")

    def confirm_button(g, proposal):
        compact(False)
        activity.set("Review")
        if not session.propose(g, proposal.key, proposal):
            return
        if not messagebox.askyesno("Press one Calculator button",
                f"Press {proposal.key!r} once in Microsoft Calculator?\n"
                f"Expression: {proposal.expression or '(empty)'}\nCurrent display: {proposal.display}\n"
                "Return to the same Calculator and pause briefly after confirming.",
                default="no"):
            stop()
            return
        if session.consume(g) != (proposal.key, proposal):
            stop()
            status.set("Calculator approval expired.")
            return

        def press(focused):
            events.put(("activity", g, "Calculator"))
            changed = calculator.execute(proposal, lambda: session.generation != g)
            events.put(("done", g, "Display changed. Verify the result." if changed else
                        "Display unchanged. Check Calculator before continuing."))
        launch(g, press, calculator.target_window, proposal.target)
        status.set("Refocus Calculator and pause briefly. Pause input.")

    def inspect_once():
        stop()
        g = session.generation
        endpoint, selected, prompt = (v.get().strip() for v in (base, name, instruction))
        protocol = native.get()
        try:
            model.endpoint_url(endpoint)
            if not selected or not prompt:
                raise ValueError()
        except ValueError:
            status.set("Enter an endpoint, model and instruction.")
            return
        if not messagebox.askokcancel("Local preview",
                "Focus Paint or Calculator and pause briefly. The client area will be captured "
                "locally. You can review it before sharing. Requires native capture.", default="cancel"):
            return
        limit = (max(100, min(1000, root.winfo_screenwidth()-120)),
                 max(100, min(650, root.winfo_screenheight()-320)))

        def snapshot(focused):
            events.put(("activity", g, "Local capture"))
            frame = inspect_window.capture(limit, lambda: session.generation != g, expected=focused)
            events.put(("snapshot", g, (frame, endpoint, selected, prompt, protocol)))
        launch(g, snapshot, inspect_window.identify)
        status.set("Focus Paint or Calculator and pause briefly.")

    def inspect_preview(g, data):
        import io
        from PIL import Image, ImageTk
        frame, endpoint, selected, prompt, protocol = data
        dialog = tk.Toplevel(root)
        dialog.title("Local preview • " + frame.app)
        dialog.transient(root)
        with Image.open(io.BytesIO(frame.png)) as image:
            dialog.photo = ImageTk.PhotoImage(image)
        tk.Label(dialog, text=f"Send only this image and the instruction to {endpoint} "
                 f"using {selected}?", wraplength=500).pack(pady=6)
        tk.Label(dialog, text=prompt, wraplength=500, height=2).pack()
        tk.Label(dialog, image=dialog.photo).pack()

        def dismiss():
            dialog.destroy()
            stop()

        def send():
            dialog.destroy()
            if g != session.generation:
                return
            activity.set("Sharing")
            status.set("Reading approved image…")
            display("")
            def worker():
                try:
                    key = os.getenv("SKYTOP_API_KEY", "") if endpoint == os.getenv("SKYTOP_API_BASE") else ""
                    answer = inspect_window.describe(frame, (endpoint, selected, key, prompt), protocol,
                             lambda: session.generation != g,
                             lambda text, _: events.put(("excerpt", g, text)))
                    events.put(("answer", g, answer))
                except Exception:
                    events.put(("done", g, "Inspection failed. No action available."))
            threading.Thread(target=worker, daemon=True).start()

        def expire():
            if session.generation != g:
                dialog.destroy()
            else:
                dialog.after(100, expire)
        dialog.protocol("WM_DELETE_WINDOW", dismiss)
        dialog.bind("<Escape>", lambda _: dismiss())
        tk.Button(dialog, text="Discard", command=dismiss).pack(side="left", padx=10, pady=8)
        tk.Button(dialog, text="Share once • read only", command=send).pack(side="right", padx=10)
        dialog.grab_set()
        dialog.after(30000, dismiss)
        expire()

    def check_provider():
        stop()
        g = session.generation
        endpoint, selected = base.get().strip(), name.get().strip()
        protocol = native.get()
        try:
            model.endpoint_url(endpoint)
        except ValueError:
            status.set("Enter a valid endpoint.")
            return
        if not selected:
            status.set("Enter a vision model.")
            return
        if not messagebox.askyesno("Test provider", f"Send two synthetic color-card requests to "
                                   f"{endpoint} using {selected}? Usage charges may apply. "
                                   "No screen capture or microphone.", default="no"):
            return
        activity.set("Test image")
        status.set("Testing provider with a synthetic image…")
        def worker():
            try:
                key = os.getenv("SKYTOP_API_KEY", "") if endpoint == os.getenv("SKYTOP_API_BASE") else ""
                report = diagnostics.check(endpoint, selected, key, protocol, lambda: session.generation != g)
            except Exception as exc:
                report = "Provider check failed. " + type(exc).__name__
            events.put(("done", g, report))
        threading.Thread(target=worker, daemon=True).start()

    def ask(live=False, previous=None):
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
        protocol = native.get()
        reviewer = "" if live else advisor.get().strip()
        settings = (endpoint, selected, prompt, protocol, reviewer)
        if previous and previous.settings != settings:
            status.set("Settings changed. Start a fresh request.")
            return
        if reviewer and reviewer == selected:
            status.set("Choose a distinct review model or clear it.")
            return
        review_notice = (f" Additional text-only check by {reviewer} includes the instruction and proposed edit."
                         if reviewer else "")
        scope = "up to 12 changed editor images over 60 seconds" if live else "one editor image"
        verification = ("Have you verified that the last edit was correct? Continue with the "
                        "same goal and completed edit kinds. " if previous else "")
        if not messagebox.askyesno("Share Notepad", f"{verification}Send {scope} and instruction to {endpoint} using {selected}?{review_notice} The first stable Notepad editor you focus within 8 seconds will be shared. Use disposable data.", default="no"):
            return

        def observe(target):
            events.put(("activity", g, "Watch on" if live else "Sharing"))
            key = os.getenv("SKYTOP_API_KEY", "") if endpoint == os.getenv("SKYTOP_API_BASE") else ""

            def valid():
                return session.generation == g and desktop.identify() == target

            guide = previous or Guide(target, settings)
            if not guide.matches(target, settings):
                events.put(("done", g, "Window changed or limit reached. Start again."))
                return
            config = endpoint, selected, key, guide.instruction()
            with Transport() as transport:
                if live:
                    events.put(("tick", g, "Watching Notepad • 60 seconds maximum"))

                    def partial(text, first):
                        events.put(("tick", g, f"AI • {first:.0f} ms to first text • " + text[:80]))

                    def describe(frame, cancelled):
                        return transport.query(config, frame, protocol, cancelled, partial)

                    cache = watch.FrameCache()
                    count = watch.monitor(lambda: desktop.capture(target, cache=cache), describe,
                                          lambda n, text: events.put(("scene", g, (n, text))), valid,
                                          activity=desktop.last_input, stopped=lambda: g != session.generation)
                    events.put(("done", g, f"Watch ended after {count} requests."))
                else:
                    ctx = desktop.capture(target)
                    reply, action = transport.query(config, ctx, protocol, lambda: not valid())
                    if action and not guide.permits(action):
                        events.put(("done", g, "Repeated edit blocked. Verify the document manually."))
                        return
                    if action and action.kind == "type" and ctx.insertion is None:
                        events.put(("done", g, "Clear the selection, place the caret and ask again."))
                        return
                    if action and reviewer:
                        events.put(("tick", g, "Checking proposed edit with review model…"))
                        allowed = transport.query((endpoint, reviewer, key, prompt), None,
                                                  protocol, lambda: not valid(),
                                                  proposal=action, timeout=10)
                        if allowed is not True:
                            events.put(("done", g, "Review model declined. No edit available."))
                            return
                    events.put(("plan", g, (reply, action, ctx, guide)))
        display("")
        launch(g, observe, expected=previous.target if previous else None)

    def run_action():
        nonlocal pending
        g = session.generation
        if pending is None:
            return
        action, ctx, guide = pending
        settings = (base.get().strip(), name.get().strip(), instruction.get().strip(),
                    native.get(), advisor.get().strip())
        if settings != guide.settings:
            stop()
            status.set("Instruction or provider changed. Ask again.")
            return
        detail = (f"Insert exactly {len(action.text)} characters at editor offset {ctx.insertion}:\n{action.text!r}"
                  if action.kind == "type" else
                  f"Click editor pixel ({action.x}, {action.y}) shown in the preview.")
        if not messagebox.askyesno("Confirm one Notepad edit", f"Notepad window {ctx.target.hwnd}\n{detail}\nPlace the caret without selecting text. Allow once on refocus?", default="no"):
            stop()
            return
        if session.consume(g) != (action, ctx):
            stop()
            status.set("Permission expired. Ask again.")
            return
        pending = None
        preview.configure(image="")
        preview.image = None
        approve.config(state="disabled")
        def act(focused):
            events.put(("activity", g, "Editing"))
            changed = desktop.execute(action, ctx, lambda: session.generation != g)
            events.put(("acted", g, (changed, guide.advance(action, changed))))
        launch(g, act, expected=ctx.target)

    def show_point(ctx, action):
        import io
        from PIL import Image, ImageDraw, ImageTk
        with Image.open(io.BytesIO(ctx.png)) as image:
            x, y = action.x, action.y
            crop = image.crop((x-160, y-54, x+160, y+54))
        draw = ImageDraw.Draw(crop)
        for radius, color in [(13, "white"), (10, "#ef234b")]:
            draw.ellipse((160-radius, 54-radius, 160+radius, 54+radius), outline=color, width=3)
        preview.image = ImageTk.PhotoImage(crop)
        preview.configure(image=preview.image)

    def sound(listen, duplex=False):
        stop()
        g = session.generation
        text = None if listen else output.get("1.0", "end").strip()
        if text == "":
            status.set("Ask for an answer first.")
            return
        if duplex and not messagebox.askokcancel(
                "Microphone during playback",
                "Use headphones. Enable Windows speech recognition while reading for up to "
                "60 seconds? Speaking interrupts playback and fills Instruction for review.",
                default="cancel"):
            return
        activity.set("Mic on" if listen or duplex else "Reading")
        status.set("Mic on • Speak to interrupt" if duplex else
                   "Mic on • Listening for one phrase…" if listen else "Speaking…")
        def worker():
            try:
                def partial(words):
                    events.put(("tick", g, "Mic on • " + words[:70]))
                result = voice.turn(text, lambda: session.generation != g, duplex, partial)
                if (listen or duplex) and result:
                    events.put(("dictation", g, result))
                else:
                    events.put(("done", g, "No phrase recognized" if listen else "Speech finished"))
            except Exception:
                events.put(("done", g, "SAPI unavailable. Use Win+H in Instruction."))
        threading.Thread(target=worker, daemon=True).start()

    def expire(g, proposal):
        if session.generation == g and pending is proposal:
            stop()
            status.set("Edit permission expired. Ask again.")

    def poll():
        nonlocal pending, continuation
        while not events.empty():
            kind, g, data = events.get_nowait()
            if g != session.generation:
                continue
            if kind == "activity":
                activity.set(data)
                continue
            if kind not in ("tick", "scene", "excerpt"):
                activity.set("Idle")
            if kind == "calculator":
                confirm_button(g, data)
                continue
            if kind == "snapshot":
                activity.set("Preview")
                compact(False)
                inspect_preview(g, data)
                continue
            if kind in ("excerpt", "answer"):
                display(data)
                if kind == "answer":
                    status.set("Read-only answer. No edit available.")
                continue
            if kind == "dictation":
                instruction.set(data)
                status.set("Review transcription before Ask.")
                continue
            if kind == "tick":
                status.set(data)
                continue
            if kind == "scene":
                n, text = data
                display(text)
                status.set(f"Watch {n}/12 • " + text[:90])
                continue
            if kind == "stop":
                stop()
                continue
            compact(False)
            if kind == "acted":
                changed, continuation = data
                if continuation:
                    next_button.config(state="normal")
                    status.set("Verify the edit. Continue only if another step is needed.")
                else:
                    status.set("Step limit reached." if changed else "No change detected. Check manually.")
            elif kind == "plan":
                reply, action, ctx, guide = data
                display(reply)
                if action and session.propose(g, action, ctx):
                    if action.kind == "click":
                        show_point(ctx, action)
                    pending = action, ctx, guide
                    root.after(30000, expire, g, pending)
                    approve.config(state="normal")
                    activity.set("Review")
                    status.set("Review one proposed edit within 30 seconds.")
                else:
                    status.set("Read-only answer")
            else:
                status.set(data)
        root.after(50, poll)

    tk.Button(bar, text="STOP  Ctrl+Alt+Esc", command=stop, bg="#a51d36", fg="white",
              relief="flat", padx=10, pady=7, takefocus=True).pack(side="left", padx=(0, 10))
    tk.Label(bar, textvariable=activity, background="#183d53", foreground="white",
             padx=8, pady=7).pack(side="left", padx=(0, 8))
    tk.Label(bar, textvariable=status, wraplength=int(220*scale), anchor="w",
             justify="left").pack(side="left", fill="x", expand=True)
    ttk.Button(controls, text="Inspect", command=inspect_once).pack(side="left")
    ttk.Button(controls, text="Test model", command=check_provider).pack(side="left")
    ttk.Button(controls, width=6, text="Ask", command=ask).pack(side="left")
    ttk.Button(controls, width=7, text="Watch", command=lambda: ask(True)).pack(side="left")
    def protocol_changed():
        base.set("http://127.0.0.1:11434" + ("" if native.get() else "/v1"))
    ttk.Checkbutton(controls, text="Native Ollama", variable=native,
                   command=protocol_changed).pack(side="left")
    approve = ttk.Button(controls, width=12, text="Review edit", command=run_action, state="disabled")
    approve.pack(side="right")
    ttk.Button(audio, text="Listen 12s", command=lambda: sound(True)).pack(side="left")
    ttk.Button(audio, text="Read answer", command=lambda: sound(False)).pack(side="left")
    ttk.Button(audio, text="Read + listen", command=lambda: sound(False, True)).pack(side="left")
    ttk.Button(audio, text="Calculator", command=calculator_button).pack(side="left")
    next_button = ttk.Button(audio, text="Verify & continue", state="disabled",
                             command=lambda: ask(previous=continuation))
    next_button.pack(side="right")
    root.bind("<Escape>", lambda _: stop())
    entry.bind("<Control-Return>", lambda _: ask() if panel.winfo_manager() else None)
    entry.focus_set()
    root.protocol("WM_DELETE_WINDOW", lambda: (stop(), root.destroy()))
    root.after(50, poll)
    root.mainloop()


if __name__ == "__main__":
    main()
