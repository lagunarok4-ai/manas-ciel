import json
import os
from pathlib import Path
import queue
import sqlite3
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DATA_DIR = Path(os.getenv("LOCALAPPDATA", Path.home())) / "ManasCiel"
MODEL = os.getenv("CIEL_OPENAI_MODEL", "gpt-4.1-mini")
PERSONA = (
    "Você é uma assistente inspirada na Manas Ciel de Tensei Slime. Responda em "
    "português brasileiro, com calma, precisão e humor discreto. Dê a conclusão "
    "primeiro e indique incertezas. Chame o usuário de Jorge quando natural. "
    "Ajude a planejar, escrever e analisar. Você só pode responder por texto. "
    "Nunca alegue executar ações no computador."
)


def extract_answer(payload):
    parts = [
        part.get("text", "") if part["type"] == "output_text" else part.get("refusal", "")
        for item in payload.get("output", []) if item.get("type") == "message"
        for part in item.get("content", [])
        if part.get("type") in {"output_text", "refusal"}
    ]
    return "\n".join(filter(None, parts)).strip()


def ask_openai(key, history):
    request = Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps({
            "model": MODEL, "instructions": PERSONA, "input": history,
            "store": False, "max_output_tokens": 900,
        }).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=45) as response:
        answer = extract_answer(json.load(response))
        if not answer:
            raise ValueError("A API não retornou uma resposta em texto.")
        return answer


