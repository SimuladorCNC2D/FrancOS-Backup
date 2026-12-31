# -*- coding: utf-8 -*-
"""Piezas de interfaz de FrancOS Backup: botón de tema animado, barra inferior y ventanas informativas.

Mismo comportamiento que la calculadora y el simulador CNC de FrancOS (botón día/noche con texto que se
desliza, icono sol/luna, selector ES/EN, «Páginas recomendadas», Términos, Acerca de y Novedades).
"""
import io
import base64
import webbrowser
import tkinter as tk
from tkinter import ttk

import tema
from tema import c
import random
from i18n import _
import i18n

FUENTE = "Segoe UI"
URL_GITHUB = "https://github.com/SimuladorCNC2D"
CORREO = "francos.dev@outlook.com"
URL_PAGINA = "https://simuladorcnc2d.github.io/FrancOS-Backup/"
SITIOS = [      # (emoji de respaldo, imagen en la carpeta previews, dirección)
    ("🧮", "calculadora.png", "https://simuladorcnc2d.github.io/Calculadora-Laboral-y-Financiera-RD/"),
    ("📐", "simulador.png", "https://simuladorcnc2d.github.io/"),
]


def _miniatura(nombre, ancho=190, alto=112):
    """Imagen de la carpeta «previews» recortada a ancho×alto (como object-fit: cover). None si no existe."""
    import os
    import sys
    bases = [getattr(sys, "_MEIPASS", None), os.path.dirname(os.path.abspath(__file__)),
             os.path.dirname(os.path.abspath(sys.argv[0] or "."))]
    for b in bases:
        if not b:
            continue
        ruta = os.path.join(b, "previews", nombre)
        if os.path.isfile(ruta):
            try:
                from PIL import Image
                im = Image.open(ruta).convert("RGB")
                k = max(ancho / im.width, alto / im.height)
                im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
                x, y = (im.width - ancho) // 2, (im.height - alto) // 2
                return _foto(im.crop((x, y, x + ancho, y + alto)))
            except Exception:
                return None
    return None
_GH = ("iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAAAAACpleexAAACR0lEQVR42p2UT0hUURTGP+/8qbExQWeYmbAh2iRRCAlTadCfdQliQUG1aCst3ImT0SKiYhAUQxO3tglzlQhSKtJGCKIoCCJrcibIMSsGmnH+fC3Oe2/ejPe56Nt8Z879vTnv3nPuq4NdruNnj7VG/MimP75eWCnBQdGHKdq0dn+/FgtObLFG+fHAdu7qBjXKXKnBvJN00GOPndszR0fN1lc4zyx30LzXAie5o8atfZAkx84nvlUD30e67pIkLxvnIvuNAZ6+nyy8X5iZfvl2i9lBHxAlSa43AwAm5Hk3ADR3Gq++K9YCAMiQJB8BQFTOOa/v1leSZK4FCr1yUN5mHecKyf/3Ai6zvx068GBZFpMKHQb3RF96yFiOIU7zLbTaa4xAv2qXxNyaHvzzVLxdHZJgyWlIF8VaVViCtBOYEgsrvwR1TqASa1BFCQJOYFCsqDISRJzAfWIZtS7BaSfwjNgP9UWCE0E95zsn/lktG00d0IN9jeLLaDOvprbXR34by0ehzLHePLWdazMnZlUBt0j++lQmSyMHqrHIvbx5K/oBhPJkAoffkCwu3u5uMg64Kz5f+XLkggAwSnLKFUiSJD8YnXK/sl+zIQBAY5pkHJ05krxu1r1g41INkrtEMhvByaX8+vOwCTbZwItmMkFyrGbDdQWLe1CZkGdk6aaqJq2tzKjKePmmuoHVFxvllhtFEyy4xaev/bUXumM8vttKlSQxXFMIPdKE+mow1aO5b8M5kn7rd5nMjTbqh3kg+a5SaCU9GMJ/6B+MsyH081dePAAAAABJRU5ErkJggg==")


# --------------------------------------------------------------------------- ventana base
class Ventana(tk.Toplevel):
    """Ventana secundaria que se abre centrada sobre la ventana principal, esté en el monitor que esté."""
    def __init__(self, padre, *a, **k):
        super().__init__(padre, *a, **k)
        self._quiere_grab = False
        self._padre = padre.winfo_toplevel()
        self.withdraw()
        tema.reg(self, bg="bg")
        self.bind("<Escape>", lambda e: self.destroy())
        self.after_idle(self._colocar)

    def grab_set(self):
        self._quiere_grab = True
        if self.winfo_viewable():
            super().grab_set()

    def _colocar(self):
        try:
            if not self.winfo_exists():
                return
            self.update_idletasks()
            p = self._padre
            w, h = self.winfo_reqwidth(), self.winfo_reqheight()
            x = p.winfo_rootx() + (p.winfo_width() - w) // 2
            y = p.winfo_rooty() + (p.winfo_height() - h) // 2
            self.geometry(f"{w}x{h}+{x}+{y}")
        except tk.TclError:
            pass
        try:
            tema.barra_titulo(self)                      # barra de título con el tema activo
            self.deiconify()
            self.lift()
            if self._quiere_grab:
                self.update()
                super().grab_set()
        except tk.TclError:
            pass


# --------------------------------------------------------------------------- utilidades de animación
def bezier(x1, y1, x2, y2):
    """Equivalente de CSS cubic-bezier(x1, y1, x2, y2): devuelve f(progreso) -> valor."""
    def punto(t, a, b):
        return 3 * (1 - t) ** 2 * t * a + 3 * (1 - t) * t ** 2 * b + t ** 3

    def f(x):
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _i in range(24):
            m = (lo + hi) / 2
            if punto(m, x1, x2) < x:
                lo = m
            else:
                hi = m
        return punto((lo + hi) / 2, y1, y2)
    return f


SUAVE_TEXTO = bezier(0.34, 1.2, 0.64, 1)      # .theme-text-wrapper span
SUAVE_DECO = bezier(0.34, 1.56, 0.64, 1)      # .deco-icon


