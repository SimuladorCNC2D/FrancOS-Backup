# -*- coding: utf-8 -*-
"""Temas día / noche de FrancOS Backup (mismos colores que la calculadora y el simulador CNC)."""

PALETAS = {
    "dark": dict(bg="#0f172a", panel="#1e293b", panel2="#273449", borde="#334155",
                 txt="#e2e8f0", txt2="#94a3b8", acento="#2dd4bf", acento_osc="#0f766e", acento_claro="#5eead4",
                 peligro="#f87171", ok="#4ade80", aviso="#fbbf24", consola="#0b1220",
                 sel_txt="#ffffff", acento_txt="#0f172a", punto="#2dd4bf",
                 tb_bg="#1e1e24", tb_txt="#ffffff", tb_borde="#44444f"),
    "light": dict(bg="#f0f4f8", panel="#ffffff", panel2="#e2e8f0", borde="#cbd5e1",
                  txt="#1e293b", txt2="#64748b", acento="#0f766e", acento_osc="#0f766e", acento_claro="#14b8a6",
                  peligro="#dc2626", ok="#16a34a", aviso="#d97706", consola="#f8fafc",
                  sel_txt="#ffffff", acento_txt="#ffffff", punto="#22c55e",
                  tb_bg="#ffffff", tb_txt="#1e2a3a", tb_borde="#d0d7de"),
}

nombre = "dark"
P = dict(PALETAS["dark"])
_registro = []          # (widget, {opción: clave de paleta})
_tags = []              # (text, etiqueta, {opción: clave})


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mezclar(a, b, t):
    """Color intermedio entre a y b (t de 0 a 1)."""
    ra, rb = hex_rgb(a), hex_rgb(b)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ra, rb))


def c(clave):
    return P[clave]


def reg(widget, **opciones):
    """Registra un widget tk (no ttk) para que cambie de color con el tema. opciones: opción=clave."""
    _registro.append((widget, opciones))
    _aplicar_uno(widget, opciones)
    return widget


def reg_tag(texto, etiqueta, **opciones):
    _tags.append((texto, etiqueta, opciones))
    _aplicar_tag(texto, etiqueta, opciones)


def _aplicar_uno(w, op):
    try:
        w.configure(**{k: P[v] for k, v in op.items()})
        return True
    except Exception:
        return False


def _aplicar_tag(t, tag, op):
    try:
        t.tag_configure(tag, **{k: P[v] for k, v in op.items()})
        return True
    except Exception:
        return False


def aplicar_registrados():
    _registro[:] = [(w, o) for w, o in _registro if _aplicar_uno(w, o)]
    _tags[:] = [(t, g, o) for t, g, o in _tags if _aplicar_tag(t, g, o)]


def fijar(nuevo, t=1.0, desde=None):
    """Pone el tema `nuevo`; con t<1 deja una mezcla entre `desde` y `nuevo` (para animar la transición)."""
    global nombre
    if t >= 1.0:
        nombre = nuevo
        P.update(PALETAS[nuevo])
    else:
        a, b = PALETAS[desde or nombre], PALETAS[nuevo]
        for k in a:
            P[k] = mezclar(a[k], b[k], t) if a[k].startswith("#") else b[k]


# --------------------------------------------------------------------------- tema automático (sigue a Windows)
def es_noche_windows():
    """True si Windows está en modo oscuro (aplicaciones). Si no se puede saber, devuelve True (tema por defecto)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:
        return True


def resolver(pref):
    """Preferencia guardada ('light', 'dark' o 'auto') -> nombre de paleta ('light' o 'dark')."""
    if pref == "auto":
        return "dark" if es_noche_windows() else "light"
    return "light" if pref == "light" else "dark"


def barra_titulo(ventana, nombre_paleta=None):
    """Pinta la barra de título de Windows con el tema activo (oscura o clara; en Windows 11 también su color)."""
    try:
        import ctypes
        from ctypes import wintypes
        ventana.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(ventana.winfo_id()) or ventana.winfo_id()
        pal = PALETAS[nombre_paleta or nombre]
        oscuro = ctypes.c_int(1 if (nombre_paleta or nombre) == "dark" else 0)
        dwm = ctypes.windll.dwmapi
        for attr in (20, 19):                       # DWMWA_USE_IMMERSIVE_DARK_MODE (Win10 20H1+ / versiones previas)
            if dwm.DwmSetWindowAttribute(wintypes.HWND(hwnd), attr, ctypes.byref(oscuro), ctypes.sizeof(oscuro)) == 0:
                break

        def bgr(hexcol):
            r, g, b = hex_rgb(hexcol)
            return ctypes.c_int(r | (g << 8) | (b << 16))
        for attr, clave in ((35, "bg"), (36, "txt")):   # DWMWA_CAPTION_COLOR / TEXT_COLOR (solo Windows 11)
            col = bgr(pal[clave])
            dwm.DwmSetWindowAttribute(wintypes.HWND(hwnd), attr, ctypes.byref(col), ctypes.sizeof(col))
    except Exception:
        pass
