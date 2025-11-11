import threading
import os
import customtkinter as ctk
from tkinter import filedialog, messagebox
from automation import run_automation

BASE_URL = "https://devaprender-contabil.netlify.app/"


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Automação - Inserir Produtos")
        self.geometry("820x560")
        self.resizable(False, False)

        # Layout
        self.grid_columnconfigure((0, 1), weight=1)

        self.file_path = None
        self.headless = False
        self.worker_thread = None

        # Widgets
        self.frame_top = ctk.CTkFrame(self)
        self.frame_top.pack(padx=12, pady=12, fill="x")

        self.label_file = ctk.CTkLabel(self.frame_top, text="Planilha: (Nenhuma)")
        self.label_file.grid(row=0, column=0, sticky="w", padx=6, pady=6)

        self.btn_browse = ctk.CTkButton(self.frame_top, text="Selecionar arquivo", command=self.browse_file)
        self.btn_browse.grid(row=0, column=1, sticky="e", padx=6, pady=6)

        self.switch_headless = ctk.CTkSwitch(self.frame_top, text="Headless", command=self.toggle_headless)
        self.switch_headless.grid(row=0, column=2, sticky="e", padx=6, pady=6)

        self.frame_middle = ctk.CTkFrame(self)
        self.frame_middle.pack(padx=12, pady=(0,12), fill="both", expand=True)

        self.log_box = ctk.CTkTextbox(self.frame_middle, width=780, height=360)
        self.log_box.pack(padx=6, pady=6, fill="both", expand=True)

        self.frame_bottom = ctk.CTkFrame(self)
        self.frame_bottom.pack(padx=12, pady=12, fill="x")

        self.progress = ctk.CTkProgressBar(self.frame_bottom, width=600)
        self.progress.grid(row=0, column=0, padx=6, pady=6)

        self.btn_start = ctk.CTkButton(self.frame_bottom, text="Iniciar automação", command=self.start)
        self.btn_start.grid(row=0, column=1, padx=6, pady=6)

    def browse_file(self):
        path = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx;*.xlsm;*.xltx;*.xltm")])
        if path:
            self.file_path = path
            self.label_file.configure(text=f"Planilha: {os.path.basename(path)}")

    def toggle_headless(self, val):
        self.headless = val

    def log(self, message: str):
        # append message to textbox
        self.log_box.insert("end", message + "\n")
        self.log_box.see("end")

    def start(self):
        if not self.file_path:
            messagebox.showwarning("Arquivo não selecionado", "Selecione uma planilha antes de iniciar.")
            return
        # desabilitar botões
        self.btn_start.configure(state="disabled")
        self.btn_browse.configure(state="disabled")
        self.progress.set(0.0)
        # executar em thread para não travar GUI
        self.worker_thread = threading.Thread(target=self._run_thread, daemon=True)
        self.worker_thread.start()

    def _run_thread(self):
        def logger(msg: str):
            # atualizar UI a partir da thread principal
            self.after(0, self.log, msg)

        try:
            logger("Iniciando automação...")
            run_automation(self.file_path, BASE_URL, log_callback=logger, headless=self.headless)
            logger("Processo concluído")
        except Exception as e:
            logger(f"Erro durante automação: {e}")
        finally:
            self.after(0, lambda: self.btn_start.configure(state="normal"))
            self.after(0, lambda: self.btn_browse.configure(state="normal"))


if __name__ == '__main__':
    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")
    app = App()
    app.mainloop()
