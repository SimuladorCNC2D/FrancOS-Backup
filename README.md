# FrancOS Backup

**Respaldo automático para Windows** de tu USB, tarjeta SD, teléfono, cámara (GoPro, CCTV) y carpetas. Gratis y de código abierto.
*Automatic backup for Windows for your USB drive, SD card, phone, camera and folders. Free and open source.*

🌐 **Página oficial / Website:** https://simuladorcnc2d.github.io/FrancOS-Backup/
⬇️ **Descargar / Download:** [última versión / latest release](../../releases/latest)

## Qué hace
- **Dashcam / CCTV:** copia lo nuevo y, cuando se llena el espacio que asignaste, borra solo lo más viejo del respaldo.
- **Teléfono / carpetas:** guarda todo; lo que borres en el origen pasa 30 días por una papelera y se puede recuperar.
- Empieza solo al conectar el aparato. Recordatorios si pasan días sin respaldar. Tema día, noche o automático (sigue a Windows), español e inglés.
- Todo ocurre en tu PC: no envía archivos ni datos a ningún servidor. Solo lee tu teléfono; nunca borra nada en él.

## Instalar
1. Descarga `FrancOS_Backup_<versión>.exe` desde [Releases](../../releases/latest).
2. Ábrelo (no necesita instalación).
3. Crea un perfil con «Nuevo perfil» y conecta tu aparato.

> Si Windows muestra «Windows protegió su equipo», pulsa **Más información → Ejecutar de todas formas**.
> Puedes verificar el archivo: `certutil -hashfile FrancOS_Backup_<versión>.exe SHA256` y comparar con el valor publicado en el Release.

## Compilar desde el código
Requiere Windows y [Python 3.10+](https://www.python.org/downloads/) (marca «Add python.exe to PATH»).
```
compilar.bat
```
Crea `dist\FrancOS_Backup_<versión>.exe`. Para ejecutarlo sin compilar: `py -m pip install pillow pystray` y `py FrancoBackup.py`.

## Estructura
| Archivo | Para qué |
|---|---|
| `FrancoBackup.py` | Ventana (interfaz) |
| `motor.py` | Lógica: copia, rotación, papelera, teléfonos |
| `ui_extra.py`, `tema.py` | Barra inferior, interruptor de tema (día · automático · noche), colores |
| `i18n.py`, `en_gui.py`, `en_motor.py` | Español / inglés |
| `docs/` | Página oficial (GitHub Pages) |

## Contacto
Bugs y sugerencias: [Issues](../../issues) o francos.dev@outlook.com

Licencia: [MIT](LICENSE) · Hecho por FrancOS — Mecatrónico.
