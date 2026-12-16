import customtkinter as ctk
from PIL import Image
import subprocess
import threading
import requests
import ctypes
import random
import json
import io
import os
from mutagen.id3 import ID3
import pygame
from mutagen.mp3 import MP3
pygame.mixer.init()
duracion_total_seg = 0
offset_tiempo_seg = 0


os.chdir(os.path.dirname(os.path.abspath(__file__)))

app = ctk.CTk()
app.title("SYNC - Retro Music Studio")
app.geometry("1150x690")

MERINO = "#F5EEDD"
ROCK_BLUE = "#84B3CE"
VENICE_BLUE = "#16587B"

app.configure(fg_color=ROCK_BLUE)

reproduciendo = False
archivo_actual = None
mensaje_vacio = None
imagenes_memoria = []

def obtener_caratula_mp3(ruta_mp3, tamaño=(46, 46)):
    """Extrae la portada incrustada en un MP3 y devuelve un CTkImage."""
    try:
        tags = ID3(ruta_mp3)
        for clave in tags.keys():
            if clave.startswith("APIC"):
                datos = tags.get(clave).data
                if datos:
                    imagen = Image.open(io.BytesIO(datos)).convert("RGB")
                    caratula = ctk.CTkImage(light_image=imagen, size=tamaño)
                    imagenes_memoria.append(caratula)
                    return caratula
    except Exception:
        pass
    return None

def mci_comando(cmd):
    ctypes.windll.winmm.mciSendStringW(cmd, None, 0, None)
def mci_comando(cmd):
    buffer = ctypes.create_unicode_buffer(255)
    ctypes.windll.winmm.mciSendStringW(cmd, buffer, 254, None)
    return buffer.value

def actualizar_barra_tiempo():
    if reproduciendo and archivo_actual and not arrastrando_barra:
        try:
            pos_ms = pygame.mixer.music.get_pos()
            if pos_ms >= 0 and duracion_total_seg > 0:
                pos_actual_seg = offset_tiempo_seg + (pos_ms / 1000.0)
                progreso = min(pos_actual_seg / duracion_total_seg, 1.0)
                barra_tiempo.set(progreso)

                m_act, s_act = divmod(int(pos_actual_seg), 60)
                m_tot, s_tot = divmod(int(duracion_total_seg), 60)
                lbl_tiempo_actual.configure(text=f"{m_act}:{s_act:02d}")
                lbl_tiempo_total.configure(text=f"{m_tot}:{s_tot:02d}")

                if not pygame.mixer.music.get_busy() and pos_actual_seg >= duracion_total_seg - 1:
                    if modo_repetir:
                        reproducir_archivo(archivo_actual, lbl_titulo_repro.cget("text"), "Local Library")
                    else:
                        cambiar_pista(1)
        except Exception:
            pass
    app.after(500, actualizar_barra_tiempo)

def reproducir_archivo(ruta_mp3, titulo, fuente, img_caratula=None):
    global reproduciendo, archivo_actual, duracion_total_seg, offset_tiempo_seg
    if os.path.exists(ruta_mp3):
        ruta_abs = os.path.abspath(ruta_mp3)
        pygame.mixer.music.load(ruta_abs)
        pygame.mixer.music.set_volume(slider_vol.get() / 100.0)
        pygame.mixer.music.play()

        archivo_actual = ruta_abs
        reproduciendo = True
        offset_tiempo_seg = 0
        duracion_total_seg = MP3(ruta_abs).info.length

        barra_tiempo.set(0.0)
        lbl_tiempo_actual.configure(text="0:00")
        m_tot, s_tot = divmod(int(duracion_total_seg), 60)
        lbl_tiempo_total.configure(text=f"{m_tot}:{s_tot:02d}")

        btn_play_pausa.configure(text="❚❚")
        lbl_titulo_repro.configure(text=titulo[:40])
        lbl_artista_repro.configure(text=f"Playing • {fuente}")

        img_b = obtener_caratula_mp3(ruta_abs, (46, 46))
        if img_b:
            lbl_caratula_bottom.configure(image=img_b, text="")
        elif img_caratula:
            lbl_caratula_bottom.configure(image=img_caratula, text="")
app.focus()

def alternar_reproduccion():
    global reproduciendo
    if not archivo_actual:
        return
    if reproduciendo:
        pygame.mixer.music.pause()
        reproduciendo = False
        btn_play_pausa.configure(text="▶")
    else:
        pygame.mixer.music.unpause()
        reproduciendo = True
        btn_play_pausa.configure(text="❚❚")

menu_resultados = None
modo_aleatorio = False
modo_repetir = False

def alternar_aleatorio():
    global modo_aleatorio
    modo_aleatorio = not modo_aleatorio
    btn_shuffle.configure(text_color="#38bdf8" if modo_aleatorio else MERINO)

def alternar_repetir():
    global modo_repetir
    modo_repetir = not modo_repetir
    btn_repeat.configure(text_color="#38bdf8" if modo_repetir else MERINO)

def cambiar_pista(direccion):
    mp3s = [f for f in os.listdir(os.getcwd()) if f.lower().endswith(".mp3")]
    if not mp3s:
        return

    if modo_aleatorio and len(mp3s) > 1:
        elegida = random.choice(mp3s)
    else:
        nombre_actual = os.path.basename(archivo_actual) if archivo_actual else ""
        if nombre_actual in mp3s:
            idx = mp3s.index(nombre_actual)
            nuevo_idx = (idx + direccion) % len(mp3s)
            elegida = mp3s[nuevo_idx]
        else:
            elegida = mp3s[0]

    reproducir_archivo(elegida, os.path.splitext(elegida)[0], "Local Library")

def cerrar_menu_busqueda():
    global menu_resultados
    if menu_resultados and menu_resultados.winfo_exists():
        menu_resultados.destroy()

