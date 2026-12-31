# FrancOS · Backup

Respaldo automático de USB / tarjeta SD / cámara / carpetas, con dos modos:

* **Dashcam / CCTV** (GoPro de la moto, CCTV) – copia solo lo nuevo (lo más reciente primero). Si se llena el espacio que asignaste,
  borra lo más viejo del respaldo. Ordena por día: `destino\2026-11-17\GX010123.MP4`.
* **Teléfono / carpetas** (teléfono, documentos) – espejo del origen. Lo que borres en el origen NO se borra del respaldo: pasa a
  `destino\_Papelera\` durante 30 días (configurable) y después se elimina. Desde «Papelera…» puedes restaurar.

## Archivos
| Archivo | Para qué |
|---|---|
| `FrancoBackup.py` | La ventana (interfaz) |
| `motor.py` | La lógica (copia, rotación, papelera). Necesario junto al anterior |
| `ui_extra.py`, `tema.py` | Barra inferior, interruptor de tema animado (día · automático · noche), ventanas de términos/novedades/sitios, colores |
| `i18n.py`, `en_gui.py`, `en_motor.py` | Español / inglés (el texto en español es la clave; el inglés está en `en_*.py`) |
| `generar_icono.py` | Crea `FrancOS_Backup.ico` (ya incluido) |
| `compilar.bat` | Crea el `.exe` con un doble clic |

## Probarlo sin compilar
```
py -m pip install pillow pystray
py FrancoBackup.py
```
(`pystray` y `pillow` son para el icono de la bandeja; sin ellos el programa funciona pero se minimiza a la barra de tareas.)

## Crear el .exe
Doble clic en `compilar.bat`, o a mano:
```
py -m pip install pyinstaller pillow pystray
py -m PyInstaller --noconsole --onefile --clean --name FrancOS_Backup --icon FrancOS_Backup.ico --add-data "FrancOS_Backup.ico;." --add-data "FrancOS_Backup.png;." --hidden-import pystray._win32 FrancoBackup.py
```
El programa queda en `dist\FrancOS_Backup_<versión>.exe` (el nombre incluye la versión). Puedes borrar `build\` y `FrancOS_Backup.spec`.

## Notas
* La unidad se reconoce por su **número de serie**, no por la letra (E:, F:…).
* Se deja siempre 512 MB libres en el disco destino.
* Datos del programa: `%APPDATA%\FrancoBackup\` (configuración y `francobackup.log`).
  Dentro de cada carpeta destino hay un archivo oculto `.francobackup_<id>.json` (qué se copió); no lo borres.
* Solo se borran archivos que el propio programa copió.

## Bandeja del sistema
Al cerrar la ventana el programa NO se cierra: se esconde junto al reloj (si no lo ves, flecha ^ de la barra de tareas).
Clic derecho en su icono: **Abrir · Pausar/Reanudar respaldo automático · Respaldar todo ahora · Salir**.
Doble clic abre la ventana. En pausa el icono se ve en gris.

## Teléfono directo por Windows (recomendado, sin configurar nada)
Perfil → origen **«Teléfono o cámara conectados por cable (GoPro, celular…)»** → Buscar → elige el teléfono → carpeta (ej. `DCIM`, `Pictures`).
Usa lo mismo que ve el Explorador (MTP): no hace falta ADB ni depuración USB.
Condiciones: teléfono **desbloqueado** y USB en **«Transferencia de archivos»**. «Probar lectura» muestra los archivos más recientes antes de guardar.
Solo LEE el teléfono: nunca borra ni cambia nada en él. Es más lento que ADB con miles de archivos.

## Teléfonos Android (ADB, opcional)
Windows no da letra de unidad a los teléfonos (MTP), por eso se usa ADB:
1. En el teléfono: Ajustes → Acerca del teléfono → toca 7 veces «Versión» → Opciones de desarrollador → activa **Depuración USB**.
2. Conéctalo y acepta el aviso «¿Permitir depuración USB?» (marca «Siempre»).
3. Necesita `adb.exe`: ya viene dentro de la carpeta de scrcpy. Ponlo junto al `.exe` del programa, o elige su ruta con «Elegir adb.exe…» en el perfil.
4. Nuevo perfil → «Teléfono Android» → Buscar → elige el teléfono y la carpeta (ej. `/sdcard/DCIM`).
Funciona también por Wi-Fi (`adb connect IP:5555`); el teléfono sigue en la lista mientras adb lo vea.
Si dejas la carpeta en `/sdcard` completo, Android bloquea algunas subcarpetas y el programa avisa en vez de respaldar a medias: elige carpetas concretas.

## Si el teléfono no aparece
Perfil → «Teléfono Android» → botón **Diagnóstico**. Muestra dónde está adb.exe, qué ve ADB, qué ve Windows y qué hacer.
(En el Explorador de Windows los teléfonos salen como dispositivo MTP sin barra de almacenamiento: es normal; por eso se usa ADB.)

## Si el teléfono sigue sin aparecer
1. Mira abajo a la derecha de la ventana: debe decir `v2026.11.21` o más nuevo. Si no, estás abriendo un .exe viejo: vuelve a compilar con `compilar.bat`.
2. Perfil → origen «Teléfono o cámara conectados por cable» → **Probar lectura**: comprueba paso a paso (✔/✖) si Windows ve el teléfono, si deja ver sus archivos y si existe la carpeta. «Ver detalles técnicos» / «Copiar informe» sirven para pedir soporte. El campo del teléfono es editable: si aparece con otro nombre, escríbelo tal cual.
3. Prueba independiente (PowerShell, sin el programa):
```
$s = New-Object -ComObject Shell.Application
$s.NameSpace(17).Items() | ForEach-Object { "$($_.Name) | $($_.IsFileSystem) | $($_.Path)" }
$d = $s.NameSpace(17).Items() | Where-Object { $_.Name -eq 'POCO X8 Pro Max' }
$d.GetFolder.Items() | ForEach-Object { $_.Name }
```
La última línea debe mostrar «Almacenamiento interno compartido» (teléfono desbloqueado y en «Transferencia de archivos»).
