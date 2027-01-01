import queue
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, simpledialog, ttk

from run_zero import ADB_MISSING, Cancelled, resolve_adb, run
from zero_queue import (
    ASSETS, FIGHT_STAGES, INTERFACE, PINNED, ROOT, TASK_NAMES, Task, cases, compile_rows,
    load_profiles, move_row, normalize, save_profiles, select_rows,
)


SETTINGS = ROOT / "config" / "queues.json"
INFO = {t["entry"]: t.get("description", "启动或唤醒游戏，确认回到主页。") for t in INTERFACE["task"]}
BLUE = "#126c74"
INK = "#1d3445"
MUTED = "#586f80"
PAPER = "#ffffff"
BG = "#edf2f5"
FONT = "Microsoft YaHei UI"


def configure_style(window):
    style = ttk.Style(window)
    style.theme_use("clam")
    window.option_add("*Font", (FONT, 10))
    window.configure(bg=BG)
    style.configure(".", font=(FONT, 10), background=PAPER, foreground=INK)
    style.configure("TButton", padding=(9, 5), background="#eef3f6", borderwidth=0)
    style.map("TButton", background=[("active", "#d7e7ea")], foreground=[("disabled", "#8fa3ae")])
    style.configure("Go.TButton", background=BLUE, foreground=PAPER, padding=(18, 8))
    style.map("Go.TButton", background=[("disabled", "#c8d6dc"), ("active", "#0f5963")],
              foreground=[("disabled", "#607884")])
    style.configure("TCheckbutton", background=PAPER, indicatorcolor=PAPER)
    style.map("TCheckbutton", background=[("active", PAPER)])
    style.configure("TCombobox", padding=4, arrowsize=13)
    style.configure("TEntry", padding=5)
    style.configure("TSpinbox", padding=4)
    style.configure("Treeview", rowheight=40, fieldbackground=PAPER, borderwidth=0)
    style.configure("Treeview.Heading", background="#edf3f6", foreground=MUTED, padding=(4, 6),
                    font=(FONT, 9), relief="flat")
    style.map("Treeview", background=[("selected", "#dff1ef")], foreground=[("selected", "#064f59")])
    style.configure("Horizontal.TProgressbar", background=BLUE, troughcolor=BG, borderwidth=0)