def iniciar_descarga_directa(consulta_o_url):
    cerrar_menu_busqueda()
    caja_busqueda.delete(0, "end")
    if mensaje_vacio and mensaje_vacio.winfo_exists():
        mensaje_vacio.destroy()

    es_spotify = "spotify.com" in consulta_o_url.lower()
    fuente = "Spotify" if es_spotify else "YouTube"
    consulta = consulta_o_url

    fila = ctk.CTkFrame(lista_transferencias, height=52, corner_radius=0, fg_color=MERINO, border_width=1, border_color="#e5dec9")
    fila.pack(fill="x", pady=0)
    fila.pack_propagate(False)

    lbl_mini_cover = ctk.CTkLabel(fila, text="🎵", width=36, height=36, fg_color="#d6cfc0", corner_radius=4, text_color=VENICE_BLUE)
    lbl_mini_cover.pack(side="left", padx=(8, 4))

    lbl_archivo = ctk.CTkLabel(fila, text=f"Buscando: {consulta[:32]}...", width=260, font=("Segoe UI", 11, "bold"), text_color="#374151", anchor="w")
    lbl_archivo.pack(side="left", padx=4)

    badge_frame = ctk.CTkFrame(fila, width=95, height=40, fg_color="transparent")
    badge_frame.pack(side="left", padx=8)
    badge_frame.pack_propagate(False)
    ctk.CTkLabel(badge_frame, text=fuente, width=72, height=22, corner_radius=11,
                 fg_color=VENICE_BLUE, text_color="white", font=("Segoe UI", 10, "bold")).place(relx=0.5, rely=0.5, anchor="center")

    lbl_estado = ctk.CTkLabel(fila, text="Connecting...", width=105, font=("Segoe UI", 11), text_color="#0284c7", anchor="w")
    lbl_estado.pack(side="left", padx=8)

    prog_frame = ctk.CTkFrame(fila, width=145, height=40, fg_color="transparent")
    prog_frame.pack(side="left", padx=8)
    prog_frame.pack_propagate(False)
    barra_fila = ctk.CTkProgressBar(prog_frame, width=130, height=6, progress_color=VENICE_BLUE, fg_color="#d6cfc0")
    barra_fila.set(0.15)
    barra_fila.place(relx=0.5, rely=0.5, anchor="center")

    lbl_vel = ctk.CTkLabel(fila, text="-- KB/s", width=95, font=("Segoe UI", 11), text_color="#6b7280", anchor="w")
    lbl_vel.pack(side="left", padx=8)

    lbl_tiempo = ctk.CTkLabel(fila, text="--:--", width=95, font=("Segoe UI", 11), text_color="#6b7280", anchor="w")
    lbl_tiempo.pack(side="left", padx=8)

    btn_play_fila = ctk.CTkButton(fila, text="▶ Play", width=85, height=26, corner_radius=6,
                                  fg_color="#d6cfc0", hover_color=ROCK_BLUE, text_color="#374151",
                                  font=("Segoe UI", 10, "bold"), state="disabled")
    btn_play_fila.pack(side="left", padx=8)

    def tarea_descarga():
        try:
            img_pequena = None
            img_grande = None

            if es_spotify:
                app.after(0, lambda: lbl_archivo.configure(text="Downloading from Spotify..."))
                app.after(0, lambda: lbl_estado.configure(text="Downloading"))
                app.after(0, lambda: barra_fila.set(0.5))
                antes = set(os.listdir(os.getcwd()))
                comando = ["py", "-m", "spotdl", "download", consulta, "--bitrate", "320k", "--format", "mp3"]
                res = subprocess.run(comando, creationflags=subprocess.CREATE_NO_WINDOW)
                despues = set(os.listdir(os.getcwd()))
                nuevos = [f for f in (despues - antes) if f.endswith(".mp3")]
                ruta_final = next(iter(nuevos), "")
                titulo_real = os.path.splitext(ruta_final) if ruta_final else "Canción Spotify"
            else:
                objetivo = consulta if consulta.startswith("http") else f"ytsearch1:{consulta}"
                info_proc = subprocess.run(
                    ["yt-dlp", objetivo, "--dump-json", "--no-playlist"],
                    capture_output=True, text=True, encoding="utf-8",
                    creationflags=subprocess.CREATE_NO_WINDOW
                )
                lineas_json = info_proc.stdout.strip().splitlines()
                datos = json.loads(next(iter(lineas_json)))
                titulo_real = datos.get("title", consulta)
                url_real = datos.get("webpage_url", objetivo)
                url_thumb = datos.get("thumbnail", "")
                dur = datos.get("duration", 0)
                mins, segs = divmod(int(dur), 60)
                duracion_str = f"{mins}:{segs:02d} min"

                if url_thumb:
                    try:
                        resp_img = requests.get(url_thumb, timeout=5)
                        pil_img = Image.open(io.BytesIO(resp_img.content))
                        img_pequena = ctk.CTkImage(light_image=pil_img, size=(36, 36))
                        img_grande = ctk.CTkImage(light_image=pil_img, size=(60, 60))
                        imagenes_memoria.extend([img_pequena, img_grande])
                        app.after(0, lambda: lbl_mini_cover.configure(image=img_pequena, text=""))
                    except Exception:
                        pass

                app.after(0, lambda: lbl_archivo.configure(text=f"{titulo_real[:35]}.mp3"))
                app.after(0, lambda: lbl_estado.configure(text="Downloading"))
                app.after(0, lambda: lbl_tiempo.configure(text=duracion_str))
                app.after(0, lambda: lbl_vel.configure(text="320 KB/s"))
                app.after(0, lambda: barra_fila.set(0.6))

                antes = set(os.listdir(os.getcwd()))
                comando = [
                    "yt-dlp", "-x", "--audio-format", "mp3", "--embed-thumbnail", "--audio-quality", "0",
                    "--no-playlist", "--postprocessor-args", "-ar 44100 -b:a 320k",
                    "-o", "%(title)s.%(ext)s", url_real
                ]
                res = subprocess.run(comando, creationflags=subprocess.CREATE_NO_WINDOW)
                despues = set(os.listdir(os.getcwd()))
                nuevos = [f for f in (despues - antes) if f.endswith(".mp3")]
                ruta_final = next(iter(nuevos), "")

            if res.returncode == 0 and ruta_final:
                app.after(0, lambda: barra_fila.set(1.0))
                historial_transfers.insert(0, (titulo_real, fuente, "Completed", ruta_final))
                app.after(0, lambda: lbl_estado.configure(text="Completed", text_color="#15803d"))
                app.after(0, lambda: lbl_vel.configure(text="Listo"))
                app.after(0, lambda: btn_play_fila.configure(
                    state="normal", fg_color=VENICE_BLUE, text_color="white",
                    command=lambda r=ruta_final, t=titulo_real, f=fuente, ig=img_grande: reproducir_archivo(r, t, f, ig)
                ))
                if not reproduciendo:
                    app.after(0, lambda: reproducir_archivo(ruta_final, titulo_real, fuente, img_grande))
            else:
                app.after(0, lambda: lbl_estado.configure(text="Error", text_color="#dc2626"))
        except Exception:
            app.after(0, lambda: lbl_estado.configure(text="Error de red", text_color="#dc2626"))

    threading.Thread(target=tarea_descarga, daemon=True).start()

# --- 1. BARRA SUPERIOR ---
barra_superior = ctk.CTkFrame(app, fg_color=ROCK_BLUE, height=90, corner_radius=0)
barra_superior.pack(side="top", fill="x")
barra_superior.pack_propagate(False)

barra_nav = ctk.CTkFrame(barra_superior, fg_color="transparent", height=38)
barra_nav.pack(fill="x", padx=15, pady=(6, 2))

if os.path.exists("assets/logo_sync.png"):
    img_logo = ctk.CTkImage(light_image=Image.open("assets/logo_sync.png"), size=(115, 28))
    ctk.CTkLabel(barra_nav, image=img_logo, text="").pack(side="left", padx=(0, 20))
else:
    ctk.CTkLabel(barra_nav, text="SYNC", font=("Segoe UI", 22, "bold"), text_color=VENICE_BLUE).pack(side="left", padx=(0, 20))
botones_pestanas = {}
descargas_activas = []  # Guarda el historial de descargas de esta sesión

biblioteca_cargada = False

historial_transfers = []

