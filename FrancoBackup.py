# -*- coding: utf-8 -*-
"""
FrancOS Backup - respaldo automático de USB / tarjeta SD / cámara / carpetas.

  * Modo "Dashcam / CCTV": copia solo lo nuevo; si se llena el espacio asignado, borra lo más viejo.
  * Modo "Teléfono / carpetas": espejo; lo que borres en el origen va a una papelera 30 días.

Se puede usar solo (python FrancoBackup.py / FrancOS_Backup.exe) o incrustado en otra
ventana tkinter de FrancOS:  FrancoBackup.App(un_frame, standalone=False)
"""
import os
import sys
import copy
import time
import queue
import threading
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import motor
from motor import GB, fmt_bytes

# --------------------------------------------------------------------------- tema FrancOS
import tema
import i18n
from i18n import _
from ui_extra import Ventana, BotonTema, SelectorTema, BotonPlano, DecoTema, Cielo, Aviso, Pie, Modal
from tema import c as C

FUENTE = "Segoe UI"

CAMBIOS = [(_('Nuevo'), [_('Tema día, noche o automático (sigue el modo claro u oscuro de Windows), con un interruptor nuevo.'),
                      _('Modo día y modo noche: cambia el aspecto del programa con un solo botón.'),
                      _('Ahora puedes usar el programa en español o en inglés.'),
                      _('Recordatorios: te avisa si pasan varios días sin respaldar un perfil. Tú eliges cuántos.'),
                      _('Nueva barra inferior con las novedades, los términos de uso, páginas recomendadas y un '
                        'acceso para reportar problemas.')]),
           (_('Mejoras'), [_('Copiar desde el teléfono por cable es mucho más rápido y ya no abre ventanas de Windows.'),
                        _('La ventana para editar un perfil está más ordenada y se abre en el monitor donde estés.'),
                        _('Puedes ajustar el ancho de las columnas de la lista y el programa lo recuerda.'),
                        _('Los mensajes de error son más claros y dicen qué hacer.')])]


def nombre_modo(m):
    return {"rotacion": _("Dashcam / CCTV"), "espejo": _("Teléfono / carpetas")}.get(m, m)


RUTAS_MTP = ["DCIM", "Pictures", "Movies", "Download", "Documents",
             "Android\\media\\com.whatsapp\\WhatsApp\\Media", "WhatsApp\\Media"]
REPETIR = 1800            # segundos: mientras siga conectado, se revisa si hay algo nuevo
RUTAS_TELEFONO = ["/sdcard/DCIM", "/sdcard/Pictures", "/sdcard/Movies", "/sdcard/Download", "/sdcard/Documents",
                  "/sdcard/Android/media/com.whatsapp/WhatsApp/Media", "/sdcard/WhatsApp/Media"]


def recurso(nombre):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, nombre)


def aplicar_tema(root):
    """(Re)pinta todos los widgets ttk con la paleta activa (día o noche)."""
    BG, PANEL, PANEL2, BORDE = C("bg"), C("panel"), C("panel2"), C("borde")
    TXT, TXT2 = C("txt"), C("txt2")
    ACENTO, ACENTO_OSC, ACENTO_CLARO, PELIGRO = C("acento"), C("acento_osc"), C("acento_claro"), C("peligro")
    root.configure(bg=BG)
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=BG, foreground=TXT, fieldbackground=PANEL, bordercolor=BORDE,
                lightcolor=BORDE, darkcolor=BORDE, troughcolor=PANEL, font=(FUENTE, 10))
    s.configure("TFrame", background=BG)
    s.configure("Panel.TFrame", background=PANEL)
    s.configure("TLabel", background=BG, foreground=TXT)
    s.configure("Sub.TLabel", foreground=TXT2)
    s.configure("Titulo.TLabel", font=(FUENTE, 18, "bold"), foreground=ACENTO)
    s.configure("Valor.TLabel", font=(FUENTE, 12, "bold"), foreground=ACENTO_CLARO)
    s.configure("TLabelframe", background=BG, bordercolor=BORDE)
    s.configure("TLabelframe.Label", background=BG, foreground=ACENTO, font=(FUENTE, 10, "bold"))
    s.configure("TButton", background=PANEL2, foreground=TXT, padding=(12, 6), borderwidth=1,
                focuscolor=PANEL2)
    s.map("TButton", background=[("active", BORDE), ("disabled", PANEL)],
          foreground=[("disabled", TXT2)])
    s.configure("Acento.TButton", background=ACENTO, foreground=C("acento_txt"), font=(FUENTE, 10, "bold"),
                focuscolor=ACENTO)
    s.map("Acento.TButton", background=[("active", ACENTO_CLARO), ("disabled", ACENTO_OSC)])
    s.configure("Peligro.TButton", foreground=PELIGRO)
    s.configure("TCheckbutton", background=BG, foreground=TXT, focuscolor=BG)
    s.map("TCheckbutton", background=[("active", BG)], indicatorcolor=[("selected", ACENTO)])
    s.configure("TRadiobutton", background=BG, foreground=TXT, focuscolor=BG)
    s.map("TRadiobutton", background=[("active", BG)], indicatorcolor=[("selected", ACENTO)])
    s.configure("TEntry", fieldbackground=PANEL, foreground=TXT, insertcolor=TXT, padding=5)
    s.configure("TSpinbox", fieldbackground=PANEL, foreground=TXT, arrowcolor=ACENTO, padding=4)
    s.configure("TCombobox", fieldbackground=PANEL, background=PANEL2, foreground=TXT,
                arrowcolor=ACENTO, padding=5)
    s.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", TXT)],
          selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", TXT)])
    s.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TXT,
                rowheight=32, borderwidth=0)
    s.map("Treeview", background=[("selected", ACENTO_OSC)], foreground=[("selected", C("sel_txt"))])
    s.configure("Treeview.Heading", background=BG, foreground=ACENTO, relief="flat",
                font=(FUENTE, 10, "bold"), padding=6)
    s.map("Treeview.Heading", background=[("active", BG)])
    s.configure("Horizontal.TScale", background=ACENTO, troughcolor=BORDE, lightcolor=ACENTO, darkcolor=ACENTO, bordercolor=BORDE)
    s.map("Horizontal.TScale", background=[("disabled", PANEL2)], troughcolor=[("disabled", PANEL)])
    s.configure("Horizontal.TProgressbar", background=ACENTO, troughcolor=PANEL, borderwidth=0)
    s.configure("Vertical.TScrollbar", background=PANEL2, troughcolor=PANEL, bordercolor=BORDE,
                arrowcolor=ACENTO, lightcolor=PANEL2, darkcolor=PANEL2)
    root.option_add("*TCombobox*Listbox.background", PANEL)
    root.option_add("*TCombobox*Listbox.foreground", TXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACENTO_OSC)
    root.option_add("*TCombobox*Listbox.font", (FUENTE, 10))
    tema.aplicar_registrados()


def texto(padre, fg="txt", **kw):
    """Cuadro de texto que cambia de color con el tema (día / noche)."""
    t = tk.Text(padre, relief="flat", highlightthickness=1, **kw)
    tema.reg(t, bg="consola", fg=fg, insertbackground="txt", highlightbackground="borde", highlightcolor="borde")
    return t


def abrir_carpeta(ruta):
    if not ruta or not os.path.isdir(ruta):
        messagebox.showinfo("FrancOS Backup", _('Esa carpeta todavía no existe.'))
        return
    if os.name == "nt":
        os.startfile(ruta)                                 # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", ruta])
    else:
        subprocess.Popen(["xdg-open", ruta])


def _dentro(a, b):
    a, b = os.path.normcase(os.path.abspath(a)), os.path.normcase(os.path.abspath(b))
    return a == b or a.startswith(b.rstrip("\\/") + os.sep)


def descr_origen(p):
    o = p["origen"]
    if o.get("tipo") == "carpeta":
        return o.get("carpeta", "")
    if o.get("tipo") == "mtp":
        return f"📱 {o.get('etiqueta', '?')}  \\{o.get('carpeta', '')}"
    if o.get("tipo") == "adb":
        return f"📱 {o.get('etiqueta') or o.get('serie', '?')}  {o.get('carpeta', '')}"
    s = o.get("serie", "")
    return f"{o.get('etiqueta', '?')}  ({s[:4]}-{s[4:]})" if s else _('(sin elegir)')


