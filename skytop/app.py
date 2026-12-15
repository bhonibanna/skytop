"""Minimal local desktop UI. No automatic execution."""
import os
import queue
import threading
import tkinter as tk
from tkinter import messagebox
from .core import Session
from . import desktop, model

def main():
    desktop.setup()
    root = tk.Tk()
    root.title("Skytop | Experimental")
    root.geometry("610x450")
    session = Session()
    events = queue.Queue()
    base = tk.StringVar(value="http://127.0.0.1:11434/v1")
    name = tk.StringVar(value="")
    instruction = tk.StringVar()
    status = tk.StringVar(value="Set a vision model. Start with a disposable Notepad window.")
    for label, var in [("Model endpoint",base),("Vision model",name),("Instruction",instruction)]:
        tk.Label(root,text=label).pack(anchor="w",padx=12)
        tk.Entry(root,textvariable=var).pack(fill="x",padx=12,pady=4)
    output = tk.Text(root,height=8,wrap="word")
    output.pack(fill="both",expand=True,padx=12,pady=8)
    tk.Label(root,textvariable=status,wraplength=570).pack()
    generation = session.generation
    def stop():
        nonlocal generation
        generation = session.stop()
        approve.config(state="disabled")
        status.set("Stopped. No pending action.")
    def ask():
        nonlocal generation
        stop()
        g = generation
        endpoint, model_name, prompt = base.get().strip(),name.get().strip(),instruction.get().strip()
        try:
            model.endpoint_url(endpoint)
            if not model_name or not prompt: raise ValueError("Model and instruction required")
        except ValueError as e:
            status.set(str(e)); return
        if not messagebox.askyesno("Screen sharing",f"Send a screenshot of the next foreground window to {endpoint}? Close sensitive windows. After OK, select your target in 3 seconds."):
            return
        root.iconify()
        def worker():
            try:
                import time
                time.sleep(3)
                if g != session.generation: return
                ctx = desktop.capture()
                if g != session.generation: return
                reply, action = model.ask(endpoint,model_name,os.getenv("SKYTOP_API_KEY",""),prompt,ctx.png,ctx.width,ctx.height)
                events.put(("plan",g,reply,action,ctx))
            except Exception as e:
                events.put(("error",g,type(e).__name__))
        threading.Thread(target=worker,daemon=True).start()
    def run_action():
        p = session.consume(generation)
        approve.config(state="disabled")
        if not p:
            status.set("Approval expired. Ask again."); return
        action, ctx = p
        g = generation
        root.iconify()
        def worker():
            try:
                import time
                time.sleep(3)
                desktop.execute(action,ctx,lambda:g != session.generation)
                events.put(("done",g,"Action attempted. Verify the result."))
            except Exception as e:
                events.put(("done",g,str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def speak():
        reply = output.get("1.0","end").strip()
        def worker():
            import pythoncom
            pythoncom.CoInitialize()
            try:
                import win32com.client
                win32com.client.Dispatch("SAPI.SpVoice").Speak(reply)
            except Exception:
                events.put(("done",generation,"Speech unavailable"))
            finally:
                pythoncom.CoUninitialize()
        threading.Thread(target=worker,daemon=True).start()
    def voice():
        # Windows voice typing is user-operated and does not submit automatically.
        status.set("Focus Instruction and press Win+H to dictate; review before Ask.")
    def poll():
        try:
            while True:
                event = events.get_nowait()
                kind,g,*args = event
                if g != generation: continue
                root.deiconify()
                if kind=="plan":
                    reply,action,ctx=args
                    output.delete("1.0","end")
                    output.insert("end",reply + ("\n\nProposed: "+repr(action) if action else ""))
                    if action and session.propose(g,action,ctx):
                        approve.config(state="normal")
                        status.set("Review exact action. Approve within 30s; return to target in 3s.")
                    else: status.set("No action proposed.")
                else: status.set(str(args[0]))
        except queue.Empty: pass
        root.after(100,poll)
    bar=tk.Frame(root); bar.pack(pady=6)
    tk.Button(bar,text="Ask",command=ask).pack(side="left")
    approve=tk.Button(bar,text="Approve one action",command=run_action,state="disabled"); approve.pack(side="left")
    tk.Button(bar,text="Stop",command=stop).pack(side="left")
    tk.Button(bar,text="Voice typing",command=voice).pack(side="left")
    tk.Button(bar,text="Read reply",command=speak).pack(side="left")
    # Global emergency hotkey is polled on the UI thread.
    import ctypes
    user32=ctypes.windll.user32
    if not user32.RegisterHotKey(None,1,0x4003,0x1B):
        messagebox.showerror("Safety","Cannot register Ctrl+Alt+Esc. Exiting."); root.destroy(); return
    def hotkey():
        from ctypes import wintypes
        msg=wintypes.MSG()
        if user32.PeekMessageW(ctypes.byref(msg),None,0x0312,0x0312,1):
            stop(); root.deiconify()
        root.after(40,hotkey)
    root.protocol("WM_DELETE_WINDOW",lambda:(stop(),user32.UnregisterHotKey(None,1),root.destroy()))
    root.after(40,hotkey); root.after(100,poll); root.mainloop()

if __name__=="__main__":
    main()