def cambiar_pestana(nombre_sel):
    global biblioteca_cargada
    for nom, btn in botones_pestanas.items():
        if nom == nombre_sel:
            btn.configure(fg_color=VENICE_BLUE, text_color="white")
        else:
            btn.configure(fg_color="transparent", text_color="#0f293a")

    cerrar_menu_busqueda()

    if nombre_sel == "Library":
        panel_visualizador.pack_forget()
        header_tabla.pack(fill="x", padx=15, pady=(5, 2))
        lista_transferencias.pack(fill="both", expand=True, padx=15, pady=(0, 10))
        if not biblioteca_cargada:
            for w in lista_transferencias.winfo_children():
                w.destroy()
            cargar_biblioteca_local()
            biblioteca_cargada = True

    elif nombre_sel == "Player":
        header_tabla.pack_forget()
        lista_transferencias.pack_forget()
        panel_visualizador.pack(fill="both", expand=True, padx=0, pady=0)
        if not lista_player_rapida.winfo_children():
            cargar_lista_player()

    elif nombre_sel == "Search":
        panel_visualizador.pack_forget()
        header_tabla.pack_forget()
        lista_transferencias.pack(fill="both", expand=True, padx=0, pady=0)
        biblioteca_cargada = False
        for w in lista_transferencias.winfo_children():
            w.destroy()

        card_search = ctk.CTkFrame(lista_transferencias, fg_color=ROCK_BLUE, corner_radius=12)
        card_search.pack(fill="x", padx=20, pady=(20, 14))

        ctk.CTkLabel(
            card_search, text="Discover & Download Music",
            font=("Segoe UI", 16, "bold"), text_color="#0f293a"
        ).pack(pady=(18, 4))
        ctk.CTkLabel(
            card_search,
            text="Type any artist, song or paste a YouTube / Spotify link above, or pick a quick mood:",
            font=("Segoe UI", 11), text_color="#0f293a"
        ).pack(pady=(0, 14))

        fila_chips = ctk.CTkFrame(card_search, fg_color="transparent")
        fila_chips.pack(pady=(0, 18))

        generos = ["Top Hits 2026", "Lo-Fi Beats", "Latin Hits", "Synthwave Retro", "Chill Acoustic"]
        for gen in generos:
            ctk.CTkButton(
                fila_chips, text=gen, height=28, corner_radius=14,
                fg_color=VENICE_BLUE, hover_color="#0f3d56", text_color=MERINO,
                font=("Segoe UI", 11, "bold"),
                command=lambda g=gen: (caja_busqueda.delete(0, "end"), caja_busqueda.insert(0, g), procesar_busqueda())
            ).pack(side="left", padx=5)

        grid_albumes = ctk.CTkFrame(lista_transferencias, fg_color="transparent")
        grid_albumes.pack(fill="x", padx=20, pady=(4, 20))

        mp3s = [f for f in os.listdir(os.getcwd()) if f.lower().endswith(".mp3")]
        vistos = set()
        tarjetas = []
        for archivo in mp3s:
            artista = os.path.splitext(archivo)[0].split("-")[0].strip()
            album = "Single"
            try:
                tags = ID3(archivo)
                if "TPE1" in tags and str(tags["TPE1"]).strip():
                    # Tomar solo el artista principal antes de "/" para no repetir el mismo álbum
                    artista = str(tags["TPE1"]).split("/")[0].strip()
                if "TALB" in tags and str(tags["TALB"]).strip():
                    album = str(tags["TALB"]).strip()
            except Exception:
                pass
            clave = (artista.lower(), album.lower())
            if clave not in vistos:
                vistos.add(clave)
                tarjetas.append((archivo, artista, album))

                columnas = 5
        for idx, (archivo, artista, album) in enumerate(tarjetas[:15]):
            fila_g, col_g = divmod(idx, columnas)
            tile = ctk.CTkFrame(grid_albumes, fg_color=ROCK_BLUE, corner_radius=10, width=148, height=192)
            tile.grid(row=fila_g, column=col_g, padx=8, pady=8, sticky="n")
            tile.pack_propagate(False)

            caja_cover = ctk.CTkFrame(tile, width=128, height=128, corner_radius=8, fg_color=VENICE_BLUE)
            caja_cover.pack(padx=10, pady=(10, 6))
            caja_cover.pack_propagate(False)

            img_alb = obtener_caratula_mp3(archivo, (128, 128))
            btn_cover = ctk.CTkButton(
                caja_cover, text="" if img_alb else "♪", image=img_alb,
                width=128, height=128, corner_radius=8,
                fg_color=VENICE_BLUE, hover_color="#0f3d56", text_color=MERINO,
                font=("Segoe UI", 28, "bold"),
                command=lambda a=artista: (caja_busqueda.delete(0, "end"), caja_busqueda.insert(0, a), procesar_busqueda())
            )
            btn_cover.pack(fill="both", expand=True)

            ctk.CTkLabel(
                tile, text=artista[:20], font=("Segoe UI", 10, "bold"),
                text_color="#0f293a", anchor="w", width=128
            ).pack(padx=10, pady=(0, 0))
            ctk.CTkLabel(
                tile, text=album[:22], font=("Segoe UI", 9),
                text_color=VENICE_BLUE, anchor="w", width=128
            ).pack(padx=10, pady=(0, 8))

            ctk.CTkLabel(
                tile, text=artista[:20], font=("Segoe UI", 10, "bold"),
                text_color="#0f293a", anchor="w", width=128
            ).pack(padx=10, pady=(0, 0))
            ctk.CTkLabel(
                tile, text=album[:22], font=("Segoe UI", 9),
                text_color=VENICE_BLUE, anchor="w", width=128
            ).pack(padx=10, pady=(0, 8))

    elif nombre_sel == "Transfers":
        panel_visualizador.pack_forget()
        lista_transferencias.pack_forget()
        header_tabla.pack(fill="x", padx=0, pady=0)
        lista_transferencias.pack(fill="both", expand=True, padx=0, pady=0)
        biblioteca_cargada = False
        for w in lista_transferencias.winfo_children():
            w.destroy()

        card_tr = ctk.CTkFrame(lista_transferencias, fg_color=ROCK_BLUE, corner_radius=12)
        card_tr.pack(fill="x", padx=20, pady=25)
        ctk.CTkLabel(
            card_tr, text="Active Transfer Queue",
            font=("Segoe UI", 15, "bold"), text_color="#0f293a"
        ).pack(pady=(18, 4))
        ctk.CTkLabel(
            card_tr,
            text="Your new downloads will appear in real time right here. All completed tracks are saved in your Library.",
            font=("Segoe UI", 11), text_color="#0f293a"
        ).pack(pady=(0, 14))
        ctk.CTkButton(
            card_tr, text="Open Local Library →", height=30, corner_radius=15,
            fg_color=VENICE_BLUE, hover_color="#0f3d56", text_color=MERINO,
            font=("Segoe UI", 11, "bold"),
            command=lambda: cambiar_pestana("Library")
        ).pack(pady=(0, 18))

for nombre in ["Library", "Player", "Search", "Transfers"]:
    es_activa = (nombre == "Library")
    btn_tab = ctk.CTkButton(
        barra_nav, text=nombre, width=85, height=28, corner_radius=14,
        fg_color=VENICE_BLUE if es_activa else "transparent",
        text_color="white" if es_activa else "#0f293a",
        hover_color="#236b91", font=("Segoe UI", 12, "bold"),
        command=lambda n=nombre: cambiar_pestana(n)
    )
    btn_tab.pack(side="left", padx=5)
    botones_pestanas[nombre] = btn_tab
def procesar_busqueda(event=None):
    texto = caja_busqueda.get().strip()
    if not texto:
        return

    # Si es un enlace directo (YouTube o Spotify), descargar al instante
    if texto.startswith("http"):
        iniciar_descarga_directa(texto)
        return

    # Si es texto (nombre de artista o canción), buscar 6 opciones y desplegarlas
    cerrar_menu_busqueda()
    global menu_resultados
    menu_resultados = ctk.CTkFrame(app, width=540, height=230, corner_radius=12, fg_color=MERINO, border_width=2, border_color=VENICE_BLUE)
    menu_resultados.place(x=100, y=85)
    menu_resultados.pack_propagate(False)

    lbl_cargando = ctk.CTkLabel(menu_resultados, text=f"🔍 Searching songs for '{texto}'...", font=("Segoe UI", 12, "bold"), text_color=VENICE_BLUE)
    lbl_cargando.pack(pady=80)

    def buscar_opciones():
        try:
            proc = subprocess.run(
                ["yt-dlp", f"ytsearch6:{texto}", "--dump-json", "--flat-playlist", "--no-playlist"],
                capture_output=True, text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW
            )
            lineas = proc.stdout.strip().splitlines()
            opciones = []
            for lin in lineas:
                d = json.loads(lin)
                t = d.get("title", "Unknown")
                u = d.get("url") or f"https://youtube.com{d.get('id')}"
                dur = d.get("duration")
                if dur:
                    m, s = divmod(int(dur), 60)
                    t_str = f"{m}:{s:02d}"
                else:
                    t_str = "--:--"
                opciones.append((t, u, t_str))

            def dibujar_opciones():
                if not menu_resultados or not menu_resultados.winfo_exists():
                    return
                lbl_cargando.destroy()

                # Encabezado del desplegable con botón cerrar (X)
                top_menu = ctk.CTkFrame(menu_resultados, height=28, fg_color=VENICE_BLUE, corner_radius=0)
                top_menu.pack(fill="x")
                ctk.CTkLabel(top_menu, text=f" Results for: {texto}", font=("Segoe UI", 11, "bold"), text_color="white").pack(side="left", padx=8)
                ctk.CTkButton(top_menu, text="✕", width=26, height=22, fg_color="transparent", hover_color="#dc2626", text_color="white", command=cerrar_menu_busqueda).pack(side="right", padx=4)

                scroll_ops = ctk.CTkScrollableFrame(menu_resultados, fg_color=MERINO, corner_radius=0)
                scroll_ops.pack(fill="both", expand=True, padx=2, pady=2)

                if not opciones:
                    ctk.CTkLabel(scroll_ops, text="No results found.", text_color="#6b7280").pack(pady=30)
                    return

                for tit, link, tiempo in opciones:
                    btn_op = ctk.CTkButton(
                        scroll_ops, text=f"🎵  {tit[:52]}   ({tiempo})", anchor="w",
                        height=30, corner_radius=6, fg_color="transparent",
                        hover_color=ROCK_BLUE, text_color="#1f2937", font=("Segoe UI", 11, "bold"),
                        command=lambda url_elegida=link: iniciar_descarga_directa(url_elegida)
                    )
                    btn_op.pack(fill="x", pady=1, padx=4)

            app.after(0, dibujar_opciones)
        except Exception:
            app.after(0, cerrar_menu_busqueda)

    threading.Thread(target=buscar_opciones, daemon=True).start()