# --------------------------------------------------------------------------- ventana principal
class App(ttk.Frame):
    def __init__(self, master, standalone=True):
        super().__init__(master)
        self.cfg = motor.cargar_config()
        motor.ADB_RUTA = self.cfg.get("adb_ruta", "")
        self.q = queue.Queue()
        self.log = motor.Registro(lambda m: self.q.put(("log", m)))
        self.locks, self.stops, self.estados, self.presentes = {}, {}, {}, {}
        self._salir_ev = threading.Event()
        self.proximo, self.ultima_vez = {}, {}
        self._mtp_set, self._mtp_t = set(), 0.0
        self.tray = None
        self._iniciar_bandeja()
        self._construir()
        self.pack(fill="both", expand=True)
        self._refrescar_lista()
        self.after(150, self._bombear)
        threading.Thread(target=self._vigilar, daemon=True).start()
        self.log(_('FrancOS Backup versión {0} listo.').format(motor.VERSION))
        if self.cfg.get("iniciar_con_windows") and getattr(sys, "frozen", False):
            try:
                motor.poner_inicio_windows(True)               # el nombre del .exe lleva la versión: se actualiza la ruta
            except Exception:
                pass
        self.cielo = Cielo(self.winfo_toplevel())
        self.after(500, lambda: self.deco.mostrar(tema.nombre == "dark"))
        self.after(4000, self._vigilar_tema)
        self.after(60 * 1000, self._ciclo_recordar)                        # primer repaso al minuto de abrir
        if self.cfg.get("primera_vez"):
            self.after(400, self._primera_vez)

    # ---- interfaz
    def _construir(self):
        cab = ttk.Frame(self)
        cab.pack(fill="x", padx=18, pady=(14, 6))
        izq = ttk.Frame(cab)
        izq.pack(side="left")
        ttk.Label(izq, text="FrancOS · Backup", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(izq, text=_('Respaldo automático de USB, tarjetas, cámaras y carpetas'),
                  style="Sub.TLabel").pack(anchor="w")
        der = ttk.Frame(cab)
        der.pack(side="right")
        self.boton_ayuda = BotonPlano(der, _('¿Cómo se usa?'), lambda: AyudaDialog(self))
        self.boton_ayuda.pack(side="right", padx=(18, 0))
        self.boton_tema = SelectorTema(der, self.cfg.get("tema_pref") or self.cfg.get("tema", "dark"), self._elegir_tema)
        self.boton_tema.pack(side="right", padx=(18, 0))
        self.deco = DecoTema(der)
        self.deco.pack(side="right", padx=(0, 4))
        opc = ttk.Frame(der)
        opc.pack(side="right")
        self.v_auto = tk.BooleanVar(value=self.cfg.get("auto_activo", True))
        self.v_inicio = tk.BooleanVar(value=self.cfg.get("iniciar_con_windows", False))
        ttk.Checkbutton(opc, text=_('Respaldo automático al conectar'), variable=self.v_auto,
                        command=self._cambiar_auto).pack(anchor="w")
        ttk.Checkbutton(opc, text=_('Iniciar con Windows'), variable=self.v_inicio,
                        command=self._cambiar_inicio).pack(anchor="w")
        rec = ttk.Frame(opc)
        rec.pack(anchor="w")
        self.v_recordar = tk.BooleanVar(value=self.cfg.get("recordar", True))
        self.v_rec_dias = tk.StringVar(value=str(int(self.cfg.get("recordar_dias", 7))))
        ttk.Checkbutton(rec, text=_('Avisarme si pasan'), variable=self.v_recordar,
                        command=self._cambiar_recordar).pack(side="left")
        sp = ttk.Spinbox(rec, from_=1, to=90, width=3, textvariable=self.v_rec_dias, command=self._cambiar_recordar)
        sp.pack(side="left", padx=(2, 4))
        sp.bind("<FocusOut>", lambda e: self._cambiar_recordar())
        sp.bind("<Return>", lambda e: self._cambiar_recordar())
        ttk.Label(rec, text=_('días sin respaldar')).pack(side="left")

        cuerpo = ttk.Frame(self)
        cuerpo.pack(fill="both", expand=True, padx=18, pady=6)
        cols = ("act", "nombre", "modo", "origen", "estado", "ultimo")
        self.arbol = ttk.Treeview(cuerpo, columns=cols, show="headings", height=7, selectmode="browse")
        for c, t, w, anc in (("act", "", 40, "center"), ("nombre", _('Perfil'), 220, "w"),
                             ("modo", _('Cómo guarda'), 150, "w"), ("origen", _('Origen'), 260, "w"),
                             ("estado", _('Estado'), 200, "w"), ("ultimo", _('Último respaldo'), 150, "w")):
            self.arbol.heading(c, text=t, anchor=anc)      # el título alineado con el texto de su columna
            ancho = int(self.cfg.get("anchos", {}).get(c, w))
            # cada columna cambia solo su propio ancho; lo que sobra lo toma la última
            self.arbol.column(c, width=max(ancho, 40), minwidth=40 if c == "act" else 90, anchor=anc,
                              stretch=(c == "ultimo"))
        self.arbol.pack(fill="both", expand=True)
        self.arbol.bind("<Double-1>", lambda e: self._editar())
        self.arbol.bind("<ButtonRelease-1>", self._guardar_anchos, add="+")

        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=18, pady=(10, 2))
        # izquierda: gestionar perfiles · derecha: acciones sobre el perfil elegido
        ttk.Button(bar, text=_('＋ Nuevo perfil'), style="Acento.TButton", command=self._nuevo).pack(side="left")
        for t, c in ((_('Editar'), self._editar), (_('Activar / Desactivar'), self._toggle_activo)):
            ttk.Button(bar, text=t, command=c).pack(side="left", padx=(8, 0))
        ttk.Button(bar, text=_('Eliminar'), style="Peligro.TButton", command=self._eliminar).pack(side="left", padx=(8, 0))
        for t, c in ((_('Papelera…'), self._papelera), (_('Abrir destino'), self._abrir_destino),
                     (_('Detener'), self._detener), (_('Respaldar ahora'), self._ejecutar_ahora)):
            ttk.Button(bar, text=t, command=c).pack(side="right", padx=(8, 0))

        pr = ttk.Frame(self)
        pr.pack(fill="x", padx=18, pady=(8, 0))
        self.barra = ttk.Progressbar(pr, mode="determinate")
        self.barra.pack(fill="x")
        self.v_prog = tk.StringVar(value="")
        ttk.Label(pr, textvariable=self.v_prog, style="Sub.TLabel").pack(anchor="w")

        caja = ttk.Frame(self)
        caja.pack(fill="both", expand=True, padx=18, pady=(6, 4))
        self.txt = texto(caja, "acento_claro", height=9, font=("Consolas", 9), state="disabled", wrap="word")
        sb = ttk.Scrollbar(caja, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.txt.pack(fill="both", expand=True)
        tema.reg_tag(self.txt, "aviso", foreground="aviso")
        tema.reg_tag(self.txt, "error", foreground="peligro")
        tema.reg_tag(self.txt, "ok", foreground="ok")

        self.pie = Pie(self, motor.VERSION, self._cambiar_idioma, self._abrir_modal)
        self.pie.pack(fill="x", padx=18, pady=(2, 6))
        sub = ttk.Frame(self)
        sub.pack(fill="x", padx=20, pady=(0, 10))
        if self.tray:
            ttk.Label(sub, text=_(('Al cerrar la ventana el programa sigue en la bandeja del sistema (junto al '
                                    'reloj). Clic derecho en su icono: Abrir · Pausar · Salir.')), style="Sub.TLabel").pack(side="left")
        else:                                   # sin bandeja (falta pystray): botón Salir normal
            ttk.Label(sub, text=_('Cerrar la ventana la minimiza y sigue vigilando. Para terminar usa «Salir».'),
                      style="Sub.TLabel").pack(side="left")
            ttk.Button(sub, text=_('Salir'), command=lambda: self.salir(True)).pack(side="right")
        self._estado_pie()

    # ---- tema, idioma y ventanas informativas
    def _elegir_tema(self, pref):
        """Día, Noche o Automático (sigue el modo claro/oscuro de Windows)."""
        self.cfg["tema_pref"] = pref
        self._guardar()
        self._aplicar_tema_resuelto()

    def _aplicar_tema_resuelto(self):
        nuevo = tema.resolver(self.cfg.get("tema_pref") or self.cfg.get("tema", "dark"))
        if nuevo != tema.nombre:
            self._cambiar_tema(nuevo == "dark")

    def _vigilar_tema(self):
        """En modo Automático, sigue los cambios de tema de Windows mientras el programa está abierto."""
        try:
            if self.cfg.get("tema_pref") == "auto":
                self._aplicar_tema_resuelto()
            self.after(4000, self._vigilar_tema)
        except tk.TclError:
            pass

    def _cambiar_tema(self, noche):
        nuevo = "dark" if noche else "light"
        self.cfg["tema"] = nuevo
        self._guardar()
        self.deco.mostrar(noche)
        self.cielo.mostrar(noche)                       # degradado del cielo + estrellas que titilan
        desde, pasos, raiz = tema.nombre, 14, self.winfo_toplevel()

        def paso(i):                                    # el fondo cambia poco a poco, como en la web
            tema.fijar(nuevo, min(1.0, i / pasos), desde)
            aplicar_tema(raiz)
            self.arbol.tag_configure("atrasado", foreground=C("aviso"))
            self.boton_tema.retema()
            self.boton_ayuda.retema()
            self.pie.retema()
            self.deco.retema()
            if i < pasos:
                self.after(35, lambda: paso(i + 1))
            else:
                tema.barra_titulo(raiz)
        paso(1)

    def _cambiar_idioma(self, cod):
        if cod == i18n.IDIOMA:
            return
        i18n.poner_idioma(cod)
        self.cfg["idioma"] = cod
        self._guardar()
        for w in self.winfo_toplevel().winfo_children():       # ventanas abiertas: se cierran para reabrirlas traducidas
            if isinstance(w, tk.Toplevel):
                w.destroy()
        self._reconstruir()
        self._actualizar_bandeja()

    def _reconstruir(self):
        try:
            log = self.txt.get("1.0", "end-1c")
        except tk.TclError:
            log = ""
        for w in self.winfo_children():
            w.destroy()
        self._construir()
        self._refrescar_lista()
        self.txt.configure(state="normal")
        self.txt.insert("end", log)
        self.txt.configure(state="disabled")
        self.txt.see("end")

    def _estado_pie(self):
        trabajando = any(l.locked() for l in self.locks.values())
        activo = bool(self.cfg.get("auto_activo"))
        self.pie.estado(_("Respaldando…") if trabajando else _("Vigilando") if activo else _("En pausa"))

    def _abrir_modal(self, tipo):
        Modal(self, tipo, motor.VERSION, CAMBIOS)

    # ---- lista de perfiles
    def _texto_estado(self, p):
        return self.estados.get(p["id"]) or (_('Esperando conexión') if p["activo"] else _('Desactivado'))

    def _atrasado(self, p):
        d = motor.dias_sin_respaldo(p)
        return bool(self.cfg.get("recordar", True) and p["activo"] and p.get("recordar", True) and d is not None
                    and d >= float(self.cfg.get("recordar_dias", 7)))

    def _texto_ultimo(self, p):
        base = p.get("ultimo", "")
        if base and self._atrasado(p):
            return base + "  ·  " + _('hace {0} d').format(int(motor.dias_sin_respaldo(p)))
        return base

    def _refrescar_lista(self):
        sel = self.arbol.selection()
        self.arbol.delete(*self.arbol.get_children())
        for p in self.cfg["perfiles"]:
            self.arbol.insert("", "end", iid=p["id"], values=(
                "●" if p["activo"] else "○", p["nombre"], nombre_modo(p["modo"]),
                descr_origen(p), self._texto_estado(p), self._texto_ultimo(p)),
                tags=(("atrasado",) if self._atrasado(p) else ()))
        self.arbol.tag_configure("atrasado", foreground=C("aviso"))
        if sel and self.arbol.exists(sel[0]):
            self.arbol.selection_set(sel[0])

    def _guardar_anchos(self, _e=None):
        try:
            nuevos = {c: int(self.arbol.column(c, "width")) for c in self.arbol["columns"]}
        except (tk.TclError, ValueError):
            return
        if nuevos != self.cfg.get("anchos"):
            self.cfg["anchos"] = nuevos
            self._guardar()

    def _sel(self, avisar=True):
        s = self.arbol.selection()
        if not s:
            if avisar:
                messagebox.showinfo("FrancOS Backup", _('Selecciona un perfil de la lista.'))
            return None
        return next((p for p in self.cfg["perfiles"] if p["id"] == s[0]), None)

    def _guardar(self):
        try:
            motor.guardar_config(self.cfg)
        except OSError as ex:
            self.log(_('No pude guardar la configuración: {0}').format(ex))

    # ---- acciones
    def _nuevo(self):
        EditorPerfil(self, motor.perfil_nuevo(), True, self._tras_guardar_perfil)

    def _editar(self):
        p = self._sel()
        if p:
            EditorPerfil(self, p, False, self._tras_guardar_perfil)

    def _tras_guardar_perfil(self, p):
        for i, q in enumerate(self.cfg["perfiles"]):
            if q["id"] == p["id"]:
                self.cfg["perfiles"][i] = p
                break
        else:
            self.cfg["perfiles"].append(p)
        self.presentes.pop(p["id"], None)           # vuelve a evaluarse la conexión
        self.estados.pop(p["id"], None)
        self._guardar()
        self._refrescar_lista()

    def _eliminar(self):
        p = self._sel()
        if p and messagebox.askyesno(
                _('Eliminar perfil'),
                _(('¿Eliminar el perfil «{0}»?\n'
                    '\n'
                    'Los archivos ya respaldados NO se borran; solo se deja de vigilar este origen.')).format(p['nombre'])):
            self.cfg["perfiles"] = [q for q in self.cfg["perfiles"] if q["id"] != p["id"]]
            self._guardar()
            self._refrescar_lista()

    def _toggle_activo(self):
        p = self._sel()
        if p:
            p["activo"] = not p["activo"]
            self.estados.pop(p["id"], None)
            self.presentes.pop(p["id"], None)
            self._guardar()
            self._refrescar_lista()

    def _ejecutar_ahora(self):
        p = self._sel()
        if p:
            self._lanzar(p, manual=True)

    def _detener(self):
        p = self._sel()
        if p and p["id"] in self.stops:
            self.stops[p["id"]].set()
            self.log(_('[{0}] Deteniendo…').format(p['nombre']))

    def _abrir_destino(self):
        p = self._sel()
        if p:
            abrir_carpeta(p.get("destino"))

    def _papelera(self):
        p = self._sel()
        if not p:
            return
        if p["modo"] != "espejo":
            messagebox.showinfo(_('Papelera'), _(('La papelera solo existe en «Teléfono / carpetas». El modo «Dashcam / CCTV» '
                                                'borra lo más viejo directamente cuando se llena el espacio.')))
            return
        PapeleraDialog(self, p)

    def _cambiar_auto(self):
        self.cfg["auto_activo"] = bool(self.v_auto.get())
        self._guardar()
        self.log(_('Respaldo automático ') + (_('ACTIVADO.') if self.cfg["auto_activo"] else _('DESACTIVADO (solo manual).')))
        if self.cfg["auto_activo"]:
            self.presentes.clear()
        self._actualizar_bandeja()

    def _cambiar_recordar(self):
        try:
            dias = max(1, min(90, int(self.v_rec_dias.get())))
        except ValueError:
            dias = int(self.cfg.get("recordar_dias", 7))
        self.v_rec_dias.set(str(dias))
        antes = (self.cfg.get("recordar", True), self.cfg.get("recordar_dias", 7))
        ahora = (bool(self.v_recordar.get()), dias)
        if ahora != antes:
            self.cfg["recordar"], self.cfg["recordar_dias"] = ahora
            self._guardar()
            self._refrescar_lista()
            if ahora[0] and not antes[0]:                      # al activarlo se ve cómo es el aviso
                self._revisar_recordatorios(mostrar=True)

    def _ciclo_recordar(self):
        self._revisar_recordatorios()
        self.after(30 * 60 * 1000, self._ciclo_recordar)       # cada media hora; avisa como máximo una vez al día

    def _notificar(self, titulo, msg):
        """Notificación de Windows (junto al reloj); al hacer clic abre el programa. Sin icono de bandeja, usa un
        aviso propio en la esquina."""
        if self.tray:
            try:
                self.tray.notify(msg, titulo)
                return
            except Exception:
                pass
        try:
            Aviso(self.winfo_toplevel(), titulo, msg, lambda: self.q.put(("tray", "abrir")),
                  recurso("FrancOS_Backup.png"))
        except Exception:
            pass

    def _revisar_recordatorios(self, mostrar=False):
        """Avisa de los perfiles que llevan días sin respaldarse (una vez al día, sin ventanas que estorben).
        Con mostrar=True (al activar la opción) avisa ya, y si todo está al día lo confirma."""
        cambio = False
        for p in self.cfg["perfiles"]:                       # perfiles antiguos: la cuenta empieza hoy
            if "creado" not in p:
                p["creado"] = time.time()
                cambio = True
        if cambio:
            self._guardar()
        lista = motor.perfiles_a_recordar(self.cfg, presentes=self.presentes, ignorar_hoy=mostrar)
        titulo = _('Recuerda hacer tu copia')
        if not lista:
            if mostrar:
                self._notificar(_('Recordatorios activados'),
                                _('Todo está al día. Te avisaré si un perfil pasa {0} días sin respaldarse.').format(
                                    int(self.cfg.get("recordar_dias", 7))))
            return
        if len(lista) == 1:
            p, d = lista[0]
            n = int(d)
            msg = (_('Hace {0} días que no respaldas «{1}». Conecta el origen para copiarlo.').format(n, p["nombre"])
                   if n != 1 else _('Hace 1 día que no respaldas «{0}». Conecta el origen para copiarlo.').format(p["nombre"]))
        else:
            msg = _('Hay {0} perfiles con días sin respaldar: {1}. Conecta su origen para copiarlos.').format(
                len(lista), ", ".join("«%s»" % p["nombre"] for p, _d in lista))
        self.log(_('Recordatorio: ') + msg)
        self._notificar(titulo, msg)
        if not mostrar:
            hoy = time.strftime("%Y-%m-%d")
            for p, _d in lista:
                p["recordado"] = hoy
            self._guardar()
        self._refrescar_lista()

    def _cambiar_inicio(self):
        quiere = bool(self.v_inicio.get())
        try:
            if os.name != "nt":
                raise OSError(_('solo disponible en Windows'))
            motor.poner_inicio_windows(quiere)
            self.cfg["iniciar_con_windows"] = quiere
            self._guardar()
            self.log(_('Inicio con Windows ') + (_("activado.") if quiere else _("desactivado.")))
        except Exception as ex:
            self.v_inicio.set(not quiere)
            self.log(_('No pude cambiar el inicio con Windows: {0}').format(ex))

    def _primera_vez(self):
        d = Ventana(self)
        d.title(_('Bienvenido'))
        d.transient(self.winfo_toplevel())
        d.resizable(False, False)
        f = ttk.Frame(d)
        f.pack(padx=26, pady=22)
        ttk.Label(f, text=_('Bienvenido a FrancOS · Backup'), style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(f, justify="left", style="Sub.TLabel",
                  text=_((('Configura cuántos perfiles quieras (una GoPro, un CCTV, una tarjeta SD, una carpeta…).\n'
                           'Cada uno se puede activar o desactivar cuando quieras.\n'
                           '\n'
                           'Elige cómo trabajar:')))).pack(anchor="w", pady=(6, 10))
        a, i = tk.BooleanVar(value=True), tk.BooleanVar(value=os.name == "nt")
        ttk.Checkbutton(f, text=_('Respaldar automáticamente al conectar un origen'), variable=a).pack(anchor="w", pady=2)
        ttk.Checkbutton(f, text=_('Iniciar con Windows (en segundo plano)'), variable=i).pack(anchor="w", pady=2)

        def empezar():
            self.v_auto.set(a.get())
            self._cambiar_auto()
            if i.get() != self.v_inicio.get():
                self.v_inicio.set(i.get())
                self._cambiar_inicio()
            self.cfg["primera_vez"] = False
            self._guardar()
            d.destroy()
            if not self.cfg["perfiles"]:
                self._nuevo()
        ttk.Button(f, text=_('Empezar'), style="Acento.TButton", command=empezar).pack(anchor="e", pady=(16, 0))
        d.protocol("WM_DELETE_WINDOW", empezar)
        d.grab_set()

    # ---- trabajo en segundo plano
    def _lanzar(self, p, forzar=False, manual=False):
        lock = self.locks.setdefault(p["id"], threading.Lock())
        if lock.locked():
            if manual:
                self.log(_('[{0}] Ya hay un respaldo en curso.').format(p['nombre']))
            return
        threading.Thread(target=self._trabajo, args=(copy.deepcopy(p), forzar), daemon=True).start()

    def _trabajo(self, p, forzar):
        lock = self.locks.setdefault(p["id"], threading.Lock())
        if not lock.acquire(blocking=False):
            return
        try:
            stop = threading.Event()
            self.stops[p["id"]] = stop
            self.q.put(("estado", p["id"], _('Respaldando…')))
            self.q.put(("tray", "titulo"))

            def prog(i, total, nombre):
                self.q.put(("prog", p["id"], i, total, nombre))
            try:
                res = motor.ejecutar_perfil(p, log=self.log, stop=stop, progreso=prog, forzar=forzar)
            except Exception as ex:                                # nunca dejar morir el hilo en silencio
                res = {"ok": False, "motivo": _('error inesperado: {0}').format(ex)}
                self.log(_('[{0}] ERROR inesperado: {1}').format(p['nombre'], ex))
            self.q.put(("fin", p["id"], res))
        finally:
            lock.release()

    def _vigilar(self):
        while not self._salir_ev.is_set():
            try:
                if self.cfg.get("auto_activo"):
                    ahora = time.time()
                    activos = [p for p in list(self.cfg["perfiles"]) if p["activo"]]
                    series = {u["serie"] for u in motor.listar_unidades(incluir_fijas=True)}
                    telefonos = set()
                    if any(p["origen"].get("tipo") == "adb" for p in activos):
                        telefonos = {t["serie"] for t in motor.listar_telefonos() if t["estado"] == "device"}
                    if any(p["origen"].get("tipo") == "mtp" for p in activos) and ahora - self._mtp_t >= 10:
                        self._mtp_set, self._mtp_t = set(motor.listar_este_equipo()), ahora
                    for p in activos:
                        pid, o = p["id"], p["origen"]
                        if o.get("tipo") == "adb":
                            presente = o.get("serie") in telefonos
                        elif o.get("tipo") == "mtp":
                            presente = o.get("etiqueta") in self._mtp_set
                        elif o.get("tipo") == "unidad":
                            presente = o.get("serie") in series
                        else:
                            presente = os.path.isdir(o.get("carpeta", ""))
                        antes = self.presentes.get(pid, False)
                        if not presente:
                            if antes:
                                self.presentes[pid] = False
                                self.q.put(("estado", pid, _('Esperando conexión')))
                            continue
                        if ahora < self.proximo.get(pid, 0):
                            continue
                        ultima = self.ultima_vez.get(pid)
                        if (not antes) or ultima is None or ahora - ultima >= REPETIR:
                            if not antes:
                                self.log(_('[{0}] Origen detectado.').format(p['nombre']))
                            self.presentes[pid] = True
                            self.ultima_vez[pid] = ahora
                            self._lanzar(p)
            except Exception as ex:
                self.q.put(("log", _('Error en el vigilante: {0}').format(ex)))
            self._salir_ev.wait(4)

    def _bombear(self):
        try:
            while True:
                m = self.q.get_nowait()
                if m[0] == "log":
                    self._escribir(m[1])
                elif m[0] == "estado":
                    self.estados[m[1]] = m[2]
                    self._refrescar_lista()
                elif m[0] == "prog":
                    _, pid, i, total, nombre = m
                    if total == 0:                                   # todavía leyendo la lista de archivos
                        self.v_prog.set(nombre)
                        if self.estados.get(pid) != _('Leyendo archivos…'):
                            self.estados[pid] = _('Leyendo archivos…')
                            self._refrescar_lista()
                    else:
                        self.barra.configure(maximum=max(total, 1), value=i)
                        self.v_prog.set(f"{nombre}   ({i + 1}/{total})")
                        if self.estados.get(pid) != _('Respaldando…'):
                            self.estados[pid] = _('Respaldando…')
                            self._refrescar_lista()
                elif m[0] == "fin":
                    self._fin(m[1], m[2])
                    self._actualizar_bandeja()
                elif m[0] == "tray":
                    self._accion_bandeja(m[1])
        except queue.Empty:
            pass
        self.after(150, self._bombear)

    def _fin(self, pid, res):
        p = next((q for q in self.cfg["perfiles"] if q["id"] == pid), None)
        self.barra.configure(value=0)
        self.v_prog.set("")
        if not p:
            return
        if not res.get("ok"):
            motivo = res.get("motivo", "?")
            self.estados[pid] = _('No se pudo: ') + motivo
            self.log(f"[{p['nombre']}] {self.estados[pid]}")
            espera = 30 if any(k in motivo for k in ("bloquead", "autoriz", "responde", "Solo cargar",
                                                      "locked", "authoriz", "respond", "Charging only")) else 300
            self.ultima_vez[pid] = time.time() - REPETIR + espera        # reintenta solo, sin molestar
        else:
            p["ultimo"] = time.strftime("%d/%m/%Y %H:%M")
            self.estados[pid] = (_('Detenido') if res.get("detenido") else _('Al día ✔'))
            self._guardar()
            if res.get("guardia"):
                if messagebox.askyesno(
                        _('Confirmar borrados'),
                        _((('En «{0}» desaparecieron {1} archivos del origen (más de la mitad).\n'
                            '\n'
                            '¿Es correcto? Si dices que sí, se mandan a la papelera ({2} días, recuperables).\n'
                            'Si el USB se leyó mal, di que no.'))).format(p['nombre'], res['guardia'], p.get('dias_papelera', 30))):
                    self._lanzar(p, forzar=True)
                else:
                    self.estados[pid] = _('Pendiente de confirmar')
        self._refrescar_lista()

    def _escribir(self, msg):
        self.txt.configure(state="normal")
        tag = ()
        bajo = msg.lower()
        if any(k in bajo for k in ("error", "no pude", "could not")):
            tag = ("error",)
        elif any(k in bajo for k in ("aviso", "sin espacio", "se alcanzó", "notice", "warning", "out of space", "was reached")):
            tag = ("aviso",)
        elif "terminado" in bajo or "finished" in bajo:
            tag = ("ok",)
        self.txt.insert("end", f"[{time.strftime('%H:%M:%S')}] {msg}\n", tag)
        if int(self.txt.index("end-1c").split(".")[0]) > 1500:
            self.txt.delete("1.0", "300.0")
        self.txt.see("end")
        self.txt.configure(state="disabled")

    # ---- bandeja del sistema (junto al reloj)
    def _enganchar_clic_aviso(self, pystray):
        """Al hacer clic en una notificación (NIN_BALLOONUSERCLICK) se abre la ventana, esté oculta o minimizada.
        pystray no lo expone, así que se intercepta su manejador de mensajes del icono; si cambia, no pasa nada."""
        clase = pystray.Icon
        if getattr(clase, "_francos_enganchado", False) or not hasattr(clase, "_on_notify"):
            return
        original = clase._on_notify
        cola = self.q

        def _on_notify(icono, *a, **k):
            try:
                if any(isinstance(v, int) and (v & 0xFFFF) in (0x405, 0x404) for v in a[-1:]):    # clic en el aviso
                    cola.put(("tray", "abrir"))
            except Exception:
                pass
            return original(icono, *a, **k)
        clase._on_notify = _on_notify
        clase._francos_enganchado = True

    def _iniciar_bandeja(self):
        try:
            import pystray
            from PIL import Image
            img = Image.open(recurso("FrancOS_Backup.png")).convert("RGBA")
        except Exception as ex:
            self.log(_(('No pude mostrar el icono junto al reloj; la ventana se minimizará a la barra'
                         ' de tareas.')))
            return
        gris = img.convert("L").convert("RGBA")
        gris.putalpha(img.getchannel("A"))
        self._img_on, self._img_off = img, gris

        def aviso(accion):
            return lambda icon, item: self.q.put(("tray", accion))
        menu = pystray.Menu(
            pystray.MenuItem(lambda item: _("Abrir FrancOS Backup"), aviso("abrir"), default=True),
            pystray.MenuItem(lambda item: _("▶  Reanudar respaldo automático") if not self.cfg.get("auto_activo")
                             else _("⏸  Pausar respaldo automático"), aviso("pausa")),
            pystray.MenuItem(lambda item: _("Respaldar todo ahora"), aviso("ahora")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(lambda item: _("Salir"), aviso("salir")))
        try:
            self._enganchar_clic_aviso(pystray)
            self.tray = pystray.Icon("FrancOS_Backup", self._img_on, "FrancOS Backup", menu)
            self.tray.run_detached()
        except Exception as ex:
            self.tray = None
            self.log(_('No pude crear el icono de bandeja: {0}').format(ex))

    def _actualizar_bandeja(self):
        if not self.tray:
            try:
                self._estado_pie()
            except Exception:
                pass
            return
        try:
            activo = bool(self.cfg.get("auto_activo"))
            trabajando = any(l.locked() for l in self.locks.values())
            self.tray.icon = self._img_on if activo else self._img_off
            self.tray.title = (_('FrancOS Backup — respaldando…') if trabajando else
                               _('FrancOS Backup — vigilando') if activo else _('FrancOS Backup — en pausa'))
            self.tray.update_menu()
        except Exception:
            pass
        try:
            self._estado_pie()
        except Exception:
            pass

    def _mostrar(self):
        r = self.winfo_toplevel()
        r.deiconify()
        r.state("normal")
        r.lift()
        r.focus_force()

    def _accion_bandeja(self, accion):
        if accion == "titulo":
            self._actualizar_bandeja()
        elif accion == "abrir":
            self._mostrar()
        elif accion == "pausa":
            self.v_auto.set(not self.cfg.get("auto_activo", True))
            self._cambiar_auto()
        elif accion == "ahora":
            n = 0
            for p in list(self.cfg["perfiles"]):
                if p["activo"]:
                    self._lanzar(p, manual=True)
                    n += 1
            if not n:
                self.log(_('No hay perfiles activos para respaldar.'))
        elif accion == "salir":
            if any(l.locked() for l in self.locks.values()):
                self._mostrar()
            self.salir(False)

    # ---- cierre
    def al_cerrar(self):
        if self.tray:
            self.winfo_toplevel().withdraw()                     # desaparece; queda en la bandeja
            if not self.cfg.get("aviso_minimizar"):
                self.cfg["aviso_minimizar"] = True
                self._guardar()
                try:
                    self.tray.notify(_('Sigo vigilando aquí. Clic derecho en el icono para abrir, pausar o salir.'),
                                     "FrancOS Backup")
                except Exception:
                    pass
            return
        vigilando = self.cfg.get("auto_activo") and any(p["activo"] for p in self.cfg["perfiles"])
        if vigilando:
            self.winfo_toplevel().iconify()
        else:
            self.salir(False)

    def salir(self, confirmar=True):
        if any(l.locked() for l in self.locks.values()):
            if not messagebox.askyesno(_('Salir'), _('Hay un respaldo en curso. ¿Detenerlo y salir?')):
                return
        elif confirmar and not messagebox.askyesno(_('Salir'), _('¿Cerrar FrancOS Backup? Dejará de vigilar los orígenes.')):
            return
        self._salir_ev.set()
        for s in self.stops.values():
            s.set()
        if self.tray:
            try:
                self.tray.stop()
            except Exception:
                pass
        self.winfo_toplevel().destroy()


# --------------------------------------------------------------------------- editor de perfil
class EditorPerfil(Ventana):
    def __init__(self, app, perfil, nuevo, al_guardar):
        super().__init__(app)
        self.app, self.p, self.nuevo, self.al_guardar = app, copy.deepcopy(perfil), nuevo, al_guardar
        self.title(_('Nuevo perfil') if nuevo else _('Editar perfil'))
        self.transient(app.winfo_toplevel())
        self.resizable(False, False)
        self.opciones = []                                   # [(texto, dict con serie/etiqueta/raiz)]
        o = self.p["origen"]
        self.v_nombre = tk.StringVar(value=self.p["nombre"])
        self.v_activo = tk.BooleanVar(value=self.p["activo"])
        self.v_recordar_p = tk.BooleanVar(value=self.p.get("recordar", True))
        self.v_modo = tk.StringVar(value=self.p["modo"])
        self.v_tipo = tk.StringVar(value=o.get("tipo", "unidad"))
        self.v_unidad = tk.StringVar()
        self.v_fijas = tk.BooleanVar(value=False)
        es_adb = o.get("tipo") == "adb"
        self.v_carpeta = tk.StringVar(value=o.get("carpeta", "") if o.get("tipo") == "carpeta" else "")
        self.v_tel = tk.StringVar()
        es_mtp = o.get("tipo") == "mtp"
        self.v_mtp = tk.StringVar()
        self.v_rutamtp = tk.StringVar(value=o.get("carpeta", "DCIM") if es_mtp else "DCIM")
        self.mtps, self._mtp_res = [], []
        self.v_rutatel = tk.StringVar(value=o.get("carpeta", "") if es_adb else "/sdcard/DCIM")
        self.telefonos = []
        self.v_sub = tk.StringVar(value=self.p.get("subcarpeta", ""))
        self.v_ext = tk.StringVar(value=self.p.get("extensiones", ""))
        self.v_dest = tk.StringVar(value=self.p.get("destino", ""))
        self.v_dias = tk.IntVar(value=int(self.p.get("dias_papelera", 30)))
        self.v_gb = tk.DoubleVar(value=round(self.p.get("max_bytes", 20 * GB) / GB, 1))
        self._construir()
        self._refrescar_unidades()
        self._refrescar_telefonos()
        self._refrescar_mtp()
        self._cambio_modo()
        self._mostrar_tipo()
        self._actualizar_limites()
        self.grab_set()
        self.focus_set()

    def _fila(self, f, r, texto, arriba=4):
        ttk.Label(f, text=texto, style="Sub.TLabel").grid(row=r, column=0, sticky="nw", pady=(arriba, 0), padx=(0, 18))

    def _sep(self, f, r, arriba=10, abajo=10, col=0):
        ttk.Separator(f, orient="horizontal").grid(row=r, column=col, columnspan=3 - col, sticky="ew",
                                                   pady=(arriba, abajo))

    def _construir(self):
        f = ttk.Frame(self)
        f.pack(padx=28, pady=22)
        # columnas: 0 = etiquetas · 1 = contenido (se estira) · 2 = botones, todos del mismo ancho
        f.columnconfigure(1, weight=1)
        f.columnconfigure(2, minsize=132)
        grupos = {"unidad": [], "mtp": [], "adb": [], "carpeta": []}
        self._grupos = grupos
        BX = dict(sticky="ew", padx=(10, 0), pady=3)                 # botones de la derecha, todos iguales

        def combo(g, r, var, **kw):
            c = ttk.Combobox(f, textvariable=var, width=40, **kw)
            c.grid(row=r, column=1, sticky="ew", pady=3)
            grupos[g].append(c)
            return c

        def boton(g, r, texto, cmd):
            b = ttk.Button(f, text=texto, command=cmd)
            b.grid(row=r, column=2, **BX)
            if g:
                grupos[g].append(b)
            return b

        def texto(g, r, t, col=1, span=2, **kw):
            l = ttk.Label(f, text=t, style="Sub.TLabel", **kw)
            l.grid(row=r, column=col, columnspan=span, sticky="w")
            grupos[g].append(l)
            return l

        # --- nombre
        self._fila(f, 0, _('Nombre'), 9)
        e = ttk.Entry(f, textvariable=self.v_nombre)
        e.grid(row=0, column=1, sticky="ew", pady=3)
        chk = ttk.Frame(f)
        chk.grid(row=0, column=2, sticky="w", padx=(10, 0))
        ttk.Checkbutton(chk, text=_('Activo'), variable=self.v_activo).pack(anchor="w")
        ttk.Checkbutton(chk, text=_('Avisarme si lleva días sin respaldar'),
                        variable=self.v_recordar_p).pack(anchor="w")
        self._sep(f, 1)

        # --- cómo guardar
        self._fila(f, 2, _('¿Cómo guardar?'), 4)
        fm = ttk.Frame(f)
        fm.grid(row=2, column=1, columnspan=2, sticky="w")
        ttk.Radiobutton(fm, text=_(('Dashcam / CCTV — copia lo nuevo; si se llena, borra lo MÁS VIEJO\n'
                                     'Ideal: GoPro de la moto (origen: «Teléfono o cámara por cable»), cámaras de '
                                     'seguridad')),
                        variable=self.v_modo, value="rotacion", command=self._cambio_modo).pack(anchor="w", pady=(2, 8))
        ttk.Radiobutton(fm, text=_(('Teléfono / carpetas — espejo; lo borrado va a una papelera (30 días)\n'
                                     'Ideal: fotos y archivos del teléfono, documentos')),
                        variable=self.v_modo, value="espejo", command=self._cambio_modo).pack(anchor="w", pady=(0, 2))
        self._sep(f, 3)

        # --- de dónde copiar
        self._fila(f, 4, _('¿De dónde copiar?'), 2)
        self._radio(f, 4, _('Memoria USB, tarjeta SD o disco (aparece con letra, como E:)'), "unidad")
        self.cb = combo("unidad", 5, self.v_unidad, state="readonly")
        boton("unidad", 5, _('Actualizar'), self._refrescar_unidades)
        c = ttk.Checkbutton(f, text=_('Incluir discos fijos / externos'), variable=self.v_fijas,
                            command=self._refrescar_unidades)
        c.grid(row=6, column=1, sticky="w", pady=(2, 0))
        grupos["unidad"].append(c)
        self._sep(f, 7, 12, 8, 1)

        self._radio(f, 8, _('Teléfono o cámara conectados por cable (GoPro, celular…)'), "mtp")
        boton(None, 8, _('Probar lectura'), self._probar_mtp)
        self.cb_mtp = combo("mtp", 9, self.v_mtp, state="normal")
        boton("mtp", 9, _('Buscar'), lambda: (self._elegir_tipo("mtp"), self._refrescar_mtp()))
        self.cb_rutamtp = combo("mtp", 10, self.v_rutamtp, values=RUTAS_MTP)
        l = ttk.Label(f, text=_('carpeta del aparato'), style="Sub.TLabel")
        l.grid(row=10, column=2, sticky="w", padx=(10, 0))
        grupos["mtp"].append(l)
        texto("mtp", 11, _(('Aparecen en «Este equipo» con su nombre, sin letra. Enciéndelos, '
                             'desbloquéalos y, si es un teléfono, elige «Transferencia de archivos» en la '
                             'notificación USB.')),
              wraplength=520, justify="left").grid_configure(pady=(2, 0))
        self._sep(f, 12, 12, 8, 1)

        self._radio(f, 13, _('Teléfono por ADB (avanzado, requiere depuración USB)'), "adb")
        boton(None, 13, _('Diagnóstico'), lambda: DiagnosticoDialog(
            self, _('Diagnóstico del teléfono (ADB)'), motor.diagnostico_adb, self._refrescar_telefonos))
        self.cb_tel = combo("adb", 14, self.v_tel, state="readonly")
        boton("adb", 14, _('Buscar'), self._refrescar_telefonos)
        self.cb_ruta = combo("adb", 15, self.v_rutatel, values=RUTAS_TELEFONO)
        l = ttk.Label(f, text=_('carpeta del aparato'), style="Sub.TLabel")
        l.grid(row=15, column=2, sticky="w", padx=(10, 0))
        grupos["adb"].append(l)
        self.l_adb = texto("adb", 16, "", span=1, wraplength=380, justify="left")
        self.b_adb = boton("adb", 16, _('Elegir adb.exe…'), self._elegir_adb)
        self._sep(f, 17, 12, 8, 1)

        self._radio(f, 18, _('Una carpeta de este PC'), "carpeta")
        e = ttk.Entry(f, textvariable=self.v_carpeta)
        e.grid(row=19, column=1, sticky="ew", pady=3)
        grupos["carpeta"].append(e)
        boton("carpeta", 19, _('Examinar…'), lambda: self._examinar(self.v_carpeta))
        self._sep(f, 20, 14, 10)

        # bloques que se pueden pulsar para elegir su opción
        for w, t in ((self.cb, "unidad"), (self.cb_mtp, "mtp"), (self.cb_rutamtp, "mtp"),
                     (self.cb_tel, "adb"), (self.cb_ruta, "adb")):
            w.bind("<FocusIn>", lambda e, t=t: self._elegir_tipo(t), add="+")
            w.bind("<<ComboboxSelected>>", lambda e, t=t: self._elegir_tipo(t), add="+")

        # --- detalles
        self._fila(f, 21, _('Subcarpeta'), 9)
        fs = ttk.Frame(f)
        fs.grid(row=21, column=1, columnspan=2, sticky="w", pady=3)
        ttk.Entry(fs, textvariable=self.v_sub, width=18).pack(side="left")
        ttk.Label(fs, text=_('   opcional, ej. DCIM (vacío = todo el origen)'), style="Sub.TLabel").pack(side="left")

        self._fila(f, 22, _('Tipos de archivo'), 9)
        ttk.Entry(f, textvariable=self.v_ext).grid(row=22, column=1, columnspan=2, sticky="ew", pady=3)
        ttk.Label(f, text=_('ej: .mp4 .mov .jpg   —   vacío = todos los archivos'), style="Sub.TLabel").grid(
            row=23, column=1, columnspan=2, sticky="w")

        self._fila(f, 24, _('Carpeta destino'), 16)
        self.e_dest = ttk.Entry(f, textvariable=self.v_dest)
        self.e_dest.grid(row=24, column=1, sticky="ew", pady=(10, 3))
        self.e_dest.bind("<FocusOut>", lambda e: self._actualizar_limites())
        b = ttk.Button(f, text=_('Examinar…'), command=self._examinar_dest)
        b.grid(row=24, column=2, sticky="ew", padx=(10, 0), pady=(10, 0))
        ttk.Label(f, text=_('Aquí se guardan las copias. No uses la misma carpeta que el origen.'),
                  style="Sub.TLabel").grid(row=25, column=1, columnspan=2, sticky="w")

        self._fila(f, 26, _('Espacio máximo'), 15)
        fg = ttk.Frame(f)
        fg.grid(row=26, column=1, columnspan=2, sticky="ew", pady=(10, 0))
        fila = ttk.Frame(fg)
        fila.pack(fill="x")
        self.l_min = ttk.Label(fila, text=_('mín'), style="Sub.TLabel")
        self.l_min.pack(side="left")
        self.l_val = ttk.Label(fila, text="", style="Valor.TLabel")
        self.l_val.pack(side="left", expand=True)
        self.l_max = ttk.Label(fila, text=_('máx'), style="Sub.TLabel")
        self.l_max.pack(side="right")
        self.escala = ttk.Scale(fg, from_=1, to=100, orient="horizontal", variable=self.v_gb,
                                command=self._mover_escala)
        self.escala.pack(fill="x", pady=2)
        self.l_info = ttk.Label(fg, text="", style="Sub.TLabel")
        self.l_info.pack(anchor="w")

        self._fila(f, 27, _('Papelera'), 14)
        fp = ttk.Frame(f)
        fp.grid(row=27, column=1, columnspan=2, sticky="w", pady=(8, 0))
        self.sp = ttk.Spinbox(fp, from_=1, to=365, textvariable=self.v_dias, width=5)
        self.sp.pack(side="left")
        ttk.Label(fp, text=_('   días antes de eliminar definitivamente (solo en «Teléfono / carpetas»)'),
                  style="Sub.TLabel").pack(side="left")

        bt = ttk.Frame(f)
        bt.grid(row=28, column=0, columnspan=3, sticky="e", pady=(22, 0))
        ttk.Button(bt, text=_('Cancelar'), command=self.destroy).pack(side="right", padx=(10, 0))
        ttk.Button(bt, text=_('Guardar'), style="Acento.TButton", command=self._ok).pack(side="right")

    def _radio(self, f, fila, texto, valor):
        ttk.Radiobutton(f, text=texto, variable=self.v_tipo, value=valor, command=self._mostrar_tipo).grid(
            row=fila, column=1, sticky="w", pady=(0, 3))

    # ---- origen
    def _elegir_tipo(self, t):
        if self.v_tipo.get() != t:
            self.v_tipo.set(t)
            self._mostrar_tipo()

    def _elegir_tipo(self, tipo):
        if self.v_tipo.get() != tipo:
            self.v_tipo.set(tipo)
            self._mostrar_tipo()

    def _mostrar_tipo(self):
        """El bloque avanzado de ADB solo se ve si eliges esa opción (así el editor cabe en pantallas pequeñas)."""
        sel = self.v_tipo.get()
        for k, ws in self._grupos.items():
            for w in ws:
                if k == sel:
                    w.grid()
                else:
                    w.grid_remove()
        try:
            self.geometry("")                                # que la ventana se ajuste al contenido visible
        except tk.TclError:
            pass

    def _refrescar_unidades(self):
        o = self.p["origen"]
        unidades = motor.listar_unidades(self.v_fijas.get())
        self.opciones = [(u["texto"], {"serie": u["serie"], "etiqueta": u["etiqueta"], "raiz": u["raiz"]})
                         for u in unidades]
        guardada = o.get("serie")
        if guardada and not any(d["serie"] == guardada for _, d in self.opciones):
            self.opciones.insert(0, (_('{0}  -  serie {1}-{2}  (no conectada ahora)').format(o.get('etiqueta', '?'), guardada[:4], guardada[4:]), {"serie": guardada, "etiqueta": o.get("etiqueta", ""), "raiz": ""}))
        self.cb["values"] = [t for t, _ in self.opciones]
        idx = next((i for i, (_, d) in enumerate(self.opciones) if d["serie"] == guardada), None)
        if idx is None and self.opciones and not guardada:
            idx = 0 if len(self.opciones) == 1 else None
        if idx is not None:
            self.cb.current(idx)
        elif not self.opciones:
            self.v_unidad.set(_('(no hay unidades extraíbles conectadas)') if os.name == "nt"
                              else _('(detección de unidades solo en Windows)'))

    def _refrescar_telefonos(self):
        o = self.p["origen"]
        tels = motor.listar_telefonos()
        self.telefonos = [(t["texto"], t) for t in tels]
        guardado = o.get("serie") if o.get("tipo") == "adb" else None
        if guardado and not any(t["serie"] == guardado for _, t in self.telefonos):
            self.telefonos.insert(0, (_('{0}  -  {1}  (no conectado ahora)').format(o.get('etiqueta', '?'), guardado),
                                      {"serie": guardado, "modelo": o.get("etiqueta", ""), "estado": "device"}))
        self.cb_tel["values"] = [t for t, _ in self.telefonos]
        idx = next((i for i, (_, t) in enumerate(self.telefonos) if t["serie"] == guardado), None)
        if idx is None and len(self.telefonos) == 1:
            idx = 0
        if idx is not None:
            self.cb_tel.current(idx)
        elif not self.telefonos:
            self.v_tel.set(_('(ADB no ve ningún teléfono: pulsa «Diagnóstico»)'))
        if motor.buscar_adb():
            self.l_adb.configure(text=_(('ADB encontrado. Si el teléfono sale «sin autorizar», míralo: acepta el aviso'
                                          ' de depuración.')))
            self.b_adb.state(["disabled"])
        else:
            self.l_adb.configure(text=_(('No encuentro adb.exe. Está en la carpeta de scrcpy o en platform-tools de '
                                          'Android.')))
            self.b_adb.state(["!disabled"])

    def _refrescar_mtp(self):
        self.v_mtp.set(_('Buscando teléfonos…'))
        self._mtp_res = None

        def tarea():
            try:
                self._mtp_res = motor.listar_dispositivos_mtp()
            except Exception:
                self._mtp_res = []
        threading.Thread(target=tarea, daemon=True).start()
        self.after(300, self._poll_mtp)

    def _poll_mtp(self):
        if not self.winfo_exists():
            return
        if self._mtp_res is None:
            self.after(300, self._poll_mtp)
            return
        o = self.p["origen"]
        guardado = o.get("etiqueta") if o.get("tipo") == "mtp" else None
        conectados = list(self._mtp_res)
        nombres = ([guardado] if guardado and guardado not in conectados else []) + conectados
        self.mtps = nombres
        self.cb_mtp["values"] = [n if n in conectados else _('{0}  (no conectado ahora)').format(n) for n in nombres]
        if guardado in nombres:
            self.cb_mtp.current(nombres.index(guardado))
        elif len(nombres) == 1:
            self.cb_mtp.current(0)
        elif not nombres:
            self.v_mtp.set(_('(Windows no ve ningún teléfono ni cámara: conéctalo, enciéndelo y desbloquéalo)'))
        else:
            self.v_mtp.set("")
        if self.nuevo and not self.opciones and self.mtps and self.v_tipo.get() == "unidad":
            self._elegir_tipo("mtp")

    def _mtp_elegido(self):
        i = self.cb_mtp.current()
        if 0 <= i < len(self.mtps):
            return self.mtps[i]
        t = self.v_mtp.get().strip()                         # también vale escribir el nombre tal cual sale en el Explorador
        if t and not t.startswith("(") and not t.startswith(_('Buscando')):
            return t.replace(_('(no conectado ahora)'), "").strip()
        return None

    def _probar_mtp(self):
        self._elegir_tipo("mtp")
        self._elegir_tipo("mtp")
        nombre = self._mtp_elegido() or ""
        ruta = self.v_rutamtp.get().strip() or "DCIM"
        ComprobacionDialog(self, nombre, ruta)

    def _elegir_adb(self):
        r = filedialog.askopenfilename(parent=self, title=_('Elige adb.exe'), filetypes=[("adb", "adb.exe"), (_('Todos'), "*.*")])
        if r:
            motor.ADB_RUTA = r
            self.app.cfg["adb_ruta"] = r
            self.app._guardar()
            self._refrescar_telefonos()

    def _examinar(self, var):
        r = filedialog.askdirectory(parent=self, title=_('Elige una carpeta'))
        if r:
            var.set(os.path.normpath(r))

    def _examinar_dest(self):
        self._examinar(self.v_dest)
        self._actualizar_limites()

    # ---- modo / límites
    def _cambio_modo(self):
        espejo = self.v_modo.get() == "espejo"
        self.sp.configure(state="normal" if espejo else "disabled")
        if self.nuevo:
            if espejo and self.v_ext.get().strip() == motor.EXT_VIDEO:
                self.v_ext.set("")
            elif not espejo and not self.v_ext.get().strip():
                self.v_ext.set(motor.EXT_VIDEO)

    def _actualizar_limites(self):
        dest = self.v_dest.get().strip()
        if not dest:
            self.escala.state(["disabled"])
            self.l_min.configure(text="")
            self.l_max.configure(text="")
            self.l_val.configure(text="")
            self.l_info.configure(text=_('Elige primero la carpeta destino para ver el espacio disponible.'))
            return
        libre, usado = motor.info_destino(dest, self.p["id"])
        tope = max(0.1, (libre + usado - motor.RESERVA_BYTES) / GB)
        minimo = min(1.0, tope)
        self.escala.configure(from_=minimo, to=tope)
        self.escala.state(["!disabled"])
        v = min(max(self.v_gb.get(), minimo), tope)
        self.v_gb.set(round(v, 1))
        self.l_min.configure(text=_('mín {0:.1f} GB').format(minimo))
        self.l_max.configure(text=_('máx {0:.1f} GB').format(tope))
        self.l_val.configure(text=f"{self.v_gb.get():.1f} GB")
        extra = _('  ·  este perfil ya usa {0}').format(fmt_bytes(usado)) if usado else ""
        self.l_info.configure(text=_('Libre en el disco destino: {0}{1}  (se deja siempre {2} libres)').format(fmt_bytes(libre), extra, fmt_bytes(motor.RESERVA_BYTES)))

    def _mover_escala(self, _=None):
        self.l_val.configure(text=f"{float(self.v_gb.get()):.1f} GB")

    # ---- guardar
    def _ok(self):
        p = self.p
        dest = self.v_dest.get().strip()
        o = p["origen"]
        if self.v_tipo.get() == "unidad" and self.cb.current() < 0 and self._mtp_elegido():
            self.v_tipo.set("mtp")
            self._mostrar_tipo()
        o["tipo"] = self.v_tipo.get()
        if o["tipo"] == "unidad":
            i = self.cb.current()
            if i < 0 or i >= len(self.opciones):
                return messagebox.showerror(_('Falta el origen'), _('Elige una unidad de la lista (conecta el USB y pulsa «Actualizar»).'), parent=self)
            d = self.opciones[i][1]
            o["serie"], o["etiqueta"] = d["serie"], d["etiqueta"]
            if d["raiz"] and dest and _dentro(dest, d["raiz"]):
                return messagebox.showerror(_('Destino inválido'), _('El destino no puede estar dentro del propio origen.'), parent=self)
        elif o["tipo"] == "mtp":
            nombre = self._mtp_elegido()
            if not nombre:
                return messagebox.showerror(_('Falta el teléfono'), _('Conecta y desbloquea el teléfono, pulsa «Buscar» y elígelo de la lista.'), parent=self)
            o["etiqueta"], o["serie"] = nombre, ""
            o["carpeta"] = (self.v_rutamtp.get().strip().replace("/", "\\").strip("\\") or "DCIM")
        elif o["tipo"] == "adb":
            i = self.cb_tel.current()
            if i < 0 or i >= len(self.telefonos):
                return messagebox.showerror(_('Falta el teléfono'), _('Conecta el teléfono con la depuración USB activada y pulsa «Buscar».'), parent=self)
            t = self.telefonos[i][1]
            if t["estado"] != "device":
                return messagebox.showerror(_('Teléfono sin autorizar'), _('Acepta el aviso de depuración USB en la pantalla del teléfono y pulsa «Buscar».'), parent=self)
            ruta = self.v_rutatel.get().strip().replace("\\", "/")
            if not ruta.startswith("/"):
                return messagebox.showerror(_('Carpeta del teléfono'), _('Escribe una ruta que empiece por /, por ejemplo /sdcard/DCIM.'), parent=self)
            o["serie"], o["etiqueta"], o["carpeta"] = t["serie"], t["modelo"], ruta.rstrip("/") or "/"
        else:
            carpeta = self.v_carpeta.get().strip()
            if not os.path.isdir(carpeta):
                return messagebox.showerror(_('Falta el origen'), _('La carpeta de origen no existe.'), parent=self)
            if dest and (_dentro(dest, carpeta) or _dentro(carpeta, dest)):
                return messagebox.showerror(_('Destino inválido'), _('El origen y el destino no pueden contenerse entre sí.'), parent=self)
            o["carpeta"] = os.path.normpath(carpeta)
        if not dest:
            return messagebox.showerror(_('Falta el destino'), _('Elige la carpeta destino.'), parent=self)
        nombre = self.v_nombre.get().strip() or (o.get("etiqueta") or _('Perfil')) + " → backup"
        p.update(nombre=nombre, activo=bool(self.v_activo.get()), recordar=bool(self.v_recordar_p.get()),
                 modo=self.v_modo.get(),
                 subcarpeta=self.v_sub.get().strip(), extensiones=self.v_ext.get().strip(),
                 destino=os.path.normpath(dest),
                 max_bytes=int(float(self.v_gb.get()) * GB),
                 dias_papelera=max(1, int(self.v_dias.get() or 30)))
        self.al_guardar(p)
        self.destroy()


# --------------------------------------------------------------------------- diagnóstico del teléfono
class AyudaDialog(Ventana):
    @property
    def TEXTO(self):
        return _((('CÓMO USAR FRANCOS · BACKUP\n'
                   '\n'
                   '1.  Pulsa «＋ Nuevo perfil». Un perfil es una cosa que quieres respaldar, por ejemplo «GoPro de la moto» o «Mi teléfono».\n'
                   '\n'
                   '2.  ¿Cómo guardar? Elige UNA:\n'
                   '     •  Dashcam / CCTV: guarda lo nuevo y, cuando se llena el espacio que le des, borra lo más viejo. Para la GoPro de la moto o cámaras de seguridad: si tienes 180 videos y no pasó nada, el más viejo se puede ir.\n'
                   '     •  Teléfono / carpetas: copia todo. Si borras algo en el aparato, el respaldo lo conserva 30 días en una papelera por si lo quieres recuperar. Para fotos y archivos del teléfono.\n'
                   '\n'
                   '3.  ¿De dónde copiar? Elige UNA:\n'
                   '     •  Memoria USB, tarjeta SD o disco: aparecen con letra (E:, F:…). Si sacas la tarjeta de la GoPro y la metes en el PC, es esta.\n'
                   '     •  Teléfono o cámara conectados por cable: aparecen en «Este equipo» con su nombre, sin letra. Es lo normal para un celular y para una GoPro conectada por USB. Pulsa «Buscar», elíjelo y luego «Probar lectura» para comprobar que todo funciona.\n'
                   '     •  Una carpeta de este PC.\n'
                   '\n'
                   '4.  Carpeta destino: dónde se guardan los respaldos en tu PC.\n'
                   '\n'
                   '5.  Espacio máximo: mueve la barra para decidir cuánto espacio puede usar este respaldo.\n'
                   '\n'
                   '6.  Pulsa «Guardar». Listo: cuando conectes el aparato, el respaldo empieza solo.\n'
                   '\n'
                   'DESPUÉS\n'
                   '•  Al cerrar la ventana el programa sigue funcionando junto al reloj (bandeja del sistema). Clic derecho en su icono: Abrir, Pausar, Salir.\n'
                   '•  «Respaldar ahora» fuerza un respaldo sin esperar.\n'
                   '•  «Activar / Desactivar» enciende o apaga un perfil sin borrarlo.\n'
                   '•  «Papelera…» (solo en Teléfono / carpetas) te deja recuperar archivos borrados.\n'
                   '•  El programa nunca borra ni cambia nada en tu teléfono o cámara: solo los lee.')))

    def __init__(self, app):
        super().__init__(app)
        self.title(_('¿Cómo se usa?'))
        self.transient(app.winfo_toplevel())
        f = ttk.Frame(self)
        f.pack(fill="both", expand=True, padx=20, pady=16)
        t = texto(f, "txt", width=82, height=26, font=(FUENTE, 10), wrap="word", padx=16, pady=12, spacing3=3)
        t.insert("1.0", self.TEXTO)
        t.configure(state="disabled")
        t.pack(fill="both", expand=True)
        ttk.Button(f, text=_('Entendido'), style="Acento.TButton", command=self.destroy).pack(anchor="e", pady=(10, 0))


class ComprobacionDialog(Ventana):
    """Comprueba el teléfono paso a paso, en lenguaje normal. Los detalles técnicos quedan ocultos."""
    def __init__(self, editor, dispositivo, ruta):
        super().__init__(editor)
        self.disp, self.ruta, self._res, self._tec_visible = dispositivo, ruta, None, False
        self.title(_('Comprobar la conexión'))
        self.transient(editor)
        f = ttk.Frame(self)
        f.pack(fill="both", expand=True, padx=20, pady=16)
        ttk.Label(f, text=_('Comprobación de la conexión'), style="Valor.TLabel").pack(anchor="w", pady=(0, 8))
        self.txt = texto(f, "txt", width=74, height=16, font=(FUENTE, 10), wrap="word", padx=14, pady=10,
                         state="disabled", spacing3=2)
        self.txt.pack(fill="both", expand=True)
        for tg, col in (("ok", "ok"), ("mal", "peligro"), ("aviso", "aviso")):
            self.txt.tag_config(tg, font=(FUENTE, 11, "bold"))
            tema.reg_tag(self.txt, tg, foreground=col)
        self.txt.tag_config("det", lmargin1=26, lmargin2=26, spacing3=8)
        tema.reg_tag(self.txt, "det", foreground="txt2")
        self.tec = texto(f, "txt2", width=74, height=7, font=("Consolas", 9), wrap="word")
        bt = ttk.Frame(f)
        bt.pack(fill="x", pady=(10, 0))
        ttk.Button(bt, text=_('Volver a probar'), style="Acento.TButton", command=self._lanzar).pack(side="left")
        self.b_tec = ttk.Button(bt, text=_('Ver detalles técnicos'), command=self._alternar_tec)
        self.b_tec.pack(side="left", padx=8)
        ttk.Button(bt, text=_('Copiar informe'), command=self._copiar).pack(side="left")
        ttk.Button(bt, text=_('Cerrar'), command=self.destroy).pack(side="right")
        self._lanzar()

    def _escribir(self, partes):
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        for texto, tag in partes:
            self.txt.insert("end", texto, tag)
        self.txt.configure(state="disabled")

    def _lanzar(self):
        self._res = None
        self._escribir([("Comprobando…\n", "aviso"),
                        (_('Windows está leyendo el aparato; puede tardar unos segundos.'), "det")])
        threading.Thread(target=self._trabajo, daemon=True).start()
        self.after(300, self._esperar)

    def _trabajo(self):
        try:
            self._res = motor.comprobar_telefono(self.disp, self.ruta)
        except Exception as ex:
            self._res = ([("mal", _('No pude completar la comprobación'),
                           _(('Cierra esta ventana y vuelve a intentarlo. Si sigue igual, usa «Copiar '
                               'informe» y envíalo a soporte.')))],
                         _('Excepción: {0}').format(ex))

    def _esperar(self):
        if not self.winfo_exists():
            return
        if self._res is None:
            self.after(300, self._esperar)
            return
        pasos, tecnico = self._res
        iconos = {"ok": "✔  ", "mal": "✖  ", "aviso": "!  "}
        partes = []
        for estado, titulo, detalle in pasos:
            partes.append((iconos[estado] + titulo + "\n", estado))
            if detalle:
                partes.append((detalle + "\n", "det"))
            else:
                partes.append(("\n", "det"))
        self._escribir(partes)
        self.tec.delete("1.0", "end")
        self.tec.insert("1.0", tecnico)

    def _alternar_tec(self):
        self._tec_visible = not self._tec_visible
        if self._tec_visible:
            self.tec.pack(fill="x", pady=(8, 0), before=self.b_tec.master)
            self.b_tec.configure(text=_('Ocultar detalles técnicos'))
        else:
            self.tec.pack_forget()
            self.b_tec.configure(text=_('Ver detalles técnicos'))

    def _copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self.tec.get("1.0", "end").strip())


class DiagnosticoDialog(Ventana):
    def __init__(self, editor, titulo, funcion, despues=None):
        super().__init__(editor)
        self.editor, self._res, self.funcion, self.despues = editor, None, funcion, despues
        self.title(titulo)
        self.transient(editor)
        f = ttk.Frame(self)
        f.pack(fill="both", expand=True, padx=16, pady=14)
        self.txt = texto(f, "acento_claro", width=92, height=20, font=("Consolas", 9), wrap="word")
        self.txt.pack(fill="both", expand=True)
        self.txt.insert("1.0", _('Comprobando… (puede tardar unos segundos)'))
        bt = ttk.Frame(f)
        bt.pack(fill="x", pady=(10, 0))
        ttk.Button(bt, text=_('Copiar'), command=self._copiar).pack(side="left")
        ttk.Button(bt, text=_('Cerrar'), command=self.destroy).pack(side="right")
        threading.Thread(target=self._trabajo, daemon=True).start()
        self.after(250, self._esperar)

    def _trabajo(self):
        try:
            self._res = self.funcion()
        except Exception as ex:
            self._res = _('Error en el diagnóstico: {0}').format(ex)

    def _esperar(self):
        if self._res is None:
            self.after(250, self._esperar)
            return
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", self._res)
        if self.despues:
            self.despues()

    def _copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self.txt.get("1.0", "end").strip())


# --------------------------------------------------------------------------- papelera
class PapeleraDialog(Ventana):
    def __init__(self, app, perfil):
        super().__init__(app)
        self.app, self.p = app, perfil
        self.title(_('Papelera — {0}').format(perfil['nombre']))
        self.transient(app.winfo_toplevel())
        f = ttk.Frame(self)
        f.pack(fill="both", expand=True, padx=18, pady=16)
        ttk.Label(f, style="Sub.TLabel", text=_(('Archivos que ya no están en el origen. Se eliminan definitivamente a los {0}'
                                                  ' días.')).format(perfil.get('dias_papelera', 30))).pack(anchor="w", pady=(0, 8))
        cols = ("archivo", "borrado", "quedan", "tam", "motivo")
        self.arbol = ttk.Treeview(f, columns=cols, show="headings", height=12, selectmode="extended")
        for c, t, w in (("archivo", _('Archivo'), 330), ("borrado", _('Enviado'), 120), ("quedan", _('Quedan'), 70),
                        ("tam", _('Tamaño'), 80), ("motivo", _('Motivo'), 150)):
            self.arbol.heading(c, text=t)
            self.arbol.column(c, width=w, anchor="w")
        self.arbol.pack(fill="both", expand=True)
        bt = ttk.Frame(f)
        bt.pack(fill="x", pady=(10, 0))
        ttk.Button(bt, text=_('Restaurar seleccionados'), style="Acento.TButton", command=self._restaurar).pack(side="left")
        ttk.Button(bt, text=_('Abrir carpeta de la papelera'),
                   command=lambda: abrir_carpeta(os.path.join(perfil["destino"], motor.CARPETA_PAPELERA))).pack(side="left", padx=8)
        ttk.Button(bt, text=_('Cerrar'), command=self.destroy).pack(side="right")
        self._cargar()

    def _cargar(self):
        self.arbol.delete(*self.arbol.get_children())
        for e in motor.listar_papelera(self.p):
            self.arbol.insert("", "end", iid=e["ruta"], values=(
                e["orig"], time.strftime("%d/%m/%Y %H:%M", time.localtime(e["borrado"])),
                _("{0} d").format(e['quedan_dias']), fmt_bytes(e["tam"]), _(e.get("motivo", ""))))

    def _restaurar(self):
        sel = self.arbol.selection()
        if not sel:
            return messagebox.showinfo(_('Papelera'), _('Selecciona uno o más archivos.'), parent=self)
        lock = self.app.locks.get(self.p["id"])
        if lock and lock.locked():
            return messagebox.showinfo(_('Papelera'), _('Hay un respaldo en curso; espera a que termine.'), parent=self)
        n = 0
        for ruta in sel:
            if motor.restaurar(self.p, ruta):
                n += 1
        self.app.log(_('[{0}] Restaurados desde la papelera: {1}').format(self.p['nombre'], n))
        self._cargar()


# --------------------------------------------------------------------------- arranque
def instancia_unica():
    if os.name != "nt":
        return True
    import ctypes
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\FrancOS_FrancoBackup")
    return ctypes.windll.kernel32.GetLastError() != 183       # 183 = ya existe


def main():
    if not instancia_unica():
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo("FrancOS Backup", _('FrancOS Backup ya está abierto (revisa la barra de tareas).'))
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    cfg0 = motor.cargar_config()
    i18n.poner_idioma(cfg0.get("idioma", "es"))
    tema.fijar(tema.resolver(cfg0.get("tema_pref") or cfg0.get("tema", "dark")))
    root = tk.Tk()
    root.title("FrancOS · Backup")
    root.geometry("1080x720")
    root.minsize(980, 620)
    try:
        root.iconbitmap(default=recurso("FrancOS_Backup.ico"))      # también para editor, ayuda y demás ventanas
    except Exception:
        pass
    aplicar_tema(root)
    app = App(root, standalone=True)
    root.after(200, lambda: tema.barra_titulo(root))
    root.protocol("WM_DELETE_WINDOW", app.al_cerrar)
    if "--minimizado" in sys.argv:
        root.after(250, root.withdraw if app.tray else root.iconify)
    root.mainloop()


if __name__ == "__main__":
    main()