def _icono_pil(noche, grados=0.0, escala=1.0, alfa=1.0, tam=22):
    from PIL import Image, ImageDraw
    k = 4
    S = tam * k
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    m = S / 2
    if noche:                                           # 🌙 luna creciente
        r = S * 0.34
        d.ellipse([m - r, m - r, m + r, m + r], fill=(252, 211, 77, 255))
        r2 = S * 0.30
        d.ellipse([m - r2 + S * 0.20, m - r2 - S * 0.10, m + r2 + S * 0.20, m + r2 - S * 0.10], fill=(0, 0, 0, 0))
        hueco = Image.new("L", (S, S), 0)
        ImageDraw.Draw(hueco).ellipse([m - r2 + S * 0.20, m - r2 - S * 0.10, m + r2 + S * 0.20, m + r2 - S * 0.10], fill=255)
        base = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(base).ellipse([m - r, m - r, m + r, m + r], fill=(252, 211, 77, 255))
        a = base.getchannel("A")
        a.paste(0, mask=hueco)
        base.putalpha(a)
        im = base
    else:                                               # ☀️ sol
        import math
        r = S * 0.19
        d.ellipse([m - r, m - r, m + r, m + r], fill=(251, 146, 60, 255))
        for i in range(8):
            ang = math.radians(i * 45)
            d.line([m + math.cos(ang) * S * 0.27, m + math.sin(ang) * S * 0.27,
                    m + math.cos(ang) * S * 0.42, m + math.sin(ang) * S * 0.42], fill=(251, 191, 36, 255), width=max(2, S // 11))
    if grados:
        im = im.rotate(-grados, resample=Image.BICUBIC)
    if escala != 1.0:
        n = max(2, int(S * escala))
        im = im.resize((n, n), Image.LANCZOS)
        lienzo = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        lienzo.paste(im, ((S - n) // 2, (S - n) // 2), im)
        im = lienzo
    if alfa < 1.0:
        a = im.getchannel("A").point(lambda v: int(v * max(0.0, alfa)))
        im.putalpha(a)
    return im.resize((tam, tam), Image.LANCZOS)


def _foto(im):
    from PIL import ImageTk
    return ImageTk.PhotoImage(im)


# --------------------------------------------------------------------------- botón de tema
class BotonTema(tk.Canvas):
    """Botón «Modo Día / Modo Noche»: el texto se desliza, el icono se inclina, como en la web."""
    ANCHO, ALTO = 136, 30

    def __init__(self, padre, noche, al_cambiar):
        super().__init__(padre, width=self.ANCHO, height=self.ALTO, highlightthickness=0, bd=0, cursor="hand2",
                         takefocus=1)
        self.noche, self.al_cambiar = noche, al_cambiar
        self._anim = None
        self._hover = False
        self._ang = 10.0 if noche else 0.0
        self._ic = (noche, self._ang, 1.0, 1.0)          # (icono de noche?, grados, escala, opacidad) del icono dibujado
        self._foto = None
        self._pos_dia = 0.0 if not noche else -1.2        # posición vertical relativa (1.0 = alto del texto)
        self._pos_noche = -1.2 if not noche else 0.0
        self._op_dia = 0.0 if noche else 1.0
        self._op_noche = 1.0 if noche else 0.0
        self.bind("<Button-1>", self._clic)
        self.bind("<Return>", self._clic)
        self.bind("<space>", self._clic)
        self.bind("<Enter>", lambda e: self._poner_hover(True))
        self.bind("<Leave>", lambda e: self._poner_hover(False))
        self.dibujar()

    # --- dibujo
    def _poner_hover(self, v):
        self._hover = v
        self.dibujar()

    def retema(self):
        self.dibujar()

    def dibujar(self):
        self.delete("all")
        fondo = c("tb_bg")
        if self._hover:
            fondo = tema.mezclar(fondo, c("acento"), 0.12)
        self.configure(bg=c("bg"))
        self.create_rectangle(0, 0, self.ANCHO - 1, self.ALTO - 1, fill=fondo, outline=c("tb_borde"))
        ic_noche, ic_ang, ic_esc, ic_alfa = self._ic
        self._foto = _foto(_icono_pil(ic_noche, ic_ang, ic_esc, ic_alfa))
        self.create_image(20, self.ALTO // 2, image=self._foto)
        x0, alto_t = 38, 16
        y_c = self.ALTO / 2
        for texto, pos, op in ((_("Modo Día"), self._pos_dia, self._op_dia),
                               (_("Modo Noche"), self._pos_noche, self._op_noche)):
            if op <= 0.02:
                continue
            col = tema.mezclar(fondo, c("tb_txt"), min(1.0, max(0.0, op)))
            self.create_text(x0, y_c + pos * alto_t, text=texto, anchor="w", fill=col,
                             font=(FUENTE, 9, "normal"))
        # máscaras: el texto solo se ve dentro de su «ventana», como overflow:hidden en la web
        self.create_rectangle(x0 - 2, 1, self.ANCHO - 2, y_c - alto_t / 2 + 0.5, fill=fondo, outline="")
        self.create_rectangle(x0 - 2, y_c + alto_t / 2 - 0.5, self.ANCHO - 2, self.ALTO - 2, fill=fondo, outline="")

    # --- animación
    def _clic(self, _e=None):
        self.cambiar(not self.noche, avisar=True)

    def cambiar(self, noche, avisar=False, animar=True):
        if noche == self.noche and self._anim is None:
            return
        self.noche = noche
        if self._anim is not None:
            self.after_cancel(self._anim)
        d0, n0 = self._pos_dia, self._pos_noche
        od0, on0 = self._op_dia, self._op_noche
        a0 = self._ang
        viejo_noche = self._ic[0]
        destino = (0.0, -1.2) if not noche else (-1.2, 0.0)
        ops = (1.0, 0.0) if not noche else (0.0, 1.0)
        a1 = 10.0 if noche else 0.0
        if avisar and self.al_cambiar:
            self.al_cambiar(noche)
        if not animar:
            self._pos_dia, self._pos_noche = destino
            self._op_dia, self._op_noche = ops
            self._ang = a1
            self._ic = (noche, a1, 1.0, 1.0)
            self.dibujar()
            return
        pasos, dt = 18, 22                                    # ≈ 0,4 s como la web

        def paso(i):
            p = i / pasos
            e = SUAVE_TEXTO(p)
            self._pos_dia = d0 + (destino[0] - d0) * e
            self._pos_noche = n0 + (destino[1] - n0) * e
            self._op_dia = od0 + (ops[0] - od0) * min(1.0, p * 1.15)
            self._op_noche = on0 + (ops[1] - on0) * min(1.0, p * 1.15)
            self._ang = a0 + (a1 - a0) * p
            # el icono gira: el anterior sale dando media vuelta y encogiéndose; el nuevo entra girando desde el otro lado
            if p < 0.5:
                q = SUAVE_TEXTO(p * 2)
                self._ic = (viejo_noche, a0 + 180.0 * q, 1.0 - 0.55 * q, 1.0 - q)
            else:
                q = SUAVE_TEXTO((p - 0.5) * 2)
                self._ic = (noche, a1 - 180.0 * (1 - q), 0.45 + 0.55 * q, q)
            self.dibujar()
            if i < pasos:
                self._anim = self.after(dt, lambda: paso(i + 1))
            else:
                self._anim = None
                self._ic = (noche, a1, 1.0, 1.0)
                self.dibujar()
        paso(1)


# --------------------------------------------------------------------------- interruptor de tema: Día · Automático · Noche
def _punto(cx, cy, r, ang):
    import math
    return (cx + r * math.cos(ang), cy + r * math.sin(ang))


def _luna_contorno(cx, cy, R, k):
    """Puntos del contorno de una luna creciente (círculo grande menos otro desplazado)."""
    import math
    R2, dx, dy = R * 0.82, R * 0.55, -R * 0.30
    c2 = (cx + dx, cy + dy)
    n = 180
    ext = [(_punto(cx, cy, R, 2 * math.pi * i / n)) for i in range(n)]
    ext_ok = [math.hypot(p[0] - c2[0], p[1] - c2[1]) >= R2 for p in ext]
    inte = [(_punto(c2[0], c2[1], R2, 2 * math.pi * i / n)) for i in range(n)]
    int_ok = [math.hypot(p[0] - cx, p[1] - cy) <= R for p in inte]

    def arco(pts, ok):
        # arco continuo de puntos válidos (empieza donde acaba un tramo inválido)
        if all(ok):
            return pts
        ini = next(i for i in range(len(pts)) if ok[i] and not ok[i - 1])
        orden = [(ini + j) % len(pts) for j in range(len(pts))]
        return [pts[i] for i in orden if ok[i]]
    a = arco(ext, ext_ok)
    b = arco(inte, int_ok)
    if not a or not b:
        return ext
    d0 = math.hypot(a[-1][0] - b[0][0], a[-1][1] - b[0][1])
    d1 = math.hypot(a[-1][0] - b[-1][0], a[-1][1] - b[-1][1])
    if d1 < d0:
        b = b[::-1]
    return a + b + [a[0]]


def _icono_tema(d, k, cx, cy, idx, col):
    """Dibuja el icono (0 sol, 1 pantalla, 2 luna) centrado en (cx, cy) con trazo `col`. k = factor de supersampling."""
    import math
    w = max(2, round(1.5 * k))
    if idx == 0:
        r = 2.9 * k
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=w)
        for i in range(8):
            a = math.radians(i * 45)
            d.line([cx + math.cos(a) * 4.9 * k, cy + math.sin(a) * 4.9 * k,
                    cx + math.cos(a) * 6.5 * k, cy + math.sin(a) * 6.5 * k], fill=col, width=w)
    elif idx == 1:
        d.rounded_rectangle([cx - 6.3 * k, cy - 5.6 * k, cx + 6.3 * k, cy + 3.0 * k], radius=1.5 * k, outline=col, width=w)
        d.line([cx, cy + 3.0 * k, cx, cy + 6.0 * k], fill=col, width=w)
        d.line([cx - 3.3 * k, cy + 6.2 * k, cx + 3.3 * k, cy + 6.2 * k], fill=col, width=w)
    else:
        pts = _luna_contorno(cx - 0.8 * k, cy + 0.4 * k, 6.0 * k, k)
        d.line(pts, fill=col, width=w, joint="curve")


class SelectorTema(tk.Canvas):
    """Interruptor de tres posiciones (Día · Automático · Noche) con píldora deslizante, como en las páginas web."""
    ANCHO, ALTO = 136, 30
    PAD = 3
    PREFS = ("light", "auto", "dark")
    K = 4                                   # factor de supersampling del dibujo (bordes suaves)

    def __init__(self, padre, pref, al_cambiar):
        super().__init__(padre, width=self.ANCHO, height=self.ALTO, highlightthickness=0, bd=0, cursor="hand2",
                         takefocus=1)
        self.pref = pref if pref in self.PREFS else "dark"
        self.al_cambiar = al_cambiar
        self._seg = (self.ANCHO - 2 * self.PAD) / 3.0
        self._x = self._x_de(self.pref)     # posición actual (px) del borde izquierdo de la píldora
        self._anim = None
        self._hover = None
        self._foto = None
        self.bind("<Button-1>", self._clic)
        self.bind("<Motion>", self._mover)
        self.bind("<Leave>", self._salir)
        self.bind("<Left>", lambda e: self._paso(-1))
        self.bind("<Right>", lambda e: self._paso(1))
        self.dibujar()

    def _x_de(self, pref):
        return self.PAD + self._seg * self.PREFS.index(pref)

    def _idx(self, x):
        return max(0, min(2, int((x - self.PAD) // self._seg)))

    def _clic(self, e):
        self.elegir(self.PREFS[self._idx(e.x)], avisar=True)

    def _paso(self, d):
        i = max(0, min(2, self.PREFS.index(self.pref) + d))
        self.elegir(self.PREFS[i], avisar=True)

    def _mover(self, e):
        i = self._idx(e.x)
        if i != self._hover:
            self._hover = i
            self.dibujar()

    def _salir(self, _e=None):
        self._hover = None
        self.dibujar()

    def retema(self):
        self.dibujar()

    def poner(self, pref, animar=True):
        """Mueve la píldora a `pref` sin avisar a nadie."""
        self.elegir(pref, avisar=False, animar=animar)

    def elegir(self, pref, avisar=False, animar=True):
        if pref not in self.PREFS:
            return
        if pref == self.pref and self._anim is None:
            return
        cambio = pref != self.pref
        self.pref = pref
        destino = self._x_de(pref)
        if self._anim is not None:
            self.after_cancel(self._anim)
            self._anim = None
        if avisar and cambio and self.al_cambiar:
            self.al_cambiar(pref)
        if not animar:
            self._x = destino
            self.dibujar()
            return
        x0, pasos, dt = self._x, 14, 20             # ≈ 0,3 s

        def paso(i):
            self._x = x0 + (destino - x0) * SUAVE_TEXTO(i / pasos)
            self.dibujar()
            if i < pasos:
                self._anim = self.after(dt, lambda: paso(i + 1))
            else:
                self._anim = None
                self._x = destino
                self.dibujar()
        paso(1)

    def dibujar(self):
        from PIL import Image, ImageDraw
        k, W, H = self.K, self.ANCHO, self.ALTO
        im = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        rgba = lambda h: tema.hex_rgb(h) + (255,)
        d.rounded_rectangle([0, 0, W * k - 1, H * k - 1], radius=8 * k, fill=rgba(c("tb_bg")),
                            outline=rgba(c("tb_borde")), width=k)
        sel = self.PREFS.index(self.pref)
        if self._hover is not None and self._hover != sel:           # resalta el tramo bajo el ratón
            x = self.PAD + self._seg * self._hover
            d.rounded_rectangle([x * k, self.PAD * k, (x + self._seg) * k, (H - self.PAD) * k], radius=6 * k,
                                fill=rgba(tema.mezclar(c("tb_bg"), c("acento"), 0.14)))
        d.rounded_rectangle([self._x * k, self.PAD * k, (self._x + self._seg) * k, (H - self.PAD) * k], radius=6 * k,
                            fill=rgba(c("acento")))
        centro_pildora = self._x + self._seg / 2
        for i in range(3):
            cx = self.PAD + self._seg * (i + 0.5)
            t = max(0.0, 1.0 - abs(centro_pildora - cx) / self._seg)      # 1 = píldora justo debajo
            col = rgba(tema.mezclar(c("txt2"), c("acento_txt"), t))
            _icono_tema(d, k, cx * k, (H / 2) * k, i, col)
        self._foto = _foto(im.resize((W, H), Image.LANCZOS))
        self.configure(bg=c("bg"))
        self.delete("all")
        self.create_image(0, 0, image=self._foto, anchor="nw")


class SelectorIdioma(tk.Canvas):
    """Selector ES / EN con píldora deslizante (igual que el de las páginas). Sin resaltado al pasar el ratón."""
    ANCHO, ALTO = 62, 20
    PAD = 2
    K = 4

    def __init__(self, padre, cod, al_cambiar):
        super().__init__(padre, width=self.ANCHO, height=self.ALTO, highlightthickness=0, bd=0, cursor="hand2")
        self.cod = cod if cod in ("es", "en") else "es"
        self.al_cambiar = al_cambiar
        self._seg = (self.ANCHO - 2 * self.PAD) / 2.0
        self._x = self._x_de(self.cod)
        self._anim = None
        self._foto = None
        self.bind("<Button-1>", self._clic)
        self.dibujar()

    def _x_de(self, cod):
        return self.PAD + (self._seg if cod == "en" else 0)

    def _clic(self, e):
        cod = "en" if e.x >= self.ANCHO / 2 else "es"
        if cod == self.cod:
            return
        self.cod = cod
        destino = self._x_de(cod)
        x0, pasos, dt = self._x, 10, 20

        def paso(i):
            self._x = x0 + (destino - x0) * SUAVE_TEXTO(i / pasos)
            self.dibujar()
            if i < pasos:
                self._anim = self.after(dt, lambda: paso(i + 1))
            else:
                self._anim = None
                self._x = destino
                self.dibujar()
                if self.al_cambiar:
                    self.after(30, lambda: self.al_cambiar(cod))      # al terminar la animación (la ventana se reconstruye)
        paso(1)

    def poner(self, cod):
        if self._anim is None and cod in ("es", "en"):
            self.cod = cod
            self._x = self._x_de(cod)
            self.dibujar()

    def retema(self):
        self.dibujar()

    def dibujar(self):
        from PIL import Image, ImageDraw
        k, W, H = self.K, self.ANCHO, self.ALTO
        im = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        rgba = lambda h: tema.hex_rgb(h) + (255,)
        d.rounded_rectangle([0, 0, W * k - 1, H * k - 1], radius=6 * k, fill=rgba(c("panel")),
                            outline=rgba(c("borde")), width=k)
        d.rounded_rectangle([self._x * k, self.PAD * k, (self._x + self._seg) * k, (H - self.PAD) * k], radius=4.5 * k,
                            fill=rgba(c("acento")))
        self._foto = _foto(im.resize((W, H), Image.LANCZOS))
        self.configure(bg=c("panel"))
        self.delete("all")
        self.create_image(0, 0, image=self._foto, anchor="nw")
        centro = self._x + self._seg / 2
        for i, txt in enumerate(("ES", "EN")):
            cx = self.PAD + self._seg * (i + 0.5)
            t = max(0.0, 1.0 - abs(centro - cx) / self._seg)
            self.create_text(cx, H / 2, text=txt, font=(FUENTE, 8, "bold"),
                             fill=tema.mezclar(c("txt2"), c("acento_txt"), t))


class BotonPlano(tk.Canvas):
    """Botón del mismo tamaño y estilo que BotonTema (para «¿Cómo se usa?»)."""

    def __init__(self, padre, texto, comando):
        super().__init__(padre, width=BotonTema.ANCHO, height=BotonTema.ALTO, highlightthickness=0, bd=0,
                         cursor="hand2", takefocus=1)
        self.texto, self.comando, self._hover = texto, comando, False
        self.bind("<Button-1>", lambda e: self.comando())
        self.bind("<Return>", lambda e: self.comando())
        self.bind("<space>", lambda e: self.comando())
        self.bind("<Enter>", lambda e: self._poner(True))
        self.bind("<Leave>", lambda e: self._poner(False))
        self.dibujar()

    def _poner(self, v):
        self._hover = v
        self.dibujar()

    def retema(self):
        self.dibujar()

    def dibujar(self):
        self.delete("all")
        fondo = c("tb_bg")
        if self._hover:
            fondo = tema.mezclar(fondo, c("acento"), 0.12)
        self.configure(bg=c("bg"))
        self.create_rectangle(0, 0, BotonTema.ANCHO - 1, BotonTema.ALTO - 1, fill=fondo, outline=c("tb_borde"))
        self.create_text(BotonTema.ANCHO // 2, BotonTema.ALTO // 2, text=self.texto, fill=c("tb_txt"),
                         font=(FUENTE, 9, "normal"))


# --------------------------------------------------------------------------- cielo (degradado + estrellas)
class Cielo:
    """Como .sky-overlay + .stars de las páginas: al cambiar de tema, un degradado (azul celeste → transparente
    de día, azul noche → transparente de noche) y estrellas que titilan al azar, que aparecen en 1,2 s,
    se quedan 2,5 s y se desvanecen. Es una ventana sin bordes, semitransparente y que deja pasar los clics."""
    CLAVE = "#010203"
    ESTRELLAS = 80

    def __init__(self, raiz):
        self.raiz = raiz
        self.top = None
        self._tareas = []

    # --- utilidades
    def _despues(self, ms, f):
        t = self.raiz.after(ms, f)
        self._tareas.append(t)
        return t

    def cerrar(self):
        for t in self._tareas:
            try:
                self.raiz.after_cancel(t)
            except Exception:
                pass
        self._tareas = []
        if self.top is not None:
            try:
                self.raiz.unbind("<Configure>", self._bind_id)
            except Exception:
                pass
            try:
                self.top.destroy()
            except Exception:
                pass
            self.top = None

    def _geometria(self, _e=None):
        if self.top is None:
            return
        try:
            self.raiz.update_idletasks()
            w, h = self.raiz.winfo_width(), self.raiz.winfo_height()
            self.top.geometry(f"{w}x{h}+{self.raiz.winfo_rootx()}+{self.raiz.winfo_rooty()}")
        except tk.TclError:
            pass

    # --- mostrar
    def mostrar(self, noche, sostener=2500, entrada=1200, salida=1200, retraso=0):
        self.cerrar()
        if retraso:
            self._despues(retraso, lambda: self._mostrar(noche, sostener, entrada, salida))
        else:
            self._mostrar(noche, sostener, entrada, salida)

    def _mostrar(self, noche, sostener, entrada, salida):
        try:
            if self.raiz.state() != "normal":
                return
            self.raiz.update_idletasks()
            w, h = self.raiz.winfo_width(), self.raiz.winfo_height()
            if w < 50 or h < 50:
                return
            top = tk.Toplevel(self.raiz)
            top.withdraw()
            top.overrideredirect(True)
            top.transient(self.raiz)
            top.configure(bg=self.CLAVE)
            try:
                top.attributes("-alpha", 0.0)
                top.attributes("-transparentcolor", self.CLAVE)
            except tk.TclError:
                pass
            cv = tk.Canvas(top, bg=self.CLAVE, highlightthickness=0, bd=0)
            cv.pack(fill="both", expand=True)
            self.top, self.cv = top, cv
            self._geometria()
            self._pintar(noche, w, h)
            top.deiconify()
            self._bind_id = self.raiz.bind("<Configure>", self._geometria, add="+")
            self._pasar_clics()
        except tk.TclError:
            self.cerrar()
            return
        amax = 0.42 if noche else 0.38
        self._fundir(0.0, amax, entrada, lambda: self._despues(sostener, lambda: self._fundir(
            amax, 0.0, salida, self.cerrar)))
        if noche:
            self._titilar(0)

    def _pasar_clics(self):
        """Hace la ventana «transparente» al ratón (WS_EX_TRANSPARENT) para que no estorbe."""
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetParent(self.top.winfo_id()) or self.top.winfo_id()
            u = ctypes.windll.user32
            est = u.GetWindowLongW(hwnd, -20)
            u.SetWindowLongW(hwnd, -20, est | 0x80000 | 0x20 | 0x80)
        except Exception:
            pass

    def _pintar(self, noche, w, h):
        cv = self.cv
        alto = int(h * 0.45)
        cielo = "#0b1026" if noche else "#87CEEB"
        fondo = tema.PALETAS["dark" if noche else "light"]["bg"]   # el degradado muere en el color del fondo
        paso = 3
        for y in range(0, alto, paso):
            f = (1.0 - y / alto) ** 1.6                   # 1 arriba → 0 abajo
            cv.create_rectangle(0, y, w, y + paso, fill=tema.mezclar(fondo, cielo, f), outline="")
        self._estrellas = []
        if noche:
            for _i in range(self.ESTRELLAS):
                self._estrellas.append({
                    "x": random.random() * w, "y": random.random() * h,
                    "r": (random.random() * 3 + 1.5) / 2,
                    "fase": random.random() * 3.0, "dur": random.random() * 2 + 1.5,
                    "id": cv.create_oval(0, 0, 1, 1, fill="#ffffff", outline=""),
                })

    def _titilar(self, t_ms):
        """twinkle: opacidad .2→1 y escala .8→1.2, en vaivén, con fase y duración propias de cada estrella."""
        if self.top is None:
            return
        t = t_ms / 1000.0
        for e in self._estrellas:
            ciclo = ((t + e["fase"]) / e["dur"]) % 2.0
            v = ciclo if ciclo <= 1 else 2 - ciclo         # 0..1..0
            v = v * v * (3 - 2 * v)                         # ease-in-out
            op, esc = 0.2 + 0.8 * v, 0.8 + 0.4 * v
            r = e["r"] * esc
            col = tema.mezclar("#0f172a", "#ffffff", op)
            try:
                self.cv.coords(e["id"], e["x"] - r, e["y"] - r, e["x"] + r, e["y"] + r)
                self.cv.itemconfigure(e["id"], fill=col)
            except tk.TclError:
                return
        self._despues(80, lambda: self._titilar(t_ms + 80))

    def _fundir(self, a, b, ms, fin):
        pasos = max(1, ms // 40)

        def paso(i):
            if self.top is None:
                return
            p = i / pasos
            e = p * p * (3 - 2 * p)                       # ease
            try:
                self.top.attributes("-alpha", max(0.0, min(1.0, a + (b - a) * e)))
            except tk.TclError:
                return
            if i < pasos:
                self._despues(40, lambda: paso(i + 1))
            elif fin:
                fin()
        paso(0)


# --------------------------------------------------------------------------- aviso propio (esquina inferior derecha)
class Aviso(tk.Toplevel):
    """Notificación propia: aparece abajo a la derecha sin quitarte el foco, se cierra sola y al hacer clic abre el
    programa. Es más fiable que la notificación de Windows, que puede quedar callada por «No molestar»."""
    ANCHO, ALTO = 360, 92

    def __init__(self, raiz, titulo, texto, al_clic, png=None, duracion=12000):
        super().__init__(raiz)
        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self._al_clic, self._cerrado = al_clic, False
        self.configure(bg=c("borde"))
        marco = tk.Frame(self, bg=c("panel"), cursor="hand2")
        marco.pack(fill="both", expand=True, padx=1, pady=1)
        self._foto = None
        try:
            from PIL import Image
            self._foto = _foto(Image.open(png).convert("RGBA").resize((40, 40), Image.LANCZOS))
        except Exception:
            pass
        if self._foto:
            tk.Label(marco, image=self._foto, bg=c("panel")).pack(side="left", padx=(14, 4))
        cuerpo = tk.Frame(marco, bg=c("panel"))
        cuerpo.pack(side="left", fill="both", expand=True, padx=(8, 4), pady=10)
        tk.Label(cuerpo, text=titulo, font=(FUENTE, 10, "bold"), bg=c("panel"), fg=c("acento"),
                 anchor="w").pack(fill="x")
        tk.Label(cuerpo, text=texto, font=(FUENTE, 9), bg=c("panel"), fg=c("txt"), anchor="w", justify="left",
                 wraplength=self.ANCHO - 120).pack(fill="x", pady=(2, 0))
        x = tk.Label(marco, text="✕", font=(FUENTE, 10), bg=c("panel"), fg=c("txt2"), cursor="hand2")
        x.pack(side="right", anchor="n", padx=(0, 10), pady=6)
        x.bind("<Button-1>", lambda e: self._cerrar())
        for w in [marco, cuerpo] + list(cuerpo.winfo_children()):
            w.bind("<Button-1>", self._clic)
        self._colocar()
        self.attributes("-alpha", 0.0)
        self.deiconify()
        self._sin_foco()
        self._fundir(0.0, 1.0, 10)
        self._cierre = self.after(duracion, self._cerrar)

    def _colocar(self):
        x1, y1 = int(self.winfo_screenwidth() or 1920), int(self.winfo_screenheight() or 1080)
        try:
            import ctypes
            from ctypes import wintypes
            r = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):     # SPI_GETWORKAREA
                x1, y1 = r.right, r.bottom
        except Exception:
            pass
        self.geometry(f"{self.ANCHO}x{self.ALTO}+{x1 - self.ANCHO - 16}+{y1 - self.ALTO - 16}")

    def _sin_foco(self):
        try:
            import ctypes
            u = ctypes.windll.user32
            hwnd = u.GetParent(self.winfo_id()) or self.winfo_id()
            u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x08000000 | 0x80)   # NOACTIVATE + TOOLWINDOW
        except Exception:
            pass

    def _fundir(self, a, b, pasos):
        def paso(i):
            if self._cerrado:
                return
            try:
                self.attributes("-alpha", a + (b - a) * i / pasos)
            except tk.TclError:
                return
            if i < pasos:
                self.after(25, lambda: paso(i + 1))
        paso(0)

    def _clic(self, _e=None):
        self._cerrar()
        try:
            self._al_clic()
        except Exception:
            pass

    def _cerrar(self):
        if self._cerrado:
            return
        self._cerrado = True
        try:
            self.after_cancel(self._cierre)
            self.destroy()
        except Exception:
            pass


# --------------------------------------------------------------------------- icono decorativo (sol / luna)
class DecoTema(tk.Canvas):
    """Sol o luna que aparece junto al botón al cambiar de tema y se desvanece a los 2,5 s."""
    LADO = 44

    def __init__(self, padre):
        super().__init__(padre, width=self.LADO, height=self.LADO, highlightthickness=0, bd=0)
        self._anim = None
        self._cierre = None
        self._foto = None
        self.retema()

    def retema(self):
        self.configure(bg=c("bg"))

    def mostrar(self, noche, sostener=2500):
        for a in (self._anim, self._cierre):
            if a:
                self.after_cancel(a)
        self._cierre = None
        self._animar(noche, 0.0, 1.0, lambda: setattr(self, "_cierre", self.after(sostener, lambda: self.ocultar(noche))))

    def ocultar(self, noche):
        self._cierre = None
        self._animar(noche, 1.0, 0.0, None)

    def _animar(self, noche, desde, hasta, fin):
        pasos = 14

        def paso(i):
            p = i / pasos
            e = SUAVE_DECO(p)
            v = desde + (hasta - desde) * e
            v = max(0.0, v)
            self.delete("all")
            if v > 0.02:
                grados = (1 - v) * -20 if hasta > desde else (1 - v) * 20
                esc = 0.3 + 0.7 * min(v, 1.15)
                self._foto = _foto(_icono_pil(noche, grados, min(esc, 1.15), min(v * 1.4, 1.0), tam=self.LADO - 6))
                self.create_image(self.LADO // 2, self.LADO // 2, image=self._foto)
            if i < pasos:
                self._anim = self.after(24, lambda: paso(i + 1))
            else:
                self._anim = None
                if fin:
                    fin()
        paso(0)


# --------------------------------------------------------------------------- punto de estado que late
class PuntoEstado(tk.Canvas):
    def __init__(self, padre, fondo="panel"):
        super().__init__(padre, width=16, height=16, highlightthickness=0, bd=0)
        self._fondo, self._t = fondo, 0
        tema.reg(self, bg=fondo)
        self._latir()

    def _latir(self):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        import math
        f = (math.sin(self._t / 1.5 * math.pi) + 1) / 2             # 0..1 cada 1,5 s aprox.
        r = 4.5 + 2.5 * f
        col = tema.mezclar(c(self._fondo), c("punto"), 0.6 + 0.4 * f)
        self.delete("all")
        self.create_oval(8 - r, 8 - r, 8 + r, 8 + r, fill=col, outline="")
        self._t += 0.1
        self.after(100, self._latir)


# --------------------------------------------------------------------------- pie de ventana
class Enlace(tk.Label):
    """Texto clicable del pie (se pinta de color de acento al pasar el ratón)."""
    def __init__(self, padre, texto, comando, fondo="panel", fuente=None, **kw):
        super().__init__(padre, text=texto, cursor="hand2", font=fuente or (FUENTE, 9), **kw)
        self.comando = comando
        tema.reg(self, bg=fondo, fg="txt2")
        self.bind("<Button-1>", lambda e: comando())
        self.bind("<Enter>", lambda e: self.configure(fg=c("acento"), font=(FUENTE, 9, "underline")))
        self.bind("<Leave>", lambda e: self.configure(fg=c("txt2"), font=(FUENTE, 9)))


def _foto_github(clave="txt2"):
    from PIL import Image, ImageTk
    mask = Image.open(io.BytesIO(base64.b64decode(_GH))).convert("L").resize((18, 18), Image.LANCZOS)
    im = Image.new("RGBA", mask.size, tema.hex_rgb(c(clave)) + (255,))
    im.putalpha(mask)
    return ImageTk.PhotoImage(im)


class Pie(tk.Frame):
    """Barra inferior igual a la del simulador: versión · estado · Términos · ES/EN · Acerca de | Sitios · GitHub · Bug."""
    def __init__(self, padre, version, al_idioma, al_modal):
        super().__init__(padre, highlightthickness=1)
        tema.reg(self, bg="panel", highlightbackground="borde", highlightcolor="borde")
        self.al_idioma, self.al_modal = al_idioma, al_modal
        izq = tk.Frame(self)
        izq.pack(side="left", padx=(12, 0), pady=7)
        tema.reg(izq, bg="panel")
        der = tk.Frame(self)
        der.pack(side="right", padx=(0, 12), pady=7)
        tema.reg(der, bg="panel")

        self.v = tk.Label(izq, text=f"v{version}", cursor="hand2", font=(FUENTE, 8, "bold"), padx=8, pady=1,
                          highlightthickness=1)
        tema.reg(self.v, bg="bg", fg="txt", highlightbackground="borde", highlightcolor="borde")
        self.v.pack(side="left")
        self.v.bind("<Button-1>", lambda e: al_modal("novedades"))
        self.v.bind("<Enter>", lambda e: self.v.configure(fg=c("acento"), highlightbackground=c("acento")))
        self.v.bind("<Leave>", lambda e: self.v.configure(fg=c("txt"), highlightbackground=c("borde")))

        self.punto = PuntoEstado(izq)
        self.punto.pack(side="left", padx=(12, 3))
        self.l_estado = tk.Label(izq, text="", font=(FUENTE, 9, "bold"))
        tema.reg(self.l_estado, bg="panel", fg="txt2")
        self.l_estado.pack(side="left")
        self._sep(izq)
        self.l_terminos = Enlace(izq, "", lambda: al_modal("terminos"))
        self.l_terminos.pack(side="left")
        self._sep(izq)
        self._selector(izq)
        self._sep(izq)
        self.l_acerca = Enlace(izq, "", lambda: al_modal("acerca"))
        self.l_acerca.pack(side="left")

        self.l_sitios = Enlace(der, "", lambda: al_modal("sitios"))
        self.l_sitios.pack(side="left")
        self._sep(der)
        self._gh = _foto_github()
        self.b_gh = tk.Label(der, image=self._gh, cursor="hand2")
        tema.reg(self.b_gh, bg="panel")
        self.b_gh.pack(side="left")
        self.b_gh.bind("<Button-1>", lambda e: webbrowser.open(URL_GITHUB))
        self.b_gh.bind("<Enter>", lambda e: self._gh_color("acento"))
        self.b_gh.bind("<Leave>", lambda e: self._gh_color("txt2"))
        self._sep(der)
        self.l_bug = Enlace(der, "", self._reportar)
        self.l_bug.pack(side="left")
        self.textos()

    def _sep(self, padre):
        s = tk.Label(padre, text="|", font=(FUENTE, 9))
        tema.reg(s, bg="panel", fg="borde")
        s.pack(side="left", padx=8)

    def _selector(self, padre):
        self.sel_idioma = SelectorIdioma(padre, i18n.IDIOMA, self.al_idioma)
        self.sel_idioma.pack(side="left")

    def pintar_idioma(self):
        self.sel_idioma.poner(i18n.IDIOMA)
        self.sel_idioma.retema()

    def _gh_color(self, clave):
        self._gh = _foto_github(clave)
        self.b_gh.configure(image=self._gh)

    def _reportar(self):
        webbrowser.open(f"mailto:{CORREO}?subject=Bug%20en%20FrancOS%20Backup")

    def textos(self):
        self.l_terminos.configure(text=_("Términos"))
        self.l_acerca.configure(text=_("Acerca de"))
        self.l_sitios.configure(text=_("Páginas recomendadas"))
        self.l_bug.configure(text=_("Reportar bug"))
        self.pintar_idioma()

    def retema(self):
        self.pintar_idioma()
        self._gh_color("txt2")

    def estado(self, texto):
        self.l_estado.configure(text=texto)


# --------------------------------------------------------------------------- ventanas informativas
def _parrafos(ventana, textos, ancho=520):
    for t in textos:
        l = tk.Label(ventana.cuerpo, text=t, justify="left", anchor="w", wraplength=ancho, font=(FUENTE, 10))
        tema.reg(l, bg="bg", fg="txt")
        l.pack(anchor="w", pady=(0, 10), fill="x")


class Modal(Ventana):
    """Ventana informativa: Términos, Acerca de, Novedades o Páginas recomendadas."""
    def __init__(self, padre, tipo, version, cambios):
        super().__init__(padre)
        self.resizable(False, False)
        titulos = {"terminos": _("Términos"), "acerca": _("Acerca de"),
                   "novedades": _("Novedades") + f" (v{version})", "sitios": _("Páginas recomendadas")}
        self.title(titulos[tipo])
        self.transient(padre.winfo_toplevel())
        marco = tk.Frame(self)
        tema.reg(marco, bg="bg")
        marco.pack(padx=26, pady=20)
        tit = tk.Label(marco, text=titulos[tipo], font=(FUENTE, 14, "bold"), anchor="w")
        tit.pack(anchor="w", fill="x")
        tema.reg(tit, bg="bg", fg="acento")
        linea = tk.Frame(marco, height=1)
        tema.reg(linea, bg="borde")
        linea.pack(fill="x", pady=(8, 14))
        self.cuerpo = tk.Frame(marco)
        tema.reg(self.cuerpo, bg="bg")
        self.cuerpo.pack(fill="x")
        getattr(self, "_" + tipo)(version, cambios)
        b = ttk.Button(marco, text=_("Cerrar"), command=self.destroy)
        b.pack(anchor="e", pady=(14, 0))
        self.grab_set()
        self.focus_set()

    def _terminos(self, version, cambios):
        _parrafos(self, [
            _("FrancOS Backup copia archivos de tus aparatos (USB, tarjetas, teléfonos, cámaras o carpetas) a una "
              "carpeta de tu computadora. Todo ocurre en tu propio equipo: el programa no envía tus archivos ni tus "
              "datos a ningún servidor."),
            _("Lo único que guarda son su configuración y un registro de actividad en tu carpeta de usuario, y un "
              "pequeño archivo de control dentro de cada carpeta de destino para saber qué ya copió."),
            _("El programa solo lee tus aparatos de origen: nunca borra ni cambia nada en tu teléfono o cámara. "
              "Solo puede borrar dentro de la carpeta de destino, y únicamente archivos que él mismo copió."),
            _("Una copia de seguridad no sustituye a tener tus archivos importantes en más de un lugar. El programa "
              "se ofrece tal cual, sin garantía; revisa tus copias de vez en cuando."),
        ])

    def _acerca(self, version, cambios):
        _parrafos(self, [
            "FrancOS Backup — v" + version,
            _("Guarda automáticamente las fotos, videos y archivos de tu USB, tarjeta SD, teléfono, cámara o "
              "carpeta en tu computadora. Para dashcam y cámaras de seguridad borra solo lo más viejo cuando se llena; "
              "para el teléfono lo guarda todo, y lo que borres pasa 30 días por una papelera."),
            _("Desarrollado por FrancOS — Mecatrónico. Apasionado por la electrónica, la programación y el control "
              "numérico."),
        ])
        fila = tk.Frame(self.cuerpo)
        tema.reg(fila, bg="bg")
        fila.pack(anchor="w")
        gh = Enlace(fila, "github.com/SimuladorCNC2D", lambda: webbrowser.open(URL_GITHUB), fondo="bg",
                    fuente=(FUENTE, 10))
        gh.pack(side="left")
        pag = Enlace(self.cuerpo, "🌐 " + _("Página oficial y descargas"), lambda: webbrowser.open(URL_PAGINA),
                     fondo="bg", fuente=(FUENTE, 10))
        pag.pack(anchor="w", pady=(6, 0))
        l = Enlace(self.cuerpo, "💡 " + _("Contactar por correo para reportar bugs o sugerencias."),
                   lambda: webbrowser.open(f"mailto:{CORREO}"), fondo="bg", fuente=(FUENTE, 10))
        l.pack(anchor="w", pady=(10, 0))

    def _novedades(self, version, cambios):
        for cat, items in cambios:
            t = tk.Label(self.cuerpo, text=_(cat), font=(FUENTE, 10, "bold"), anchor="w")
            tema.reg(t, bg="bg", fg="acento")
            t.pack(anchor="w", fill="x", pady=(8, 2))
            for it in items:
                l = tk.Label(self.cuerpo, text="•  " + _(it), justify="left", anchor="w", wraplength=500,
                             font=(FUENTE, 10))
                tema.reg(l, bg="bg", fg="txt")
                l.pack(anchor="w", fill="x", padx=(8, 0))

    def _sitios(self, version, cambios):
        intro = tk.Label(self.cuerpo, text=_("Más herramientas hechas por FrancOS:"), font=(FUENTE, 10), anchor="w")
        tema.reg(intro, bg="bg", fg="txt")
        intro.pack(anchor="w", pady=(0, 10))
        datos = [
            (_("Calculadora Laboral y Financiera RD"),
             _("Calcula tu sueldo neto (AFP, ARS e ISR), presupuesto, vacaciones, doble sueldo, horas extras y "
               "feriados de República Dominicana."), _("Abrir calculadora →")),
            (_("Simulador de Código G (CNC 2D)"),
             _("Simula y visualiza tu código G en 2D: trayectorias, cotas, tiempos de mecanizado y ejecución paso a "
               "paso."), _("Abrir simulador →")),
        ]
        for (emoji, img, url), (nombre, desc, abrir) in zip(SITIOS, datos):
            self._tarjeta(emoji, img, nombre, desc, abrir, url)

    def _tarjeta(self, emoji, img, nombre, desc, abrir, url):
        t = tk.Frame(self.cuerpo, highlightthickness=1, cursor="hand2")
        tema.reg(t, bg="panel", highlightbackground="borde", highlightcolor="borde")
        t.pack(fill="x", pady=(0, 10))
        foto = _miniatura(img)
        if foto is not None:
            mini = tk.Label(t, image=foto, bd=0)
            mini.image = foto
        else:
            mini = tk.Label(t, text=emoji, font=("Segoe UI Emoji", 22), width=6)
        tema.reg(mini, bg="panel2", fg="txt")
        mini.pack(side="left", fill="y")
        info = tk.Frame(t)
        tema.reg(info, bg="panel")
        info.pack(side="left", fill="x", expand=True, padx=14, pady=10)
        a = tk.Label(info, text=nombre, font=(FUENTE, 10, "bold"), anchor="w")
        tema.reg(a, bg="panel", fg="txt")
        a.pack(anchor="w", fill="x")
        b = tk.Label(info, text=desc, justify="left", anchor="w", wraplength=400, font=(FUENTE, 9))
        tema.reg(b, bg="panel", fg="txt2")
        b.pack(anchor="w", fill="x", pady=(2, 4))
        d = tk.Label(info, text=abrir, font=(FUENTE, 9, "italic"), anchor="w")
        tema.reg(d, bg="panel", fg="acento")
        d.pack(anchor="w")
        for w in (t, mini, info, a, b, d):
            w.bind("<Button-1>", lambda e, u=url: webbrowser.open(u))
            w.bind("<Enter>", lambda e, t=t: t.configure(highlightbackground=c("acento")))
            w.bind("<Leave>", lambda e, t=t: t.configure(highlightbackground=c("borde")))