barra_busqueda = ctk.CTkFrame(barra_superior, fg_color="transparent", height=38)
barra_busqueda.pack(fill="x", padx=(100, 15), pady=(2, 6))

# Contenedor redondeado color Merino que agrupa el texto y el botón circular de lupa
caja_busqueda = ctk.CTkEntry(
    barra_busqueda, placeholder_text="🔗 Search song or paste link",
    width=420, height=34, corner_radius=17, fg_color=MERINO, bg_color=ROCK_BLUE,
    border_width=0, text_color="#1f2937", font=("Segoe UI", 12)
)
caja_busqueda.pack(side="left", padx=(0, 6))
caja_busqueda.bind("<Return>", procesar_busqueda)
temporizador_busqueda = None

def al_escribir_busqueda(event):
    global temporizador_busqueda
    # Si presionó Enter o flechas, no duplicar
    if event.keysym in ("Return", "Up", "Down", "Left", "Right"):
        return
    if temporizador_busqueda:
        app.after_cancel(temporizador_busqueda)

    texto_actual = caja_busqueda.get().strip()
    if len(texto_actual) < 3:
        cerrar_menu_busqueda()
        return

    # Si es un enlace http, no desplegar búsqueda automática (esperar Enter o clic)
    if texto_actual.startswith("http"):
        cerrar_menu_busqueda()
        return

    # Esperar 700ms después de la última letra escrita para buscar en vivo
    temporizador_busqueda = app.after(700, procesar_busqueda)

caja_busqueda.bind("<KeyRelease>", al_escribir_busqueda)

img_lupa = ctk.CTkImage(light_image=Image.open("assets/lupa.png"), size=(14, 14)) if os.path.exists("assets/lupa.png") else None

btn_lupa = ctk.CTkButton(
    barra_busqueda, text="" if img_lupa else "⌕", image=img_lupa,
    width=34, height=34, corner_radius=17,
    fg_color=VENICE_BLUE, bg_color=ROCK_BLUE, hover_color="#236b91", text_color="white",
    font=("Segoe UI", 16, "bold"), command=procesar_busqueda
)
btn_lupa.pack(side="left", padx=(0, 12))

botones_top = [
    ("↓  Download", procesar_busqueda),
    ("◫  Folder", lambda: os.startfile(os.getcwd())),
    ("⌫  Clear", lambda: [w.destroy() for w in lista_transferencias.winfo_children()])
]

for texto_btn, accion_btn in botones_top:
    ctk.CTkButton(
        barra_busqueda, text=texto_btn, width=102, height=34, corner_radius=17,
        fg_color=VENICE_BLUE, bg_color=ROCK_BLUE, hover_color="#236b91", text_color=MERINO,
        font=("Segoe UI", 12, "bold"), command=accion_btn
    ).pack(side="left", padx=5)

    #--- 2. REPRODUCTOR INFERIOR ---
contenedor_bottom = ctk.CTkFrame(app, height=92, corner_radius=0, fg_color=MERINO)
contenedor_bottom.pack(side="bottom", fill="x")

# Fondo izquierdo Rock Blue para continuar el panel lateral sin cortes
ctk.CTkFrame(contenedor_bottom, width=100, height=92, corner_radius=0, fg_color=ROCK_BLUE).place(x=0, y=0)

# Cuerpo del reproductor en Venice Blue con esquinas superiores redondeadas
barra_bottom = ctk.CTkFrame(contenedor_bottom, height=92, corner_radius=24, fg_color=VENICE_BLUE)
barra_bottom.pack(fill="both", expand=True)

# Tapamos la esquina superior izquierda (para que sea recta) y las dos inferiores
ctk.CTkFrame(barra_bottom, width=30, height=30, corner_radius=0, fg_color=VENICE_BLUE).place(x=0, y=0)
ctk.CTkFrame(barra_bottom, width=30, height=30, corner_radius=0, fg_color=VENICE_BLUE).place(relx=0.0, rely=1.0, anchor="sw")
ctk.CTkFrame(barra_bottom, width=30, height=30, corner_radius=0, fg_color=VENICE_BLUE).place(relx=1.0, rely=1.0, anchor="se")

barra_bottom.configure(fg_color=VENICE_BLUE)
frame_repro = ctk.CTkFrame(barra_bottom, fg_color=VENICE_BLUE, corner_radius=0)
frame_repro.place(x=0, y=0, relwidth=1.0, relheight=1.0)
frame_repro.place(x=15, rely=0.5, anchor="w", relwidth=0.96)
frame_repro.pack_propagate(False)

# --- NIVEL SUPERIOR: BARRA DE TIEMPO ARRASTRABLE DE LADO A LADO ---
fila_tiempo = ctk.CTkFrame(frame_repro, fg_color="transparent", height=20)
fila_tiempo.pack(fill="x", pady=(4, 2))

lbl_tiempo_actual = ctk.CTkLabel(fila_tiempo, text="0:00", font=("Segoe UI", 10, "bold"), text_color=MERINO, width=36)
lbl_tiempo_actual.pack(side="left", padx=(2, 6))

arrastrando_barra = False

def al_arrastrar_tiempo(valor):
    global arrastrando_barra
    arrastrando_barra = True
    if archivo_actual and duracion_total_seg > 0:
        pos_seg = int(float(valor) * duracion_total_seg)
        m, s = divmod(pos_seg, 60)
        lbl_tiempo_actual.configure(text=f"{m}:{s:02d}")

def soltar_barra_tiempo(event):
    global arrastrando_barra, offset_tiempo_seg
    if archivo_actual and duracion_total_seg > 0:
        nuevo_seg = barra_tiempo.get() * duracion_total_seg
        offset_tiempo_seg = nuevo_seg
        pygame.mixer.music.play(start=nuevo_seg)
        if not reproduciendo:
            pygame.mixer.music.pause()
    arrastrando_barra = False

barra_tiempo = ctk.CTkSlider(
    fila_tiempo, from_=0, to=1, height=12,
    fg_color="#0f3d56", progress_color=MERINO, button_color=MERINO, button_hover_color="white",
    button_length=10, command=al_arrastrar_tiempo
)
barra_tiempo.set(0.0)
barra_tiempo.pack(side="left", fill="x", expand=True)
barra_tiempo.bind("<ButtonRelease-1>", soltar_barra_tiempo)

lbl_tiempo_total = ctk.CTkLabel(fila_tiempo, text="0:00", font=("Segoe UI", 10, "bold"), text_color=MERINO, width=36)
lbl_tiempo_total.pack(side="right", padx=(6, 2))

# --- NIVEL INFERIOR: 3 COLUMNAS (IZQUIERDA: INFO | CENTRO: CONTROLES | DERECHA: VOLUMEN) ---
fila_controles = ctk.CTkFrame(frame_repro, fg_color="transparent", height=54)
fila_controles.pack(fill="both", expand=True)

zona_izq = ctk.CTkFrame(fila_controles, fg_color="transparent", width=280)
zona_izq.pack(side="left", fill="y")
zona_izq.pack_propagate(False)

lbl_caratula_bottom = ctk.CTkLabel(zona_izq, text="🎵", width=46, height=46, fg_color="#0f3d56", corner_radius=6, text_color=MERINO)
lbl_caratula_bottom.pack(side="left", padx=(2, 10), pady=4)

info_cancion = ctk.CTkFrame(zona_izq, fg_color="transparent")
info_cancion.pack(side="left", fill="both", expand=True, pady=6)

lbl_titulo_repro = ctk.CTkLabel(info_cancion, text="No active playback", font=("Segoe UI", 12, "bold"), text_color=MERINO, anchor="w")
lbl_titulo_repro.pack(fill="x")

lbl_artista_repro = ctk.CTkLabel(info_cancion, text="Download or select a track", font=("Segoe UI", 10), text_color="#bae6fd", anchor="w")
lbl_artista_repro.pack(fill="x")

