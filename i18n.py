# -*- coding: utf-8 -*-
"""Idiomas de FrancOS Backup (español / inglés).

El texto en español del código ES la clave: _("Texto") devuelve el texto en el idioma activo.
Los textos con variables usan marcadores posicionales: _("Hay {0} archivos").format(n).
Las traducciones están en en_gui.py y en_motor.py.
"""
IDIOMAS = ("es", "en")
IDIOMA = "es"
EN = {}


def _cargar():
    for nombre in ("en_gui", "en_motor"):
        try:
            mod = __import__(nombre)
            EN.update(getattr(mod, "EN", {}))
        except ImportError:
            pass


def poner_idioma(cod):
    global IDIOMA
    IDIOMA = cod if cod in IDIOMAS else "es"


def _(texto):
    if IDIOMA == "en":
        return EN.get(texto, texto)
    return texto


_cargar()