class ZeroWindow:
    def __init__(self, window, path=SETTINGS):
        self.window = window
        self.path = path
        serial, self.active, self.profiles = load_profiles(path)
        self.serial = tk.StringVar(value=serial)
        self.profile = tk.StringVar(value=self.active)
        self.recover = tk.BooleanVar()
        self.messages = queue.SimpleQueue()
        self.stop = None
        self.closing = False
        self.loading = False
        self.drag = None
        self.current = None
        self.states = {}
        self.inputs = []
        self.buttons = {}
        window.title(f"{INTERFACE['name']} · 任务队列")
        icon = tk.PhotoImage(master=window, file=str(ASSETS / INTERFACE["icon"]))
        window.iconphoto(True, icon)
        self.logo = icon.subsample(8)
        configure_style(window)
        window.minsize(950, 650)
        window.geometry("1010x720")
        window.protocol("WM_DELETE_WINDOW", self.close)
        head = tk.Frame(window, bg=INK, padx=19, pady=12)
        head.pack(fill="x")
        tk.Label(head, image=self.logo, bg=INK).pack(side="left", padx=(0, 9))
        tk.Label(head, text=INTERFACE["name"], font=("Segoe UI", 16, "bold"), fg=PAPER, bg=INK).pack(side="left")
        tk.Label(head, text="赤潮 · 零纪元", fg="#acccd5", bg=INK).pack(side="left", padx=15)
        address = ttk.Entry(head, textvariable=self.serial, width=20)
        address.pack(side="right")
        self.inputs.append(address)
        tk.Label(head, text="MuMu 地址", fg=PAPER, bg=INK).pack(side="right", padx=10)

        body = tk.Frame(window, bg=BG, padx=14, pady=12)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        left = ttk.Frame(body, padding=14)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        right = ttk.Frame(body, padding=16, width=325)
        right.grid(row=0, column=1, sticky="nsew")
        right.pack_propagate(False)
        self.queue_panel(left)
        self.settings_panel(right)
        self.output_panel(body)
        self.refresh_rows(0)
        self.log("勾选后执行。拖动任务行调整顺序，启动在最前，领奖在最后。")

    @property
    def rows(self):
        return self.profiles[self.active]

    def button(self, parent, text, fn, side="left", style="TButton"):
        widget = ttk.Button(parent, text=text, width=0, command=fn, style=style)
        widget.pack(side=side, padx=3)
        self.buttons[text] = widget
        return widget

    def queue_panel(self, parent):
        bar = ttk.Frame(parent)
        bar.pack(fill="x", pady=(0, 12))
        ttk.Label(bar, text="任务队列", font=(FONT, 13, "bold")).pack(side="left", padx=(0, 15))
        self.profile_box = ttk.Combobox(bar, textvariable=self.profile, width=12, state="readonly")
        self.profile_box.pack(side="left")
        self.profile_box.bind("<<ComboboxSelected>>", lambda _: self.switch(self.profile.get()))
        self.button(bar, "另存方案", self.duplicate_profile)
        self.button(bar, "删除方案", self.delete_profile)
        self.button(bar, "保存", self.save, "right")
        actions = ttk.Frame(parent)
        actions.pack(side="bottom", fill="x", pady=(10, 0))
        self.add_menu = tk.Menu(actions, tearoff=False)
        self.add_button = self.button(actions, "＋ 添加任务", self.show_add)
        self.button(actions, "复制", self.copy)
        self.button(actions, "删除", self.delete)
        self.button(actions, "上移", lambda: self.move(-1))
        self.button(actions, "下移", lambda: self.move(1))
        self.button(actions, "全部取消", self.clear, "right")
        self.tree = ttk.Treeview(parent, columns=("title", "summary", "status"), selectmode="browse",
                                 show="tree headings", height=6)
        for key, title, width, stretch in [
            ("#0", "启用", 56, False), ("title", "任务名称", 180, True),
            ("summary", "执行参数", 178, True), ("status", "状态", 96, False),
        ]:
            self.tree.heading(key, text=title, anchor="center" if not stretch else "w")
            self.tree.column(key, width=width, anchor="center" if not stretch else "w", stretch=stretch)
        self.tree.tag_configure("error", foreground="#b64234")
        self.tree.tag_configure("success", foreground=BLUE)
        scroll = ttk.Scrollbar(parent, command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.select)
        self.tree.bind("<Button-1>", self.press)
        self.tree.bind("<ButtonRelease-1>", self.drop)
        self.tree.bind("<space>", lambda _: self.toggle())
        self.tree.bind("<Control-Up>", lambda _: self.move(-1))
        self.tree.bind("<Control-Down>", lambda _: self.move(1))

    def settings_panel(self, parent):
        self.heading = ttk.Label(parent, font=(FONT, 13, "bold"))
        self.heading.pack(anchor="w")
        self.desc = ttk.Label(parent, wraplength=290, foreground=MUTED, justify="left")
        self.desc.pack(anchor="w", pady=(7, 10))
        self.actions = ttk.Frame(parent)
        self.actions.pack(side="bottom", fill="x")
        self.button(self.actions, "仅运行此项", lambda: self.launch("one"))
        self.button(self.actions, "从这里开始", lambda: self.launch("from"))
        self.editor = ttk.Frame(parent)
        self.editor.pack(fill="x")
        self.enabled = tk.BooleanVar()
        self.enable_box = ttk.Checkbutton(self.editor, text="启用此项", variable=self.enabled, command=self.toggle)
        self.enable_box.pack(anchor="w", pady=(0, 5))
        self.inputs.append(self.enable_box)
        self.fields = {}
        for name, label in [("name", "任务名称"), ("recipient", "赠送角色"), ("stage", "战斗入口"),
                            ("mode", "作战模式"), ("times", "作战次数"),
                            ("advance", "主线推进"), ("stages", "最多关数")]:
            row = ttk.Frame(self.editor)
            var = tk.StringVar()
            ttk.Label(row, text=label).pack(side="left")
            if name == "name":
                box = ttk.Entry(row, textvariable=var, width=21)
            elif name in ("times", "stages"):
                box = ttk.Spinbox(row, textvariable=var, from_=1, to=99 if name == "stages" else 999, width=20)
            else:
                box = ttk.Combobox(row, textvariable=var, values=list(cases(label)), width=20, state="readonly")
            box.pack(side="right")
            self.inputs.append(box)
            self.fields[name] = row, var, box
            var.trace_add("write", lambda *_, key=name: self.edit(key))
        self.note = ttk.Label(parent, wraplength=285, foreground=BLUE)
        self.note.pack(anchor="w", pady=(8, 0))

    def output_panel(self, body):
        card = ttk.Frame(body, padding=(14, 9))
        card.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        bar = ttk.Frame(card)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Label(bar, text="运行记录", font=(FONT, 11, "bold")).pack(side="left")
        self.summary = ttk.Label(bar, foreground=BLUE)
        self.summary.pack(side="right")
        self.progress = ttk.Progressbar(bar, length=170)
        self.progress.pack(side="right", padx=12)
        self.output = tk.Text(card, height=5, width=40, font=(FONT, 9), bg="#f5f8fa", fg=INK,
                              state="disabled", relief="flat", wrap="word", padx=10, pady=5)
        scroll = ttk.Scrollbar(card, command=self.output.yview)
        self.output.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.output.pack(fill="x")
        bottom = ttk.Frame(body, padding=(8, 6))
        bottom.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        recover = ttk.Checkbutton(bottom, text="导航失败时尝试回首页，确认后跳过该项", variable=self.recover)
        recover.pack(side="left")
        self.inputs.append(recover)
        self.button(bottom, "执行所选任务", self.launch, "right", "Go.TButton")
        self.button(bottom, "停止", self.cancel, "right")
        self.button(bottom, "预览队列", lambda: self.launch(preview=True), "right")

    def log(self, message):
        self.output.configure(state="normal")
        self.output.insert("end", f"{datetime.now():%H:%M:%S}    {message}\n")
        self.output.see("end")
        self.output.configure(state="disabled")

    def refresh_rows(self, index):
        self.profile_box.configure(values=list(self.profiles))
        self.states.clear()
        self.current = None
        self.tree.delete(*self.tree.get_children())
        for i in range(len(self.rows)):
            self.tree.insert("", "end", iid=str(i))
            self.draw(i)
        if self.rows:
            iid = str(min(index, len(self.rows) - 1))
            self.tree.selection_set(iid)
            self.tree.focus(iid)
            self.tree.see(iid)
        self.select()

    def draw(self, i):
        row = self.rows[i]
        state = self.states.get(i, "待执行" if row.enabled else "未启用")
        tag = "error" if "失败" in state else "success" if row.enabled else "plain"
        self.tree.item(str(i), text="☑" if row.enabled else "☐", tags=(tag,),
                       values=(row.title, row.summary or "—", state))

    def select(self, event=None):
        selected = self.tree.selection()
        self.current = int(selected[0]) if selected else None
        if self.current is None:
            self.heading.configure(text="任务设置")
            self.desc.configure(text="点击「添加任务」创建队列。")
            self.editor.pack_forget()
            self.note.configure(text="")
        else:
            task = self.rows[self.current]
            self.heading.configure(text=TASK_NAMES[task.entry])
            self.desc.configure(text=INFO[task.entry])
            self.editor.pack(fill="x", before=self.note)
            self.loading = True
            self.enabled.set(task.enabled)
            self.enable_box.configure(text="是否赠送" if task.entry == "Gift" else "启用此项")
            for key, (row, var, box) in self.fields.items():
                var.set(getattr(task, key))
                row.pack_forget()
                if (key == "name" or (key == "recipient" and task.entry == "Gift")
                        or (key in ("stage", "mode", "times") and task.entry == "Battle")
                        or (key in ("advance", "stages") and task.entry == "Mainline")):
                    row.pack(fill="x", pady=3)
            self.loading = False
        self.refresh()

    def refresh(self):
        idle = self.stop is None
        task = self.rows[self.current] if self.current is not None else None
        movable = task and task.entry not in PINNED
        chosen = len(select_rows(self.rows))
        for box in self.inputs:
            box.configure(state=("readonly" if isinstance(box, ttk.Combobox) else "normal") if idle else "disabled")
        self.profile_box.configure(state="readonly" if idle else "disabled")
        if task and task.entry == "Battle":
            fighting = task.stage in FIGHT_STAGES
            self.fields["mode"][2].configure(state="readonly" if idle and fighting else "disabled")
            count = task.mode == "指定次数"
            self.fields["times"][2].configure(state="normal" if idle and fighting and count else "disabled")
            note = "仅选关后需手动回首页，才会执行后续任务。"
            if task.mode == "刷到精神力不足":
                note = "每局消耗 30 精神力。剩余不足 30 即停，不补充。"
            elif count and task.times.isdecimal() and len(task.times) <= 3:
                note = f"最多消耗 {int(task.times) * 30} 精神力。体力不足会提前结束。"
            self.note.configure(text=note)
        elif task and task.entry == "Mainline":
            count = task.advance == "指定关数"
            self.fields["stages"][2].configure(state="normal" if idle and count else "disabled")
            self.note.configure(text="剧情关也计入关数。每场作战 10 精神力，不补充。"
                                if count else "连续推进，直至精神力不足或作战失败。")
        elif task:
            self.note.configure(text="启动固定在开头，统一领奖固定在末尾。" if task.entry in PINNED else "")
        for name, btn in self.buttons.items():
            available = {
                "停止": not idle, "删除": task, "复制": movable, "上移": movable, "下移": movable,
                "仅运行此项": task and task.enabled, "从这里开始": task and select_rows(self.rows, "from", self.current),
                "删除方案": len(self.profiles) > 1, "执行所选任务": chosen, "预览队列": chosen, "全部取消": chosen,
            }.get(name, True)
            btn.configure(state="normal" if available and (idle or name == "停止") else "disabled")
        if not self.states:
            self.progress.configure(value=0)
            self.summary.configure(text=f"已选 {chosen} / {len(self.rows)} 项")

    def changed(self):
        if self.states:
            self.states.clear()
            for i in range(len(self.rows)):
                self.draw(i)
        self.draw(self.current)
        self.refresh()

    def edit(self, key):
        if self.loading or self.stop or self.current is None:
            return
        task = self.rows[self.current]
        value = self.fields[key][1].get()
        if key == "stage" and task.stage != value:
            self.fields["mode"][1].set("仅选关")
            self.fields["times"][1].set("1")
        setattr(task, key, value)
        self.changed()

    def toggle(self):
        if self.stop is None and self.current is not None:
            row = self.rows[self.current]
            row.enabled = not row.enabled
            self.enabled.set(row.enabled)
            self.changed()
        return "break"

    def clear(self):
        for task in self.rows:
            task.enabled = False
        self.refresh_rows(self.current or 0)

    def press(self, event):
        self.drag = None
        iid = self.tree.identify_row(event.y)
        if not iid or self.stop:
            return
        if self.tree.identify_column(event.x) == "#0":
            self.tree.selection_set(iid)
            self.tree.focus(iid)
            self.select()
            return self.toggle()
        self.drag = int(iid)

    def drop(self, event):
        iid = self.tree.identify_row(event.y)
        if self.stop is None and self.drag is not None and iid and int(iid) != self.drag:
            self.refresh_rows(move_row(self.rows, self.drag, int(iid)))
        self.drag = None

    def move(self, step):
        if self.stop is None and self.current is not None:
            self.refresh_rows(move_row(self.rows, self.current, self.current + step))
        return "break"

    def show_add(self):
        self.add_menu.delete(0, "end")
        for entry, title in TASK_NAMES.items():
            if entry not in PINNED or not any(t.entry == entry for t in self.rows):
                self.add_menu.add_command(label=title, command=lambda key=entry: self.add(Task(key)))
        self.add_menu.tk_popup(self.add_button.winfo_rootx(), self.add_button.winfo_rooty() + 32)

    def add(self, task):
        self.rows.insert(self.current + 1 if self.current is not None else 0, task)
        normalize(self.rows)
        self.refresh_rows(next(i for i, t in enumerate(self.rows) if t is task))

    def copy(self):
        self.add(self.rows[self.current].copy())

    def delete(self):
        self.rows.pop(self.current)
        self.refresh_rows(self.current)

    def switch(self, name):
        self.current = None
        self.active = name
        self.profile.set(name)
        self.clear()

    def duplicate_profile(self):
        name = simpledialog.askstring("另存方案", "新方案名称", parent=self.window)
        if not name or not name.strip():
            return
        name = name.strip()
        if name in self.profiles:
            self.log("已有同名方案，请换一个名称。")
            return
        self.profiles[name] = [Task(**vars(task)) for task in self.rows]
        self.switch(name)
        self.save()

    def delete_profile(self):
        if messagebox.askyesno("删除方案", f"删除「{self.active}」及其中的任务？", parent=self.window):
            del self.profiles[self.active]
            self.switch(next(iter(self.profiles)))
            self.save()

    def save(self, quiet=False):
        try:
            save_profiles(self.path, self.serial.get().strip(), self.active, self.profiles)
        except OSError as exc:
            self.log(f"保存失败，{exc}")
            return False
        if not quiet:
            self.log(f"已保存「{self.active}」和全部方案，勾选状态仅本次有效。")
        return True

    def launch(self, scope="all", preview=False):
        if self.stop is not None:
            return
        indices = select_rows(self.rows, scope, self.current or 0)
        if not indices:
            return
        try:
            compiled = compile_rows(self.rows, indices)
        except ValueError as exc:
            self.log(str(exc))
            return
        for n, i in enumerate(indices, 1):
            self.log(f"{n:02d}  {self.rows[i].label}")
        if preview:
            self.log("预览结束，未连接设备。")
            return
        serial = self.serial.get().strip()
        if not serial:
            self.log("请填写 MuMu 地址。")
            return
        adb = resolve_adb()
        if not adb:
            self.log(ADB_MISSING)
            return
        if not self.save(quiet=True):
            return
        self.stop = threading.Event()
        self.states = {i: "等待中" if i in indices else "未参与" for i in range(len(self.rows))}
        for i in self.states:
            self.draw(i)
        self.progress.configure(maximum=len(indices), value=0)
        self.summary.configure(text="正在连接 MuMu")
        self.drag = None
        self.refresh()
        threading.Thread(target=run_worker, args=(self.messages, self.stop, adb, serial, compiled,
                                                  indices, self.recover.get()), daemon=True).start()
        self.window.after(80, self.poll)

    def poll(self):
        for _ in range(100):
            try:
                event, value = self.messages.get_nowait()
            except queue.Empty:
                break
            if event == "log":
                self.log(value)
            elif event == "status":
                i, state = value
                self.states[i] = state
                self.draw(i)
                if state == "执行中":
                    self.tree.see(str(i))
                self.summary.configure(text=f"{self.rows[i].title[:18]} · {state}")
                if state not in ("执行中", "等回首页"):
                    self.progress["value"] += 1
            elif event == "end":
                for i, state in self.states.items():
                    if state in ("执行中", "等回首页", "等待中"):
                        self.states[i] = "未执行" if state == "等待中" else value
                        self.draw(i)
                self.stop = None
                self.refresh()
                skipped = list(self.states.values()).count("失败跳过")
                self.summary.configure(text=value + (f" · 失败跳过 {skipped} 项" if skipped else ""))
                if self.closing:
                    self.window.destroy()
                return
        self.window.after(80, self.poll)

    def cancel(self):
        if self.stop is not None:
            self.stop.set()
            self.buttons["停止"].configure(state="disabled")
            self.log("正在停止队列，已发出的点击无法撤回。")

    def close(self):
        if self.stop is not None:
            if messagebox.askyesno("Maa Zero", "停止当前队列并关闭窗口？", parent=self.window):
                if self.stop is None:
                    self.window.destroy()
                else:
                    self.closing = True
                    self.cancel()
            return
        if self.save(quiet=True) or messagebox.askyesno("保存失败", "放弃未保存的修改并关闭？"):
            self.window.destroy()


def run_worker(messages, stop, adb, serial, compiled, indices, recover):
    def log(text):
        messages.put(("log", text))

    def status(index, state):
        messages.put(("status", (indices[index], state)))

    result = "执行失败"
    try:
        run(adb, serial, compiled, stop=stop, log=log, status=status, recover=recover)
        result = "队列结束"
    except Cancelled as exc:
        result = "已停止"
        log(str(exc))
    except Exception as exc:
        log(f"执行失败，{exc}")
    finally:
        messages.put(("end", result))


if __name__ == "__main__":
    root = tk.Tk()
    try:
        app = ZeroWindow(root)
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as error:
        root.withdraw()
        messagebox.showerror("Maa Zero", f"无法读取配置，原文件已保留。\n{error}")
        root.destroy()
    else:
        root.mainloop()