zona_centro = ctk.CTkFrame(fila_controles, fg_color="transparent")
zona_centro.place(relx=0.5, rely=0.5, anchor="center")

estilo_ctrl = {"width": 32, "height": 32, "corner_radius": 16, "fg_color": "transparent", "hover_color": "#236b91", "text_color": MERINO, "font": ("Segoe UI", 14, "bold")}

btn_shuffle = ctk.CTkButton(zona_centro, text="🔀", command=alternar_aleatorio, **estilo_ctrl)
btn_shuffle.pack(side="left", padx=6)

ctk.CTkButton(zona_centro, text="⏮", command=lambda: cambiar_pista(-1), **estilo_ctrl).pack(side="left", padx=6)

btn_play_pausa = ctk.CTkButton(
    zona_centro, text="▶", width=36, height=36, corner_radius=18,
    fg_color=MERINO, hover_color="#e6dec8", text_color=VENICE_BLUE,
    font=("Segoe UI", 13, "bold"), command=alternar_reproduccion
)
btn_play_pausa.pack(side="left", padx=10)

ctk.CTkButton(zona_centro, text="⏭", command=lambda: cambiar_pista(1), **estilo_ctrl).pack(side="left", padx=6)

btn_repeat = ctk.CTkButton(zona_centro, text="🔁", command=alternar_repetir, **estilo_ctrl)
btn_repeat.pack(side="left", padx=6)

zona_der = ctk.CTkFrame(fila_controles, fg_color="transparent", width=180)
zona_der.pack(side="right", fill="y", padx=(0, 8))
zona_der.pack_propagate(False)

silenciado = False
volumen_previo = 80

def cambiar_volumen(val):
    global silenciado
    vol_mci = int(float(val) * 10)
    pygame.mixer.music.set_volume(float(val) / 100.0)
    if float(val) == 0:
        btn_mute.configure(text="🔇")
        silenciado = True
    else:
        btn_mute.configure(text="🔊")
        silenciado = False

def alternar_mute():
    global silenciado, volumen_previo
    if not silenciado:
        volumen_previo = slider_vol.get()
        slider_vol.set(0)
        cambiar_volumen(0)
    else:
        restaurar = volumen_previo if volumen_previo > 5 else 80
        slider_vol.set(restaurar)
        cambiar_volumen(restaurar)

slider_vol = ctk.CTkSlider(
    zona_der, from_=0, to=100, width=105, height=12,
    fg_color="#0f3d56", progress_color=MERINO, button_color=MERINO, button_hover_color="white",
    button_length=10, command=cambiar_volumen
)
slider_vol.set(80)
slider_vol.pack(side="right", padx=(4, 4), pady=18)

btn_mute = ctk.CTkButton(
    zona_der, text="🔊", width=28, height=28, corner_radius=14,
    fg_color="transparent", hover_color="#236b91", text_color=MERINO,
    font=("Segoe UI", 13), command=alternar_mute
)
btn_mute.pack(side="right", pady=12)

#--- 3. PANEL LATERAL IZQUIERDO ---

panel_izq = ctk.CTkFrame(app, fg_color=ROCK_BLUE, width=100, corner_radius=0, border_width=0)
panel_izq.pack(side="left", fill="y")
panel_izq.pack_propagate(False)
frame_onda = ctk.CTkFrame(panel_izq, width=78, height=56, fg_color="transparent")
frame_onda.pack(pady=(150, 25), anchor="center")
frame_onda.pack_propagate(False)

alturas_base = tuple(14 + (i % 5) * 8 for i in range(15))
barras_onda = []

for i in range(15):
    b = ctk.CTkFrame(frame_onda, width=3, height=alturas_base[i], corner_radius=2, fg_color=VENICE_BLUE)
    b.place(x=2 + i * 5, rely=0.5, anchor="w")
    barras_onda.append(b)

def animar_onda():
    for i, b in enumerate(barras_onda):
        base = alturas_base[i]
        alto_actual = max(6, min(52, base + random.randint(-12, 14))) if reproduciendo else base
        b.configure(height=alto_actual)
    app.after(90, animar_onda)

animar_onda()
# --- INDICADOR ONLINE / OFFLINE EN VIVO ---
def verificar_conexion():
    def tarea_red():
        try:
            requests.get("https://google.com", timeout=3)
            app.after(0, lambda: lbl_online.configure(text="● Online", text_color="#065f46"))
        except Exception:
            app.after(0, lambda: lbl_online.configure(text="● Offline", text_color="#991b1b"))
        app.after(15000, verificar_conexion)

    threading.Thread(target=tarea_red, daemon=True).start()

app.after(1500, verificar_conexion)

# --- ACCIÓN BOTE DE BASURA (Limpiar lista visual) ---
def limpiar_lista_visual():
    for widget in lista_transferencias.winfo_children():
        widget.destroy()
    lbl_vacio_nuevo = ctk.CTkLabel(
        lista_transferencias,
        text="List cleared. Click 'Library' above to view your saved songs again.",
        font=("Segoe UI", 12), text_color="#78716c"
    )
    lbl_vacio_nuevo.pack(pady=80)

# --- ACCIÓN ENGRANE DE AJUSTES (Ventana flotante de configuración) ---
def abrir_ajustes():
    ventana_cfg = ctk.CTkToplevel(app)
    ventana_cfg.title("Ajustes - SYNC Studio")
    ventana_cfg.geometry("420x250")
    ventana_cfg.configure(fg_color=MERINO)
    ventana_cfg.resizable(False, False)
    ventana_cfg.attributes("-topmost", True)

    ctk.CTkLabel(ventana_cfg, text="⚙ CONFIGURATION", font=("Segoe UI", 15, "bold"), text_color=VENICE_BLUE).pack(pady=(18, 6))
    ctk.CTkLabel(ventana_cfg, text="Audio quality: MP3 • 44.1 kHz • 320 kbps CBR", font=("Segoe UI", 11, "bold"), text_color="#374151").pack(pady=2)
    ctk.CTkLabel(ventana_cfg, text=f"Current folder:\n{os.getcwd()}", font=("Segoe UI", 10), text_color="#6b7280", wraplength=380).pack(pady=10)

    def cambiar_carpeta():
        nueva_ruta = ctk.filedialog.askdirectory()
        if nueva_ruta:
            os.chdir(nueva_ruta)
            ventana_cfg.destroy()
            for w in lista_transferencias.winfo_children():
                w.destroy()
            cargar_biblioteca_local()

    ctk.CTkButton(
        ventana_cfg, text="📁 Change download folder", width=220, height=34, corner_radius=8,
        fg_color=VENICE_BLUE, hover_color="#236b91", text_color="white", font=("Segoe UI", 11, "bold"),
        command=cambiar_carpeta
    ).pack(pady=10)

# --- ICONOS ANCLADOS AL BORDE INFERIOR DEL PANEL IZQUIERDO ---
ctk.CTkButton(
    panel_izq, text="⚙", width=40, height=36, corner_radius=8,
    fg_color="transparent", hover_color="#73a1bd", text_color=VENICE_BLUE,
    font=("Segoe UI", 19), command=abrir_ajustes
).pack(side="bottom", pady=(2, 12), anchor="center")

ctk.CTkButton(
    panel_izq, text="🗑", width=40, height=36, corner_radius=8,
    fg_color="transparent", hover_color="#73a1bd", text_color=VENICE_BLUE,
    font=("Segoe UI", 18), command=limpiar_lista_visual
).pack(side="bottom", pady=2, anchor="center")

lbl_online = ctk.CTkLabel(
    panel_izq, text="● Online", font=("Segoe UI", 11, "bold"),
    text_color="#065f46"
)
lbl_online.pack(side="bottom", pady=(10, 6), anchor="center")

#--- 4. ÁREA CENTRAL DE TRANSFERENCIAS ---

area_central = ctk.CTkFrame(app, corner_radius=0, border_width=0, fg_color=MERINO)
area_central.pack(side="right", fill="both", expand=True)
header_tabla = ctk.CTkFrame(area_central, height=34, corner_radius=0, fg_color=VENICE_BLUE)
header_tabla.pack(fill="x", padx=0, pady=0)
header_tabla.pack_propagate(False)
columnas = [
    ("File", 310, "w"), ("Source", 105, "center"), ("Status", 105, "center"),
    ("Progress", 150, "center"), ("Size", 95, "center"), ("Duration", 95, "center"), ("Play", 95, "center")
]

