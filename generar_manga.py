import os
import re
import json
import time
import shutil
import asyncio
import threading
import subprocess
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

import pymupdf as fitz  # PyMuPDF sin aviso de deprecación
import edge_tts
from mutagen.mp3 import MP3
from google import genai
from PIL import Image

# --- RUTAS DEL PROYECTO ---
CARPETA_MANGAS = "Mangas"
CARPETA_REMOTION = "motor-remotion"
CARPETA_PUBLIC_PROYECTO = os.path.join(CARPETA_REMOTION, "public", "proyecto_actual")
CARPETA_PUBLIC_SFX = os.path.join(CARPETA_REMOTION, "public", "sfx")
CARPETA_PUBLIC_MUSICA = os.path.join(CARPETA_REMOTION, "public", "musica")
RUTA_JSON_SALIDA = os.path.join(CARPETA_REMOTION, "src", "escenas.json")
RUTA_CONFIG_VIDEO = os.path.join(CARPETA_REMOTION, "src", "config_video.json")
RUTA_CONFIG_GUI = "config_gui.json"

CAMARAS = ["zoom_in_lento", "zoom_out", "pan_izq_der", "pan_arriba_abajo", "shake"]

VOCES_DISPONIBLES = [
    "es-MX-JorgeNeural",
    "es-MX-DaliaNeural",
    "es-ES-AlvaroNeural",
    "es-ES-ElviraNeural",
    "es-AR-TomasNeural",
    "es-CO-GonzaloNeural",
    "es-VE-SebastianNeural",
]

PROMPT_POR_DEFECTO = """Eres un narrador de manga para videos cortos de TikTok/YouTube Shorts.
Contexto de la página anterior: "{contexto_previo}"

Analiza esta nueva página de manga y devuelve SOLO un JSON válido con esta estructura:
{
  "texto": "Narración atrapante en español latino (1 a 3 frases cortas) que resuma la acción o diálogo clave de esta página conectando con el contexto anterior",
  "camara": "elige exactamente uno de: {CAMARAS}",
  "sfx": "elige exactamente uno de: {SFX_DISPONIBLES}"
}"""


def orden_natural(texto):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", texto)]


class MangaStudioApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Generador de Narración de Mangas - TikTok Studio")
        self.root.geometry("900x720")
        self.root.minsize(820, 650)

        self.ocupado = False
        self.pdfs_actuales = []
        self.total_paginas_actual = 0

        # Variables de estado
        self.var_api_key = tk.StringVar()
        self.var_mostrar_api = tk.BooleanVar(value=False)
        self.var_manga = tk.StringVar()
        self.var_pdf = tk.StringVar()
        self.var_info_origen = tk.StringVar(value="Selecciona un manga para ver páginas disponibles.")
        self.var_pag_inicio = tk.IntVar(value=1)
        self.var_num_escenas = tk.IntVar(value=5)
        self.var_voz = tk.StringVar(value="es-MX-JorgeNeural")
        self.var_velocidad = tk.StringVar(value="+18%")
        self.var_nuevo_modelo = tk.StringVar()

        self.var_usar_musica = tk.BooleanVar(value=False)
        self.var_musica = tk.StringVar(value="Ninguna")
        self.var_vol_musica = tk.DoubleVar(value=0.15)
        self.var_usar_sfx = tk.BooleanVar(value=True)
        self.var_vol_sfx = tk.DoubleVar(value=0.40)

        self.asegurar_carpetas()
        self.construir_interfaz()
        self.cargar_config()
        self.refrescar_mangas()
        self.refrescar_musica()
        self.refrescar_sfx()
        self.guardar_config_video()

        self.root.protocol("WM_DELETE_WINDOW", self.al_cerrar)

    def asegurar_carpetas(self):
        for carpeta in [
            CARPETA_MANGAS,
            CARPETA_PUBLIC_PROYECTO,
            CARPETA_PUBLIC_SFX,
            CARPETA_PUBLIC_MUSICA,
            os.path.join(CARPETA_REMOTION, "src"),
            os.path.join(CARPETA_REMOTION, "out"),
        ]:
            os.makedirs(carpeta, exist_ok=True)

    # --- CONSTRUCCIÓN DE INTERFAZ ---
    def construir_interfaz(self):
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=10, pady=(10, 5))

        self.tab_proyecto = ttk.Frame(notebook, padding=12)
        self.tab_gemini = ttk.Frame(notebook, padding=12)
        self.tab_audio = ttk.Frame(notebook, padding=12)

        notebook.add(self.tab_proyecto, text="  1. Proyecto y Video  ")
        notebook.add(self.tab_gemini, text="  2. Gemini y Prompt  ")
        notebook.add(self.tab_audio, text="  3. Música y SFX  ")

        self.construir_tab_proyecto()
        self.construir_tab_gemini()
        self.construir_tab_audio()

        # Panel inferior fijo: barra de progreso y consola de logs
        frame_log = ttk.LabelFrame(self.root, text="Registro de actividad", padding=8)
        frame_log.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.progreso = ttk.Progressbar(frame_log, mode="determinate")
        self.progreso.pack(fill="x", pady=(0, 6))

        self.txt_log = scrolledtext.ScrolledText(
            frame_log, height=10, state="disabled", font=("Consolas", 9), bg="#1e1e1e", fg="#dcdcdc"
        )
        self.txt_log.pack(fill="both", expand=True)

    def construir_tab_proyecto(self):
        # Selección de manga
        lf_origen = ttk.LabelFrame(self.tab_proyecto, text="Origen del Manga", padding=10)
        lf_origen.pack(fill="x", pady=(0, 10))

        ttk.Label(lf_origen, text="Carpeta de Manga:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.combo_manga = ttk.Combobox(lf_origen, textvariable=self.var_manga, state="readonly", width=48)
        self.combo_manga.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        self.combo_manga.bind("<<ComboboxSelected>>", lambda e: self.al_cambiar_manga())
        ttk.Button(lf_origen, text="Refrescar", command=self.refrescar_mangas).grid(row=0, column=2, padx=4, pady=4)

        ttk.Label(lf_origen, text="Archivo PDF:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        self.combo_pdf = ttk.Combobox(lf_origen, textvariable=self.var_pdf, state="readonly", width=48)
        self.combo_pdf.grid(row=1, column=1, sticky="ew", padx=4, pady=4)
        self.combo_pdf.bind("<<ComboboxSelected>>", lambda e: self.al_cambiar_pdf())

        ttk.Label(lf_origen, textvariable=self.var_info_origen, foreground="#0066cc").grid(
            row=2, column=0, columnspan=3, sticky="w", padx=4, pady=(4, 0)
        )
        lf_origen.columnconfigure(1, weight=1)

        # Escenas y Narración
        lf_escenas = ttk.LabelFrame(self.tab_proyecto, text="Escenas y Voz (Edge-TTS)", padding=10)
        lf_escenas.pack(fill="x", pady=(0, 10))

        ttk.Label(lf_escenas, text="Página inicial:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Spinbox(lf_escenas, from_=1, to=9999, textvariable=self.var_pag_inicio, width=10).grid(
            row=0, column=1, sticky="w", padx=4, pady=4
        )

        ttk.Label(lf_escenas, text="Número de escenas:").grid(row=0, column=2, sticky="w", padx=(20, 4), pady=4)
        ttk.Spinbox(lf_escenas, from_=1, to=200, textvariable=self.var_num_escenas, width=10).grid(
            row=0, column=3, sticky="w", padx=4, pady=4
        )

        ttk.Label(lf_escenas, text="Voz:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Combobox(lf_escenas, textvariable=self.var_voz, values=VOCES_DISPONIBLES, width=24).grid(
            row=1, column=1, sticky="w", padx=4, pady=4
        )

        ttk.Label(lf_escenas, text="Velocidad:").grid(row=1, column=2, sticky="w", padx=(20, 4), pady=4)
        ttk.Combobox(
            lf_escenas,
            textvariable=self.var_velocidad,
            values=["-10%", "+0%", "+5%", "+10%", "+15%", "+18%", "+22%", "+25%", "+30%"],
            width=10,
        ).grid(row=1, column=3, sticky="w", padx=4, pady=4)

        # Botones de acción
        lf_acciones = ttk.LabelFrame(self.tab_proyecto, text="Acciones", padding=10)
        lf_acciones.pack(fill="x")

        self.btn_generar = ttk.Button(
            lf_acciones, text="1. Generar Escenas (IA + Voz)", command=self.iniciar_generacion
        )
        self.btn_generar.pack(side="left", fill="x", expand=True, padx=4, ipady=8)

        self.btn_react = ttk.Button(
            lf_acciones, text="2. Abrir Remotion Studio (React)", command=self.abrir_remotion_studio
        )
        self.btn_react.pack(side="left", fill="x", expand=True, padx=4, ipady=8)

        self.btn_render = ttk.Button(
            lf_acciones, text="3. Renderizar Video (.mp4)", command=self.iniciar_render
        )
        self.btn_render.pack(side="left", fill="x", expand=True, padx=4, ipady=8)

    def construir_tab_gemini(self):
        # API Key
        lf_api = ttk.LabelFrame(self.tab_gemini, text="Credenciales de Google Gemini", padding=10)
        lf_api.pack(fill="x", pady=(0, 8))

        ttk.Label(lf_api, text="API Key:").pack(side="left", padx=(0, 6))
        self.entry_api = ttk.Entry(lf_api, textvariable=self.var_api_key, show="*", width=52)
        self.entry_api.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Checkbutton(
            lf_api, text="Mostrar", variable=self.var_mostrar_api, command=self.toggle_mostrar_api
        ).pack(side="left", padx=(0, 6))
        ttk.Button(lf_api, text="Guardar", command=self.guardar_config_manual).pack(side="left")

        # Modelos de respaldo
        lf_modelos = ttk.LabelFrame(
            self.tab_gemini, text="Modelos de Gemini (en orden de prioridad ante error 503/429)", padding=10
        )
        lf_modelos.pack(fill="x", pady=(0, 8))

        frame_lista = ttk.Frame(lf_modelos)
        frame_lista.pack(fill="x")

        self.lista_modelos = tk.Listbox(frame_lista, height=4, exportselection=False)
        self.lista_modelos.pack(side="left", fill="x", expand=True, padx=(0, 8))

        frame_btns_mod = ttk.Frame(frame_lista)
        frame_btns_mod.pack(side="left", fill="y")
        ttk.Button(frame_btns_mod, text="Subir ↑", width=12, command=lambda: self.mover_modelo(-1)).pack(pady=1)
        ttk.Button(frame_btns_mod, text="Bajar ↓", width=12, command=lambda: self.mover_modelo(1)).pack(pady=1)
        ttk.Button(frame_btns_mod, text="Quitar", width=12, command=self.quitar_modelo).pack(pady=1)

        frame_add_mod = ttk.Frame(lf_modelos)
        frame_add_mod.pack(fill="x", pady=(6, 0))
        self.combo_add_modelo = ttk.Combobox(
            frame_add_mod,
            textvariable=self.var_nuevo_modelo,
            values=["gemini-3.5-flash-lite", "gemini-4-hydrogen", "gemini-2.5-flash", "gemini-2.5-pro"],
            width=35,
        )
        self.combo_add_modelo.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(frame_add_mod, text="Agregar modelo", command=self.agregar_modelo).pack(side="left", padx=(0, 6))
        ttk.Button(frame_add_mod, text="Cargar de mi API", command=self.consultar_modelos_api).pack(side="left")

        # Editor de Prompt
        lf_prompt = ttk.LabelFrame(
            self.tab_gemini,
            text="Prompt del Narrador (variables disponibles: {contexto_previo}, {CAMARAS}, {SFX_DISPONIBLES})",
            padding=10,
        )
        lf_prompt.pack(fill="both", expand=True)

        self.txt_prompt = scrolledtext.ScrolledText(lf_prompt, height=8, font=("Consolas", 9), wrap="word")
        self.txt_prompt.pack(fill="both", expand=True, pady=(0, 6))

        frame_p_btns = ttk.Frame(lf_prompt)
        frame_p_btns.pack(fill="x")
        ttk.Button(frame_p_btns, text="Restaurar prompt por defecto", command=self.restaurar_prompt).pack(side="left")
        ttk.Button(frame_p_btns, text="Guardar cambios", command=self.guardar_config_manual).pack(side="right")

    def construir_tab_audio(self):
        # Música de fondo
        lf_musica = ttk.LabelFrame(self.tab_audio, text="Música de Fondo (bucle en todo el video)", padding=10)
        lf_musica.pack(fill="x", pady=(0, 10))

        ttk.Checkbutton(
            lf_musica,
            text="Activar música de fondo",
            variable=self.var_usar_musica,
            command=self.guardar_config_video,
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))

        ttk.Label(lf_musica, text="Canción:").grid(row=1, column=0, sticky="w", padx=4)
        self.combo_musica = ttk.Combobox(lf_musica, textvariable=self.var_musica, state="readonly", width=45)
        self.combo_musica.grid(row=1, column=1, sticky="ew", padx=4)
        self.combo_musica.bind("<<ComboboxSelected>>", lambda e: self.guardar_config_video())

        ttk.Button(lf_musica, text="Importar canción (.mp3/.wav)", command=self.importar_musica).grid(
            row=1, column=2, padx=4
        )

        ttk.Label(lf_musica, text="Volumen música:").grid(row=2, column=0, sticky="w", padx=4, pady=(8, 0))
        self.lbl_vol_mus = ttk.Label(lf_musica, text="15%")
        self.lbl_vol_mus.grid(row=2, column=2, sticky="w", padx=4, pady=(8, 0))
        ttk.Scale(
            lf_musica,
            from_=0.0,
            to=1.0,
            variable=self.var_vol_musica,
            command=self.al_cambiar_volumenes,
        ).grid(row=2, column=1, sticky="ew", padx=4, pady=(8, 0))
        lf_musica.columnconfigure(1, weight=1)

        # Efectos de sonido (SFX)
        lf_sfx = ttk.LabelFrame(
            self.tab_audio, text="Efectos de Sonido (SFX disponibles para Gemini y Remotion)", padding=10
        )
        lf_sfx.pack(fill="both", expand=True)

        ttk.Checkbutton(
            lf_sfx,
            text="Activar efectos de sonido en Remotion",
            variable=self.var_usar_sfx,
            command=self.guardar_config_video,
        ).pack(anchor="w", pady=(0, 6))

        frame_vol_sfx = ttk.Frame(lf_sfx)
        frame_vol_sfx.pack(fill="x", pady=(0, 8))
        ttk.Label(frame_vol_sfx, text="Volumen SFX:").pack(side="left", padx=(0, 8))
        ttk.Scale(
            frame_vol_sfx,
            from_=0.0,
            to=1.0,
            variable=self.var_vol_sfx,
            command=self.al_cambiar_volumenes,
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.lbl_vol_sfx = ttk.Label(frame_vol_sfx, text="40%")
        self.lbl_vol_sfx.pack(side="left")

        frame_sfx_list = ttk.Frame(lf_sfx)
        frame_sfx_list.pack(fill="both", expand=True)

        self.lista_sfx = tk.Listbox(frame_sfx_list, height=6, exportselection=False)
        self.lista_sfx.pack(side="left", fill="both", expand=True, padx=(0, 8))

        frame_sfx_btns = ttk.Frame(frame_sfx_list)
        frame_sfx_btns.pack(side="left", fill="y")
        ttk.Button(frame_sfx_btns, text="Agregar SFX...", width=15, command=self.agregar_sfx).pack(pady=2)
        ttk.Button(frame_sfx_btns, text="Quitar SFX", width=15, command=self.quitar_sfx).pack(pady=2)
        ttk.Button(frame_sfx_btns, text="Refrescar lista", width=15, command=self.refrescar_sfx).pack(pady=2)

    # --- UTILIDADES DE LOG Y CONFIG ---
    def log(self, mensaje):
        def _append():
            self.txt_log.config(state="normal")
            self.txt_log.insert("end", f"{mensaje}\n")
            self.txt_log.see("end")
            self.txt_log.config(state="disabled")

        self.root.after(0, _append)

    def set_progreso(self, valor, maximo=100):
        def _upd():
            self.progreso["maximum"] = maximo
            self.progreso["value"] = valor

        self.root.after(0, _upd)

    def set_estado_botones(self, ocupado):
        self.ocupado = ocupado
        estado = "disabled" if ocupado else "normal"

        def _upd():
            self.btn_generar.config(state=estado)
            self.btn_render.config(state=estado)

        self.root.after(0, _upd)

    def toggle_mostrar_api(self):
        self.entry_api.config(show="" if self.var_mostrar_api.get() else "*")

    def al_cambiar_volumenes(self, _=None):
        self.lbl_vol_mus.config(text=f"{int(self.var_vol_musica.get() * 100)}%")
        self.lbl_vol_sfx.config(text=f"{int(self.var_vol_sfx.get() * 100)}%")
        self.guardar_config_video()

    def obtener_modelos_activos(self):
        return list(self.lista_modelos.get(0, "end"))

    def obtener_sfx_disponibles(self):
        archivos = [
            f
            for f in os.listdir(CARPETA_PUBLIC_SFX)
            if f.lower().endswith((".mp3", ".wav", ".ogg"))
        ]
        return ["ninguno"] + sorted(archivos, key=orden_natural)

    def cargar_config(self):
        modelos_default = ["gemini-3.5-flash-lite", "gemini-4-hydrogen"]
        prompt_inicial = PROMPT_POR_DEFECTO

        if os.path.exists(RUTA_CONFIG_GUI):
            try:
                with open(RUTA_CONFIG_GUI, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                self.var_api_key.set(cfg.get("api_key", ""))
                self.var_voz.set(cfg.get("voz", "es-MX-JorgeNeural"))
                self.var_velocidad.set(cfg.get("velocidad", "+18%"))
                self.var_usar_musica.set(cfg.get("usar_musica", False))
                self.var_musica.set(cfg.get("musica", "Ninguna"))
                self.var_vol_musica.set(cfg.get("vol_musica", 0.15))
                self.var_usar_sfx.set(cfg.get("usar_sfx", True))
                self.var_vol_sfx.set(cfg.get("vol_sfx", 0.40))
                modelos_default = cfg.get("modelos", modelos_default) or modelos_default
                prompt_inicial = cfg.get("prompt", PROMPT_POR_DEFECTO)
            except Exception as e:
                self.log(f"Aviso al leer configuración previa: {e}")

        self.lista_modelos.delete(0, "end")
        for m in modelos_default:
            self.lista_modelos.insert("end", m)

        self.txt_prompt.delete("1.0", "end")
        self.txt_prompt.insert("1.0", prompt_inicial)
        self.al_cambiar_volumenes()

    def guardar_config(self):
        cfg = {
            "api_key": self.var_api_key.get().strip(),
            "voz": self.var_voz.get(),
            "velocidad": self.var_velocidad.get(),
            "modelos": self.obtener_modelos_activos(),
            "prompt": self.txt_prompt.get("1.0", "end-1c"),
            "usar_musica": self.var_usar_musica.get(),
            "musica": self.var_musica.get(),
            "vol_musica": round(self.var_vol_musica.get(), 2),
            "usar_sfx": self.var_usar_sfx.get(),
            "vol_sfx": round(self.var_vol_sfx.get(), 2),
        }
        with open(RUTA_CONFIG_GUI, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        self.guardar_config_video()

    def guardar_config_manual(self):
        self.guardar_config()
        self.log("Configuración guardada en config_gui.json y config_video.json.")

    def guardar_config_video(self):
        os.makedirs(os.path.dirname(RUTA_CONFIG_VIDEO), exist_ok=True)
        cancion = self.var_musica.get().strip()
        usar_mus = bool(self.var_usar_musica.get() and cancion and cancion != "Ninguna")
        data = {
            "usar_musica": usar_mus,
            "musica": f"musica/{cancion}" if usar_mus else "",
            "volumen_musica": round(self.var_vol_musica.get(), 2),
            "usar_sfx": bool(self.var_usar_sfx.get()),
            "volumen_sfx": round(self.var_vol_sfx.get(), 2),
        }
        with open(RUTA_CONFIG_VIDEO, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def al_cerrar(self):
        self.guardar_config()
        self.root.destroy()

    # --- GESTIÓN DE MANGAS, MODELOS Y AUDIO ---
    def refrescar_mangas(self):
        subcarpetas = sorted(
            [d for d in os.listdir(CARPETA_MANGAS) if os.path.isdir(os.path.join(CARPETA_MANGAS, d))],
            key=orden_natural,
        )
        self.combo_manga["values"] = subcarpetas
        if subcarpetas:
            if self.var_manga.get() not in subcarpetas:
                self.var_manga.set(subcarpetas[0])
            self.al_cambiar_manga()
        else:
            self.var_manga.set("")
            self.combo_pdf["values"] = []
            self.var_pdf.set("")
            self.var_info_origen.set(f"No se encontraron subcarpetas en '{CARPETA_MANGAS}'.")

    def al_cambiar_manga(self):
        manga = self.var_manga.get()
        if not manga:
            return
        carpeta = os.path.join(CARPETA_MANGAS, manga)
        archivos = os.listdir(carpeta)
        self.pdfs_actuales = sorted([f for f in archivos if f.lower().endswith(".pdf")], key=orden_natural)

        if self.pdfs_actuales:
            self.combo_pdf.config(state="readonly")
            self.combo_pdf["values"] = self.pdfs_actuales
            self.var_pdf.set(self.pdfs_actuales[0])
            self.al_cambiar_pdf()
        else:
            imgs = [f for f in archivos if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
            self.combo_pdf.config(state="disabled")
            self.combo_pdf["values"] = []
            self.var_pdf.set("(Imágenes sueltas)")
            self.total_paginas_actual = len(imgs)
            self.var_info_origen.set(f"Carpeta de imágenes sueltas: {len(imgs)} imágenes encontradas.")

    def al_cambiar_pdf(self):
        manga = self.var_manga.get()
        pdf = self.var_pdf.get()
        if not manga or not pdf or pdf == "(Imágenes sueltas)":
            return
        ruta_pdf = os.path.join(CARPETA_MANGAS, manga, pdf)
        try:
            with fitz.open(ruta_pdf) as doc:
                self.total_paginas_actual = len(doc)
            self.var_info_origen.set(f"PDF listo: {self.total_paginas_actual} páginas en total.")
        except Exception as e:
            self.var_info_origen.set(f"Error leyendo PDF: {e}")

    def agregar_modelo(self):
        modelo = self.var_nuevo_modelo.get().strip().replace("models/", "")
        if not modelo:
            return
        if modelo not in self.obtener_modelos_activos():
            self.lista_modelos.insert("end", modelo)
            self.guardar_config()
        self.var_nuevo_modelo.set("")

    def quitar_modelo(self):
        sel = self.lista_modelos.curselection()
        if sel:
            self.lista_modelos.delete(sel[0])
            self.guardar_config()

    def mover_modelo(self, delta):
        sel = self.lista_modelos.curselection()
        if not sel:
            return
        idx = sel[0]
        nuevo_idx = idx + delta
        if 0 <= nuevo_idx < self.lista_modelos.size():
            texto = self.lista_modelos.get(idx)
            self.lista_modelos.delete(idx)
            self.lista_modelos.insert(nuevo_idx, texto)
            self.lista_modelos.selection_set(nuevo_idx)
            self.guardar_config()

    def consultar_modelos_api(self):
        api_key = self.var_api_key.get().strip()
        if not api_key:
            messagebox.showwarning("API Key vacía", "Ingresa tu API Key antes de consultar los modelos.")
            return

        def _worker():
            try:
                self.log("Consultando modelos disponibles en tu API Key...")
                client = genai.Client(api_key=api_key)
                encontrados = []
                for m in client.models.list():
                    nombre = m.name.replace("models/", "")
                    if "gemini" in nombre.lower():
                        encontrados.append(nombre)
                encontrados = sorted(set(encontrados))
                if encontrados:
                    self.root.after(0, lambda: self.combo_add_modelo.config(values=encontrados))
                    self.log(f"Se cargaron {len(encontrados)} modelos en el desplegable: {', '.join(encontrados[:8])}...")
                else:
                    self.log("No se encontraron modelos Gemini en esta cuenta.")
            except Exception as e:
                self.log(f"Error consultando modelos: {e}")

        threading.Thread(target=_worker, daemon=True).start()

    def restaurar_prompt(self):
        self.txt_prompt.delete("1.0", "end")
        self.txt_prompt.insert("1.0", PROMPT_POR_DEFECTO)
        self.guardar_config()
        self.log("Prompt restaurado al valor por defecto.")

    def refrescar_musica(self):
        archivos = sorted(
            [f for f in os.listdir(CARPETA_PUBLIC_MUSICA) if f.lower().endswith((".mp3", ".wav", ".ogg"))],
            key=orden_natural,
        )
        opciones = ["Ninguna"] + archivos
        self.combo_musica["values"] = opciones
        if self.var_musica.get() not in opciones:
            self.var_musica.set("Ninguna")

    def importar_musica(self):
        ruta = filedialog.askopenfilename(
            title="Seleccionar canción de fondo",
            filetypes=[("Audio", "*.mp3 *.wav *.ogg"), ("Todos", "*.*")],
        )
        if not ruta:
            return
        nombre = os.path.basename(ruta)
        destino = os.path.join(CARPETA_PUBLIC_MUSICA, nombre)
        shutil.copy2(ruta, destino)
        self.refrescar_musica()
        self.var_musica.set(nombre)
        self.var_usar_musica.set(True)
        self.guardar_config()
        self.log(f"Canción importada: {nombre}")

    def refrescar_sfx(self):
        self.lista_sfx.delete(0, "end")
        for f in self.obtener_sfx_disponibles():
            if f != "ninguno":
                self.lista_sfx.insert("end", f)

    def agregar_sfx(self):
        rutas = filedialog.askopenfilenames(
            title="Seleccionar efectos de sonido (SFX)",
            filetypes=[("Audio", "*.mp3 *.wav *.ogg"), ("Todos", "*.*")],
        )
        if not rutas:
            return
        for ruta in rutas:
            nombre = os.path.basename(ruta)
            shutil.copy2(ruta, os.path.join(CARPETA_PUBLIC_SFX, nombre))
            self.log(f"SFX agregado: {nombre}")
        self.refrescar_sfx()

    def quitar_sfx(self):
        sel = self.lista_sfx.curselection()
        if not sel:
            return
        nombre = self.lista_sfx.get(sel[0])
        ruta = os.path.join(CARPETA_PUBLIC_SFX, nombre)
        if os.path.exists(ruta):
            os.remove(ruta)
        self.refrescar_sfx()
        self.log(f"SFX eliminado: {nombre}")

    # --- FLUJO PRINCIPAL: GENERAR ESCENAS ---
    def iniciar_generacion(self):
        if self.ocupado:
            return

        api_key = self.var_api_key.get().strip()
        if not api_key or api_key == "Poner API Aqui":
            messagebox.showerror("Falta API Key", "Ve a la pestaña '2. Gemini y Prompt' e ingresa tu API Key.")
            return

        modelos = self.obtener_modelos_activos()
        if not modelos:
            messagebox.showerror("Sin modelos", "Agrega al menos un modelo de Gemini en la pestaña '2. Gemini y Prompt'.")
            return

        manga = self.var_manga.get()
        if not manga:
            messagebox.showerror("Sin manga", "Selecciona una carpeta de manga válida.")
            return

        self.guardar_config()
        self.set_estado_botones(True)
        self.set_progreso(0, 100)

        params = {
            "api_key": api_key,
            "modelos": modelos,
            "prompt_base": self.txt_prompt.get("1.0", "end-1c"),
            "manga": manga,
            "pdf": self.var_pdf.get(),
            "pag_inicio": max(1, int(self.var_pag_inicio.get())),
            "num_escenas": max(1, int(self.var_num_escenas.get())),
            "voz": self.var_voz.get(),
            "velocidad": self.var_velocidad.get(),
            "sfx_disponibles": self.obtener_sfx_disponibles(),
        }

        threading.Thread(target=lambda: asyncio.run(self.ejecutar_pipeline(params)), daemon=True).start()

    async def ejecutar_pipeline(self, params):
        try:
            client = genai.Client(api_key=params["api_key"])
            carpeta_manga = os.path.join(CARPETA_MANGAS, params["manga"])

            # 1. Preparar imágenes
            if os.path.exists(CARPETA_PUBLIC_PROYECTO):
                shutil.rmtree(CARPETA_PUBLIC_PROYECTO)
            os.makedirs(CARPETA_PUBLIC_PROYECTO, exist_ok=True)

            imagenes = []
            inicio = params["pag_inicio"]
            cantidad = params["num_escenas"]

            if params["pdf"] and params["pdf"] != "(Imágenes sueltas)":
                ruta_pdf = os.path.join(carpeta_manga, params["pdf"])
                with fitz.open(ruta_pdf) as doc:
                    total = len(doc)
                    inicio = min(inicio, total)
                    fin = min(total, inicio + cantidad - 1)
                    self.log(f"Extrayendo páginas {inicio} a {fin} de '{params['pdf']}'...")
                    for num in range(inicio - 1, fin):
                        pix = doc.load_page(num).get_pixmap(dpi=150)
                        nombre_img = f"pag_{num + 1:03d}.jpg"
                        pix.save(os.path.join(CARPETA_PUBLIC_PROYECTO, nombre_img))
                        imagenes.append(nombre_img)
            else:
                archivos = sorted(
                    [f for f in os.listdir(carpeta_manga) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))],
                    key=orden_natural,
                )
                seleccion = archivos[inicio - 1 : inicio - 1 + cantidad]
                if not seleccion:
                    raise FileNotFoundError("No hay imágenes en el rango seleccionado.")
                self.log(f"Copiando {len(seleccion)} imágenes...")
                for i, nombre in enumerate(seleccion, inicio):
                    ext = os.path.splitext(nombre)[1].lower()
                    nuevo_nombre = f"pag_{i:03d}{ext}"
                    shutil.copy2(
                        os.path.join(carpeta_manga, nombre),
                        os.path.join(CARPETA_PUBLIC_PROYECTO, nuevo_nombre),
                    )
                    imagenes.append(nuevo_nombre)

            # 2. Analizar con Gemini + TTS
            guion = []
            contexto_previo = "Inicio de la historia."
            total_imgs = len(imagenes)
            self.set_progreso(0, total_imgs)

            for i, nombre_img in enumerate(imagenes, 1):
                self.log(f"Procesando [{i}/{total_imgs}]: {nombre_img}...")
                ruta_img = os.path.join(CARPETA_PUBLIC_PROYECTO, nombre_img)

                datos = self.analizar_pagina(
                    client,
                    ruta_img,
                    contexto_previo,
                    params["prompt_base"],
                    params["modelos"],
                    params["sfx_disponibles"],
                )

                texto = datos.get("texto", "").strip() or "La escena continúa en silencio."
                camara = datos.get("camara", "zoom_in_lento")
                if camara not in CAMARAS:
                    camara = "zoom_in_lento"

                sfx = datos.get("sfx", "ninguno")
                if sfx not in params["sfx_disponibles"]:
                    sfx = "ninguno"

                contexto_previo = texto

                nombre_voz = f"voz_{i:03d}.mp3"
                ruta_voz = os.path.join(CARPETA_PUBLIC_PROYECTO, nombre_voz)
                comunicador = edge_tts.Communicate(texto, params["voz"], rate=params["velocidad"])
                await comunicador.save(ruta_voz)
                duracion = round(MP3(ruta_voz).info.length, 2)

                guion.append(
                    {
                        "imagen": f"proyecto_actual/{nombre_img}",
                        "texto": texto,
                        "audio_voz": f"proyecto_actual/{nombre_voz}",
                        "duracion_seg": duracion,
                        "camara": camara,
                        "sfx": sfx,
                    }
                )
                self.set_progreso(i, total_imgs)

            with open(RUTA_JSON_SALIDA, "w", encoding="utf-8") as f:
                json.dump(guion, f, indent=2, ensure_ascii=False)

            self.log(f"¡Listo! Se generaron {len(guion)} escenas en '{RUTA_JSON_SALIDA}'.")
            self.root.after(0, lambda: messagebox.showinfo("Completado", f"Se generaron {len(guion)} escenas correctamente."))

        except Exception as e:
            self.log(f"ERROR: {e}")
            self.root.after(0, lambda err=str(e): messagebox.showerror("Error en generación", err))
        finally:
            self.set_estado_botones(False)

    def analizar_pagina(self, client, ruta_img, contexto_previo, prompt_base, modelos, sfx_disponibles):
        with Image.open(ruta_img) as im:
            img = im.copy()

        prompt = (
            prompt_base.replace("{contexto_previo}", contexto_previo)
            .replace("{CAMARAS}", str(CAMARAS))
            .replace("{SFX_DISPONIBLES}", str(sfx_disponibles))
        )

        for ronda in range(1, 4):
            for modelo in modelos:
                try:
                    resp = client.models.generate_content(
                        model=modelo,
                        contents=[img, prompt],
                        config={"response_mime_type": "application/json"},
                    )
                    datos = json.loads(resp.text)
                    if isinstance(datos, list) and len(datos) > 0:
                        datos = datos[0]
                    return datos
                except Exception as e:
                    err = str(e)
                    if "503" in err or "429" in err or "404" in err:
                        self.log(f"  [{modelo}] no disponible ({err[:65]}...). Probando siguiente...")
                        continue
                    raise e

            espera = ronda * 15
            self.log(f"  Todos los modelos ocupados (ronda {ronda}/3). Esperando {espera}s...")
            time.sleep(espera)

        raise RuntimeError("No se pudo conectar con ningún modelo de Gemini tras 3 rondas.")

    # --- REMOTION STUDIO (REACT) Y RENDERIZADO ---
    def abrir_remotion_studio(self):
        if not os.path.isdir(CARPETA_REMOTION):
            messagebox.showerror("Error", f"No se encontró la carpeta '{CARPETA_REMOTION}'.")
            return

        self.guardar_config()
        self.log("Abriendo Remotion Studio (npm run dev) en una consola aparte...")
        flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        subprocess.Popen(["cmd", "/k", "npm run dev"], cwd=CARPETA_REMOTION, creationflags=flags)

        def _abrir_nav():
            time.sleep(4)
            webbrowser.open("http://localhost:3000")

        threading.Thread(target=_abrir_nav, daemon=True).start()

    def iniciar_render(self):
        if self.ocupado:
            return
        if not os.path.exists(RUTA_JSON_SALIDA):
            messagebox.showwarning("Sin escenas", "Primero genera las escenas antes de renderizar.")
            return

        self.guardar_config()
        manga_limpio = re.sub(r"[^a-zA-Z0-9_-]", "_", self.var_manga.get() or "manga")
        inicio = self.var_pag_inicio.get()
        fin = inicio + self.var_num_escenas.get() - 1
        nombre_salida = f"out/tiktok_{manga_limpio}_p{inicio}-{fin}.mp4"

        self.set_estado_botones(True)
        self.set_progreso(0, 100)
        self.log(f"Iniciando renderizado de video: {CARPETA_REMOTION}/{nombre_salida}...")

        def _render_worker():
            try:
                comando = f'npx remotion render NarracionManga "{nombre_salida}"'
                proc = subprocess.Popen(
                    comando,
                    cwd=CARPETA_REMOTION,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                for linea in proc.stdout:
                    linea = linea.strip()
                    if linea:
                        self.log(f"[Remotion] {linea}")
                proc.wait()

                if proc.returncode == 0:
                    self.set_progreso(100, 100)
                    ruta_abs = os.path.abspath(os.path.join(CARPETA_REMOTION, nombre_salida))
                    self.log(f"¡Video renderizado con éxito! -> {ruta_abs}")
                    self.root.after(0, lambda: messagebox.showinfo("Render listo", f"Video guardado en:\n{ruta_abs}"))
                else:
                    raise RuntimeError(f"Remotion terminó con código de error {proc.returncode}")
            except Exception as e:
                self.log(f"ERROR al renderizar: {e}")
                self.root.after(0, lambda err=str(e): messagebox.showerror("Error al renderizar", err))
            finally:
                self.set_estado_botones(False)

        threading.Thread(target=_render_worker, daemon=True).start()


if __name__ == "__main__":
    root = tk.Tk()
    app = MangaStudioApp(root)
    root.mainloop()