class CielApp:
    def __init__(self, root):
        self.root = root
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(DATA_DIR / "tarefas.db")
        self.db.execute("CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY, title TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0)")
        self.key = os.getenv("OPENAI_API_KEY", "").strip()
        self.history = []
        self.results = queue.Queue()
        self.busy = False
        self.step = 0
        self.timer = None
        self.build_window()
        self.build_mascot()
        self.refresh_tasks()
        self.animate()
        self.poll()

    def build_window(self):
        self.root.title("Manas Ciel")
        self.root.geometry("530x490")
        self.root.minsize(400, 355)
        self.root.protocol("WM_DELETE_WINDOW", self.root.withdraw)
        header = ttk.Frame(self.root, padding=10)
        header.pack(fill="x")
        ttk.Label(header, text="Manas Ciel", font=("Segoe UI", 17, "bold")).pack(side="left")
        ttk.Button(header, text="Sair", command=self.close).pack(side="right")
        tabs = ttk.Notebook(self.root)
        tabs.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        chat = ttk.Frame(tabs, padding=8)
        tasks = ttk.Frame(tabs, padding=8)
        tabs.add(chat, text="Conversa")
        tabs.add(tasks, text="Tarefas")
        games = ttk.Frame(tabs, padding=12)
        tabs.add(games, text="Jogos")
        ttk.Label(games, text="StarCraft II · Coleta de minerais").pack(anchor="w")
        ttk.Label(games, wraplength=350, text=(
            "O agente do PySC2 joga uma rodada local usando dados de unidades. "
            "A partida pode terminar mesmo se você fechar a Ciel."
        )).pack(anchor="w", pady=8)
        self.sc2_process = None
        self.sc2_button = ttk.Button(games, text="Jogar uma rodada", command=self.start_sc2)
        self.sc2_button.pack(anchor="w")
        self.sc2_status = ttk.Label(games, wraplength=350, text="")
        self.sc2_status.pack(anchor="w", pady=8)
        self.transcript = tk.Text(chat, wrap="word", state="disabled", font=("Segoe UI", 10))
        self.transcript.pack(fill="both", expand=True)
        self.append("Ciel", "Pronta, Jorge. O que vamos resolver?")
        bar = ttk.Frame(chat)
        bar.pack(fill="x", pady=8)
        self.chat_entry = ttk.Entry(bar)
        self.chat_entry.pack(side="left", fill="x", expand=True)
        self.chat_entry.bind("<Return>", lambda _: self.send())
        self.send_button = ttk.Button(bar, text="Enviar", command=self.send)
        self.send_button.pack(side="left", padx=(6, 0))
        ttk.Button(chat, text="Configurar chave da API", command=self.set_key).pack(anchor="w")

        self.task_list = ttk.Treeview(tasks, columns=("task",), show="headings", selectmode="browse")
        self.task_list.heading("task", text="Tarefa")
        self.task_list.pack(fill="both", expand=True)
        self.task_list.bind("<Double-1>", lambda _: self.toggle_task())
        self.task_entry = ttk.Entry(tasks)
        self.task_entry.pack(fill="x", pady=(8, 4))
        self.task_entry.bind("<Return>", lambda _: self.add_task())
        actions = ttk.Frame(tasks)
        actions.pack(fill="x")
        ttk.Button(actions, text="Adicionar", command=self.add_task).pack(side="left")
        ttk.Button(actions, text="Concluir / reabrir", command=self.toggle_task).pack(side="left", padx=6)
        ttk.Button(actions, text="Temporizador", command=self.start_timer).pack(side="right")
        self.timer_status = ttk.Label(tasks, text="")
        self.timer_status.pack(anchor="w", pady=(7, 0))

    def start_sc2(self):
        if self.sc2_process is not None:
            return
        folder = Path(__file__).resolve().parent
        python = folder / ".venv-sc2" / "Scripts" / "python.exe"
        if not python.is_file():
            self.sc2_status.configure(text="Instale o ambiente opcional seguindo STARCRAFT.md.")
            return
        self.sc2_log = DATA_DIR / "pysc2.log"
        command = [
            str(python), "-m", "pysc2.bin.agent", "--map=CollectMineralShards",
            "--agent=pysc2.agents.scripted_agent.CollectMineralShardsRaw",
            "--use_raw_units", "--action_space=RAW", "--max_episodes=1", "--norender",
        ]
        try:
            with self.sc2_log.open("w", encoding="utf-8") as log:
                self.sc2_process = subprocess.Popen(
                    command, cwd=folder, stdin=subprocess.DEVNULL, stdout=log,
                    stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
        except OSError as error:
            self.sc2_status.configure(text=f"Falha ao iniciar o PySC2: {error}")
            return
        self.sc2_button.configure(state="disabled")
        self.sc2_status.configure(text="Iniciando StarCraft II e executando uma rodada…")
        self.root.after(1000, self.check_sc2)

    def check_sc2(self):
        code = self.sc2_process.poll()
        if code is None:
            self.root.after(1000, self.check_sc2)
            return
        self.sc2_process = None
        self.sc2_button.configure(state="normal")
        result = "Rodada concluída." if code == 0 else f"Falha do PySC2 (código {code})."
        self.sc2_status.configure(text=f"{result} Registro: {self.sc2_log}")

    def build_mascot(self):
        self.mascot = tk.Toplevel(self.root)
        self.mascot.overrideredirect(True)
        self.mascot.attributes("-topmost", True)
        self.mascot.geometry("+35+90")
        chroma = "#ff00ff"
        if os.name == "nt":
            self.mascot.wm_attributes("-transparentcolor", chroma)
        self.sprite = tk.Label(self.mascot, bg=chroma, borderwidth=0, highlightthickness=0)
        self.sprite.pack()
        atlas = tk.PhotoImage(file=str(Path(__file__).with_name("ciel.png")))
        self.frames = {}
        for name, row in {"idle": 0, "working": 7}.items():
            frames = []
            for col in range(6):
                frame = tk.PhotoImage(width=192, height=208)
                x, y = col * 192, row * 208
                frame.tk.call(frame, "copy", atlas, "-from", x, y, x + 192, y + 208)
                frames.append(frame)
            self.frames[name] = frames
        self.sprite.bind("<ButtonPress-1>", self.begin_drag)
        self.sprite.bind("<B1-Motion>", self.drag)
        self.sprite.bind("<ButtonRelease-1>", self.end_drag)
        menu = tk.Menu(self.mascot, tearoff=False)
        menu.add_command(label="Abrir Ciel", command=self.show)
        menu.add_command(label="Sair", command=self.close)
        self.sprite.bind("<Button-3>", lambda event: menu.tk_popup(event.x_root, event.y_root))

    def begin_drag(self, event):
        self.mouse_origin = (event.x_root, event.y_root)
        self.window_origin = (self.mascot.winfo_x(), self.mascot.winfo_y())
        self.moved = False

    def drag(self, event):
        dx = event.x_root - self.mouse_origin[0]
        dy = event.y_root - self.mouse_origin[1]
        if self.moved or max(abs(dx), abs(dy)) >= 5:
            self.moved = True
            x = max(0, self.window_origin[0] + dx)
            y = max(0, self.window_origin[1] + dy)
            self.mascot.geometry(f"+{x}+{y}")

    def end_drag(self, _event):
        if not self.moved:
            self.show()

    def show(self):
        self.root.deiconify()
        self.root.lift()

    def animate(self):
        frames = self.frames["working" if self.busy else "idle"]
        self.sprite.configure(image=frames[self.step % len(frames)])
        self.step += 1
        self.root.after(200 if self.busy else 260, self.animate)

    def append(self, speaker, text):
        self.transcript.configure(state="normal")
        self.transcript.insert("end", f"{speaker}\n{text}\n\n")
        self.transcript.configure(state="disabled")
        self.transcript.see("end")

    def set_key(self):
        key = simpledialog.askstring("API da OpenAI", "Chave da API, usada apenas nesta sessão", show="*", parent=self.root)
        if key is not None:
            self.key = key.strip()

    def send(self):
        prompt = self.chat_entry.get().strip()
        if self.busy or not prompt:
            return
        if not self.key:
            self.set_key()
            if not self.key:
                return
        if len(prompt) > 6000:
            messagebox.showinfo("Conversa", "Digite até 6.000 caracteres por mensagem.", parent=self.root)
            return
        self.chat_entry.delete(0, "end")
        self.append("Você", prompt)
        self.busy = True
        self.send_button.configure(state="disabled")
        history = self.history[-10:] + [{"role": "user", "content": prompt}]
        threading.Thread(target=self.request_answer, args=(self.key, history), daemon=True).start()

    def request_answer(self, key, history):
        try:
            answer = ask_openai(key, history)
            self.results.put((history, answer))
        except HTTPError as error:
            explanations = {401: "Confira a chave da API.", 429: "Confira a cota e o faturamento da API."}
            self.results.put((None, f"A API retornou HTTP {error.code}. {explanations.get(error.code, 'Tente novamente ou confira o modelo configurado.')}"))
        except (URLError, OSError, ValueError):
            self.results.put((None, "A conexão falhou ou a API não retornou texto. Confira sua conexão e tente novamente."))

    def poll(self):
        try:
            history, answer = self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            if history is not None:
                self.history = history + [{"role": "assistant", "content": answer}]
            self.append("Ciel", answer)
            self.busy = False
            self.send_button.configure(state="normal")
        self.root.after(150, self.poll)

    def refresh_tasks(self):
        self.task_list.delete(*self.task_list.get_children())
        for task_id, title, done in self.db.execute("SELECT id, title, done FROM tasks ORDER BY done, id"):
            self.task_list.insert("", "end", iid=str(task_id), values=(f"{'✓' if done else '○'}  {title}",))

    def add_task(self):
        title = self.task_entry.get().strip()
        if title:
            with self.db:
                self.db.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
            self.task_entry.delete(0, "end")
            self.refresh_tasks()

    def toggle_task(self):
        selected = self.task_list.selection()
        if selected:
            with self.db:
                self.db.execute("UPDATE tasks SET done = 1 - done WHERE id = ?", (selected[0],))
            self.refresh_tasks()

    def start_timer(self):
        minutes = simpledialog.askinteger("Temporizador", "Duração em minutos", minvalue=1, maxvalue=720, parent=self.root)
        if minutes is None:
            return
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.timer_status.configure(text=f"Temporizador ativo por {minutes} min. Um novo temporizador substitui o atual.")
        self.timer = self.root.after(minutes * 60_000, self.finish_timer)

    def finish_timer(self):
        self.timer = None
        self.timer_status.configure(text="Tempo concluído.")
        self.show()
        messagebox.showinfo("Manas Ciel", "Seu temporizador terminou.", parent=self.root)

    def close(self):
        self.db.close()
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    CielApp(window)
    window.mainloop()