for titulo_col, ancho_col, alineacion in columnas:
    ctk.CTkLabel(
        header_tabla, text=titulo_col, width=ancho_col,
        font=("Segoe UI", 11, "bold"), text_color="white", anchor=alineacion
    ).pack(side="left", padx=6)
lista_transferencias = ctk.CTkScrollableFrame(area_central, fg_color=MERINO, corner_radius=0)
lista_transferencias.pack(fill="both", expand=True)
mensaje_vacio = ctk.CTkLabel(
lista_transferencias,
text="Type the name of a song or paste a link in the top bar and press Enter...",
font=("Segoe UI", 12), text_color="#78716c"
)
mensaje_vacio.pack(pady=80)
import math
import numpy as np
import soundcard as sc

# --- CONTENEDOR DE LA PESTAÑA PLAYER (VISUALIZADOR REACTIVO AL AUDIO) ---
# --- CONTENEDOR DE LA PESTAÑA PLAYER (VISUALIZADOR + LISTA RÁPIDA) ---
panel_visualizador = ctk.CTkFrame(area_central, fg_color="#0d3b54", corner_radius=0)

barra_vis_top = ctk.CTkFrame(panel_visualizador, height=38, fg_color=VENICE_BLUE, corner_radius=0)
barra_vis_top.pack(fill="x", padx=0, pady=0)

estilo_vis_actual = "Cyber Wave"
paleta_vis_actual = "SYNC Retro"

estilos_vis = ["Cyber Wave", "DiffGrowth", "Spectrum Ring", "Harmonic Grid"]
paletas_vis = {
    "SYNC Retro":    ["#F5EEDD", "#84B3CE", "#38bdf8"],
    "Neon Purple":   ["#a855f7", "#6366f1", "#38bdf8"],
    "Emerald Pulse": ["#10b981", "#34d399", "#F5EEDD"],
    "Sunset Fire":   ["#f43f5e", "#fb923c", "#facc15"]
}

def cambiar_estilo_vis(nuevo):
    global estilo_vis_actual
    estilo_vis_actual = nuevo

def cambiar_paleta_vis(nueva):
    global paleta_vis_actual
    paleta_vis_actual = nueva

ctk.CTkLabel(barra_vis_top, text="⚡ VISUALIZER", font=("Segoe UI", 11, "bold"), text_color=MERINO).pack(side="left", padx=14)

menu_estilo = ctk.CTkOptionMenu(
    barra_vis_top, values=estilos_vis, width=135, height=26,
    fg_color="#0a293b", button_color="#16587B", text_color=MERINO,
    font=("Segoe UI", 11, "bold"), command=cambiar_estilo_vis
)
menu_estilo.pack(side="left", padx=6)

menu_color = ctk.CTkOptionMenu(
    barra_vis_top, values=list(paletas_vis.keys()), width=135, height=26,
    fg_color="#0a293b", button_color="#16587B", text_color=MERINO,
    font=("Segoe UI", 11, "bold"), command=cambiar_paleta_vis
)
menu_color.pack(side="left", padx=6)

# Lienzo del visualizador en azul oscuro (ocupa la mitad superior)
canvas_vis = ctk.CTkCanvas(panel_visualizador, bg="#0d3b54", height=240, highlightthickness=0)
canvas_vis.pack(fill="x", padx=0, pady=0)

# --- LISTA DE CANCIONES GUARDADAS DEBAJO DEL VISUALIZADOR ---
lista_player_visible = True

def alternar_lista_player():
    global lista_player_visible
    if lista_player_visible:
        lista_player_rapida.pack_forget()
        canvas_vis.pack_configure(fill="both", expand=True)
        btn_toggle_lista.configure(text="▲ Show Tracks")
        lista_player_visible = False
    else:
        canvas_vis.pack_configure(fill="x", expand=False)
        lista_player_rapida.pack(fill="both", expand=True)
        btn_toggle_lista.configure(text="▼ Hide Tracks")
        lista_player_visible = True

barra_sub_lista = ctk.CTkFrame(
    panel_visualizador, height=32, fg_color=VENICE_BLUE,
    bg_color="#0d3b54", corner_radius=12
)
barra_sub_lista.pack(fill="x", padx=8, pady=(0, 6))
barra_sub_lista.pack_propagate(False)
ctk.CTkLabel(barra_sub_lista, text="  SAVED TRACKS — CLICK TO PLAY", font=("Segoe UI", 10, "bold"), text_color=MERINO).pack(side="left", padx=10)

btn_toggle_lista = ctk.CTkButton(
    barra_sub_lista, text="▼ Hide Tracks", width=95, height=20, corner_radius=6,
    fg_color="#0a293b", hover_color="#236b91", text_color=MERINO, font=("Segoe UI", 10, "bold"),
    command=alternar_lista_player
)
btn_toggle_lista.pack(side="right", padx=12, pady=4)

lista_player_rapida = ctk.CTkScrollableFrame(panel_visualizador, fg_color=MERINO, corner_radius=0)
lista_player_rapida.pack(fill="both", expand=True)

def cargar_lista_player():
    for w in lista_player_rapida.winfo_children():
        w.destroy()
    mp3s = [f for f in os.listdir(os.getcwd()) if f.lower().endswith(".mp3")]
    if not mp3s:
        ctk.CTkLabel(lista_player_rapida, text="No saved songs yet.", font=("Segoe UI", 11), text_color="#6b7280").pack(pady=20)
        return
    for archivo in mp3s:
        fila_p = ctk.CTkFrame(lista_player_rapida, height=38, fg_color="white", corner_radius=6)
        fila_p.pack(fill="x", padx=10, pady=2)
        fila_p.pack_propagate(False)

        img_p = obtener_caratula_mp3(archivo, (28, 28))
        lbl_c = ctk.CTkLabel(fila_p, text="" if img_p else "🎵", image=img_p, width=28, height=28, fg_color=ROCK_BLUE, corner_radius=4)
        lbl_c.pack(side="left", padx=(8, 10))

        tit_limpio = os.path.splitext(archivo)[0]
        ctk.CTkLabel(fila_p, text=tit_limpio[:55], font=("Segoe UI", 11, "bold"), text_color="#1f2937", anchor="w").pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            fila_p, text="▶ Play", width=75, height=24, corner_radius=12,
            fg_color=VENICE_BLUE, hover_color="#236b91", text_color=MERINO, font=("Segoe UI", 10, "bold"),
            command=lambda r=archivo, t=tit_limpio: reproducir_archivo(r, t, "Local Library")
        ).pack(side="right", padx=10)
nivel_audio_bajos = 0.1
bandas_audio = np.zeros(32)
angulo_rotacion = 0.0
audio_capturado_vivo = False

def capturar_audio_sistema():
    global nivel_audio_bajos, bandas_audio, audio_capturado_vivo
    try:
        import ctypes
        ctypes.windll.ole32.CoInitialize(None)
    except Exception:
        pass
    try:
        altavoz = sc.default_speaker()
        mic_loopback = sc.get_microphone(id=str(altavoz.id), include_loopback=True)
        pico_dinamico = 1.0
        with mic_loopback.recorder(samplerate=44100, channels=1, blocksize=1024) as rec:
            while True:
                data = rec.record(numframes=1024)
                # Aplicar ventana de Hann para evitar ruido en los bordes y calcular espectro real
                ventana = np.hanning(len(data[:, 0]))
                fft = np.abs(np.fft.rfft(data[:, 0] * ventana))
                
                # Dividir en 32 bandas logarítmicas (graves a la izquierda, agudos a la derecha)
                indices = np.geomspace(2, 220, 33, dtype=int)
                nuevas = np.array([
                    np.mean(fft[indices[i]:max(indices[i+1], indices[i]+1)]) * (1.0 + i * 0.12)
                    for i in range(32)
                ])

                max_actual = float(np.max(nuevas))
                if max_actual > 0.001:
                    audio_capturado_vivo = True
                    # Auto-ajustar el techo para que nunca se sature ni se quede pegado arriba
                    pico_dinamico = max(pico_dinamico * 0.96, max_actual)
                    normalizadas = (nuevas / pico_dinamico) * 2.4
                    bandas_audio = bandas_audio * 0.35 + normalizadas * 0.65
                    nivel_audio_bajos = min(float(np.mean(bandas_audio[:5])), 2.0)
                else:
                    bandas_audio = bandas_audio * 0.7
                    nivel_audio_bajos *= 0.7
    except Exception as e:
        print("Aviso loopback audio:", e)
        audio_capturado_vivo = False

threading.Thread(target=capturar_audio_sistema, daemon=True).start()
redimensionando_ventana = False
timer_resize = None

def al_redimensionar(event):
    global redimensionando_ventana, timer_resize
    if event.widget == app:
        redimensionando_ventana = True
        if timer_resize:
            app.after_cancel(timer_resize)
        timer_resize = app.after(250, lambda: globals().__setitem__("redimensionando_ventana", False))

app.bind("<Configure>", al_redimensionar)

def animar_visualizador():
    global angulo_rotacion, bandas_audio, nivel_audio_bajos
    if panel_visualizador.winfo_ismapped() and not redimensionando_ventana:
        canvas_vis.delete("all")
        w = max(canvas_vis.winfo_width(), 600)
        h = max(canvas_vis.winfo_height(), 240)
        cx, cy = w / 2, h / 2
        colores = paletas_vis[paleta_vis_actual]
        vol_factor = (slider_vol.get() / 100.0) if reproduciendo else 0.0

        # Si está reproduciendo pero Windows bloquea loopback, generar ondas dinámicas al ritmo del tiempo
        if reproduciendo and not audio_capturado_vivo:
            for i in range(32):
                bandas_audio[i] = abs(math.sin(angulo_rotacion * 2.2 + i * 0.35)) * 1.4 * vol_factor
            nivel_audio_bajos = abs(math.sin(angulo_rotacion * 3.0)) * 1.1 * vol_factor
        elif not reproduciendo:
            bandas_audio = bandas_audio * 0.85
            nivel_audio_bajos *= 0.85

        angulo_rotacion += 0.05 + (nivel_audio_bajos * 0.06)
        energia = nivel_audio_bajos if reproduciendo else 0.05

        if estilo_vis_actual == "Cyber Wave":
            for c_idx, col in enumerate(colores):
                pts = []
                for x in range(0, int(w) + 12, 10):
                    idx_b = int((x / max(w, 1)) * 31)
                    amp = min(bandas_audio[idx_b] * 55, 95) + (energia * 30)
                    y = cy + math.sin(x * 0.018 + angulo_rotacion * (c_idx + 1.4)) * amp
                    pts.extend([x, y])
                if len(pts) >= 4:
                    canvas_vis.create_line(pts, fill=col, width=2.8, smooth=True)

        elif estilo_vis_actual == "DiffGrowth":
            for capa in range(5):
                puntos = []
                radio_base = 35 + capa * 14 + (energia * 25)
                for i in range(64):
                    ang = (i / 64.0) * 2 * math.pi
                    banda = bandas_audio[i % 32] * 14
                    lobulo = math.sin(ang * 7 + angulo_rotacion + capa * 0.45) * (15 + energia * 32)
                    r = radio_base + lobulo + min(banda, 35)
                    puntos.extend([cx + math.cos(ang) * r, cy + math.sin(ang) * r])
                canvas_vis.create_polygon(puntos, outline=colores[capa % len(colores)], fill="", width=1.8, smooth=True)

        elif estilo_vis_actual == "Spectrum Ring":
            for i in range(32):
                ang = (i / 32.0) * 2 * math.pi + angulo_rotacion * 0.5
                val = min(bandas_audio[i] * 45, 75) + (10 if reproduciendo else 3)
                r1 = 42 + energia * 15
                r2 = r1 + val
                canvas_vis.create_line(
                    cx + math.cos(ang) * r1, cy + math.sin(ang) * r1,
                    cx + math.cos(ang) * r2, cy + math.sin(ang) * r2,
                    fill=colores[i % len(colores)], width=4, capstyle="round"
                )

        elif estilo_vis_actual == "Harmonic Grid":
            ancho_b = max((w - 100) / 32, 6)
            for i in range(32):
                val = min(bandas_audio[i] * 55, h * 0.4) + (8 if reproduciendo else 3)
                x = 50 + i * ancho_b
                canvas_vis.create_rectangle(x, cy - val, x + ancho_b - 4, cy + val, fill=colores[i % len(colores)], outline="")

    app.after(30, animar_visualizador)

animar_visualizador()

canvas_vis.pack(fill="both", expand=True, padx=12, pady=(0, 12))

nivel_audio_bajos = 0.1
nivel_audio_agudos = 0.1
bandas_audio = np.zeros(32)
angulo_rotacion = 0.0

def capturar_audio_sistema():
    global nivel_audio_bajos, nivel_audio_agudos, bandas_audio
    try:
        mic_loopback = sc.get_microphone(id=str(sc.default_speaker().name), include_loopback=True)
        with mic_loopback.recorder(samplerate=44100, channels=1) as rec:
            while True:
                data = rec.record(numframes=1024)
                fft = np.abs(np.fft.rfft(data[:, 0]))
                # Dividir en 32 bandas de frecuencia
                bloques = np.array_split(fft[:256], 32)
                nuevas_bandas = np.array([np.mean(b) for b in bloques])
                bandas_audio = bandas_audio * 0.6 + nuevas_bandas * 0.4
                nivel_audio_bajos = min(float(np.mean(bandas_audio[:6])) * 2.5, 1.5)
                nivel_audio_agudos = min(float(np.mean(bandas_audio[10:24])) * 4.0, 1.5)
    except Exception:
        pass

threading.Thread(target=capturar_audio_sistema, daemon=True).start()

def animar_visualizador():
    global angulo_rotacion
    if panel_visualizador.winfo_ismapped():
        canvas_vis.delete("all")
        w = canvas_vis.winfo_width()
        h = canvas_vis.winfo_height()
        cx, cy = w / 2, h / 2
        colores = paletas_vis[paleta_vis_actual]
        angulo_rotacion += 0.02 + (nivel_audio_bajos * 0.04)

        # Si está en silencio, dar un pulso suave si está reproduciendo
        energia = nivel_audio_bajos if nivel_audio_bajos > 0.05 else (0.25 if reproduciendo else 0.05)

        if estilo_vis_actual == "DiffGrowth":
            # Múltiples capas orgánicas concéntricas estilo MilkDrop / Butterchurn
            for capa in range(6):
                puntos = []
                radio_base = 55 + capa * 18 + (energia * 35)
                for i in range(64):
                    ang = (i / 64.0) * 2 * math.pi
                    banda = bandas_audio[i % 32] * 18
                    lobulo = math.sin(ang * 7 + angulo_rotacion + capa * 0.4) * (22 + energia * 45)
                    r = radio_base + lobulo + min(banda, 45)
                    puntos.extend([cx + math.cos(ang) * r, cy + math.sin(ang) * r])
                color_capa = colores[capa % len(colores)]
                canvas_vis.create_polygon(puntos, outline=color_capa, fill="", width=1.6, smooth=True)

        elif estilo_vis_actual == "Spectrum Ring":
            # Círculo radial de barras reactivas
            for i in range(32):
                ang = (i / 32.0) * 2 * math.pi + angulo_rotacion
                val = min(bandas_audio[i] * 55, 130) + (15 if reproduciendo else 4)
                r1 = 70 + energia * 20
                r2 = r1 + val
                x1, y1 = cx + math.cos(ang) * r1, cy + math.sin(ang) * r1
                x2, y2 = cx + math.cos(ang) * r2, cy + math.sin(ang) * r2
                canvas_vis.create_line(x1, y1, x2, y2, fill=colores[i % len(colores)], width=4, capstyle="round")

        elif estilo_vis_actual == "Cyber Wave":
            # Ondas entrelazadas horizontales
            for c_idx, col in enumerate(colores):
                pts = []
                for x in range(0, int(w), 12):
                    idx_b = int((x / max(w, 1)) * 31)
                    amp = min(bandas_audio[idx_b] * 60, 120) + (energia * 40)
                    y = cy + math.sin(x * 0.015 + angulo_rotacion * (c_idx + 1.5)) * amp
                    pts.extend([x, y])
                if len(pts) >= 4:
                    canvas_vis.create_line(pts, fill=col, width=2.5, smooth=True)

        elif estilo_vis_actual == "Harmonic Grid":
            # Barras simétricas tipo consola de estudio
            ancho_b = max((w - 120) / 32, 6)
            for i in range(32):
                val = min(bandas_audio[i] * 70, h * 0.38) + (12 if reproduciendo else 4)
                x = 60 + i * ancho_b
                col = colores[i % len(colores)]
                canvas_vis.create_rectangle(x, cy - val, x + ancho_b - 4, cy + val, fill=col, outline="")

    app.after(33, animar_visualizador)  # ~30 FPS fluidos

animar_visualizador()

# --- 5. CARGAR AUTOMÁTICAMENTE LAS CANCIONES YA DESCARGADAS ---
def cargar_biblioteca_local():
    archivos_mp3 = [f for f in os.listdir(os.getcwd()) if f.lower().endswith(".mp3")]
    if not archivos_mp3:
        return

    if mensaje_vacio and mensaje_vacio.winfo_exists():
        mensaje_vacio.destroy()

    os.makedirs("covers", exist_ok=True)

    for archivo in archivos_mp3:
        titulo_limpio = os.path.splitext(archivo)
        
        fila = ctk.CTkFrame(lista_transferencias, height=52, corner_radius=0, fg_color=MERINO, border_width=1, border_color="#e5dec9")
        fila.pack(fill="x", pady=0)
        fila.pack_propagate(False)

        img_pequena = None
        img_grande = None
        posible_cover = os.path.join("covers", f"{titulo_limpio[:35]}.png")

        if os.path.exists(posible_cover):
            try:
                pil_img = Image.open(posible_cover)
                img_pequena = ctk.CTkImage(light_image=pil_img, size=(36, 36))
                img_grande = ctk.CTkImage(light_image=pil_img, size=(60, 60))
                imagenes_memoria.extend([img_pequena, img_grande])
            except Exception:
                pass

        lbl_mini_cover = ctk.CTkLabel(
            fila, text="" if img_pequena else "🎵", image=img_pequena,
            width=36, height=36, fg_color="#d6cfc0", corner_radius=4, text_color=VENICE_BLUE
        )
        lbl_mini_cover.pack(side="left", padx=(8, 4))

        ctk.CTkLabel(fila, text=archivo[:38], width=260, font=("Segoe UI", 11, "bold"), text_color="#374151", anchor="w").pack(side="left", padx=4)

        badge_frame = ctk.CTkFrame(fila, width=95, height=40, fg_color="transparent")
        badge_frame.pack(side="left", padx=8)
        badge_frame.pack_propagate(False)
        ctk.CTkLabel(badge_frame, text="Local MP3", width=72, height=22, corner_radius=11,
                     fg_color=VENICE_BLUE, text_color="white", font=("Segoe UI", 10, "bold")).place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(fila, text="Completed", width=105, font=("Segoe UI", 11), text_color="#15803d", anchor="w").pack(side="left", padx=8)

        prog_frame = ctk.CTkFrame(fila, width=145, height=40, fg_color="transparent")
        prog_frame.pack(side="left", padx=8)
        prog_frame.pack_propagate(False)
        barra_fila = ctk.CTkProgressBar(prog_frame, width=130, height=6, progress_color=VENICE_BLUE, fg_color="#d6cfc0")
        barra_fila.set(1.0)
        barra_fila.place(relx=0.5, rely=0.5, anchor="center")

        # Calcular peso real en MB
        peso_mb = os.path.getsize(archivo) / (1024 * 1024)
        texto_peso = f"{peso_mb:.2f} MB"

        # Leer duración real del MP3 en minutos:segundos
        try:
            segs_tot = int(MP3(archivo).info.length)
            m, s = divmod(segs_tot, 60)
            texto_duracion = f"{m}:{s:02d} min"
        except Exception:
            texto_duracion = "MP3 320k"

        ctk.CTkLabel(fila, text=texto_peso, width=95, font=("Segoe UI", 11), text_color="#6b7280", anchor="center").pack(side="left", padx=6)
        ctk.CTkLabel(fila, text=texto_duracion, width=95, font=("Segoe UI", 11), text_color="#6b7280", anchor="center").pack(side="left", padx=6)
        btn_play_fila = ctk.CTkButton(
            fila, text="▶ Play", width=85, height=26, corner_radius=6,
            fg_color=VENICE_BLUE, hover_color="#236b91", text_color="white",
            font=("Segoe UI", 10, "bold"),
            command=lambda r=archivo, t=titulo_limpio, ig=img_grande: reproducir_archivo(r, t, "Biblioteca Local", ig)
        )
        btn_play_fila.pack(side="left", padx=8)

        # Si no tenía carátula guardada, buscarla automáticamente en segundo plano
        if not img_pequena:
            def recuperar_foto(t_limpio=titulo_limpio, r_cover=posible_cover, lbl_c=lbl_mini_cover, btn_p=btn_play_fila, arch=archivo):
                try:
                    info = subprocess.run(
                        ["yt-dlp", f"ytsearch1:{t_limpio}", "--dump-json", "--no-playlist"],
                        capture_output=True, text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW
                    )
                    datos = json.loads(next(iter(info.stdout.strip().splitlines())))
                    url_t = datos.get("thumbnail", "")
                    if url_t:
                        resp = requests.get(url_t, timeout=5)
                        p_img = Image.open(io.BytesIO(resp.content))
                        p_img.save(r_cover)
                        im_p = ctk.CTkImage(light_image=p_img, size=(36, 36))
                        im_g = ctk.CTkImage(light_image=p_img, size=(60, 60))
                        imagenes_memoria.extend([im_p, im_g])
                        app.after(0, lambda: lbl_c.configure(image=im_p, text=""))
                        app.after(0, lambda: btn_p.configure(command=lambda: reproducir_archivo(arch, t_limpio, "Biblioteca Local", im_g)))
                except Exception:
                    pass
            threading.Thread(target=recuperar_foto, daemon=True).start()

# --- ATAJOS DE TECLADO MULTIMEDIA ---
def manejar_teclado(event):
    if "entry" in str(app.focus_get()).lower():
        return
    # Si el cursor está escribiendo en la caja de búsqueda, no activar los atajos
    if app.focus_get() == caja_busqueda._entry:
        return

    tecla = event.keysym

    if tecla == "space":
        alternar_reproduccion()
    elif tecla == "Right":
        # Adelantar 5 segundos
        if archivo_actual and duracion_total_seg > 0:
            pos_act = offset_tiempo_seg + (pygame.mixer.music.get_pos() / 1000.0)
            nueva = min(pos_act + 5, duracion_total_seg - 1)
            barra_tiempo.set(nueva / duracion_total_seg)
            soltar_barra_tiempo(None)
    elif tecla == "Left":
        # Retroceder 5 segundos
        if archivo_actual and duracion_total_seg > 0:
            pos_act = offset_tiempo_seg + (pygame.mixer.music.get_pos() / 1000.0)
            nueva = max(pos_act - 5, 0)
            barra_tiempo.set(nueva / duracion_total_seg)
            soltar_barra_tiempo(None)
    elif tecla.lower() == "n":
        cambiar_pista(1)   # Tecla N: Siguiente canción
    elif tecla.lower() == "p":
        cambiar_pista(-1)  # Tecla P: Canción anterior
    elif tecla == "Up":
        nuevo_vol = min(slider_vol.get() + 10, 100)
        slider_vol.set(nuevo_vol)
        cambiar_volumen(nuevo_vol)
    elif tecla == "Down":
        nuevo_vol = max(slider_vol.get() - 10, 0)
        slider_vol.set(nuevo_vol)
        cambiar_volumen(nuevo_vol)
    elif tecla.lower() == "m":
        alternar_mute()    # Tecla M: Silenciar / Activar sonido

app.bind_all("<KeyPress>", manejar_teclado)

actualizar_barra_tiempo()
cargar_biblioteca_local()
app.update_idletasks()

app.mainloop()