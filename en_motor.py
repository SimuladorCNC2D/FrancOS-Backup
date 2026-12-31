# -*- coding: utf-8 -*-
"""English translations for motor.py (key = the Spanish text used in the code)."""
EN = {
    # --- ADB states (looked up dynamically)
    "acepta la depuración USB en el teléfono": "accept USB debugging on the phone",
    "sin respuesta (reconecta el cable)": "no response (reconnect the cable)",
    "sin permisos": "no permissions",
    # --- modes, drives
    "Dashcam / CCTV": "Dashcam / CCTV",
    "Teléfono / carpetas": "Phone / folders",
    "Extraíble": "Removable",
    "Disco fijo/externo": "Fixed/external disk",
    "(sin nombre)": "(no name)",
    "{0}  {1}  -  {2}  -  {3}  -  serie {4}-{5}": "{0}  {1}  -  {2}  -  {3}  -  serial {4}-{5}",
    "teléfono {0}\\{1}": "phone {0}\\{1}",
    "teléfono {0}:{1}": "phone {0}:{1}",
    # --- ADB
    "falta adb.exe (ponlo junto al programa o elige su ruta)": "adb.exe is missing (put it next to the program or choose its path)",
    "adb no respondió a tiempo": "adb did not respond in time",
    "no pude ejecutar adb: {0}": "could not run adb: {0}",
    "adb sin respuesta": "adb not responding",
    "NO ENCONTRADO": "NOT FOUND",
    "Lo que ve ADB:": "What ADB sees:",
    "   (ningún dispositivo)": "   (no device)",
    "Lo que ve Windows: ": "What Windows sees: ",
    "(ningún teléfono)": "(no phone)",
    "Error: {0}": "Error: {0}",
    "➜ Falta adb.exe. Copia adb.exe (con AdbWinApi.dll y AdbWinUsbApi.dll, están en la carpeta de scrcpy) junto a FrancOS_Backup.exe, o usa «Elegir adb.exe…».":
        "➜ adb.exe is missing. Copy adb.exe (with AdbWinApi.dll and AdbWinUsbApi.dll, found in the scrcpy folder) next to FrancOS_Backup.exe, or use “Choose adb.exe…”.",
    "✔ ADB ve el teléfono. Cierra esto y pulsa «Buscar».": "✔ ADB can see the phone. Close this and press “Search”.",
    "➜ El teléfono está SIN AUTORIZAR: mira su pantalla y acepta «¿Permitir depuración USB?» (marca «Siempre permitir»). Si no sale el aviso: desconecta, Opciones de desarrollador → «Revocar autorizaciones de depuración USB» y vuelve a conectar.":
        "➜ The phone is NOT AUTHORIZED: look at its screen and accept “Allow USB debugging?” (tick “Always allow”). If the prompt does not appear: disconnect, go to Developer options → “Revoke USB debugging authorizations” and reconnect.",
    "➜ Windows ve el teléfono pero ADB no. Casi siempre es una de estas:\n   1) «Depuración USB» apagada (Ajustes → Opciones de desarrollador).\n   2) El USB está en «Solo cargar»: baja la barra de notificaciones y elige «Transferencia de archivos».\n   3) Falta el controlador ADB: instala el Google USB Driver / controlador Xiaomi, o usa otro puerto/cable.\n   4) Sin cable: Depuración inalámbrica (Android 11+): «adb pair IP:PUERTO» y luego «adb connect IP:PUERTO».":
        "➜ Windows can see the phone but ADB cannot. It is almost always one of these:\n   1) “USB debugging” is off (Settings → Developer options).\n   2) USB is set to “Charging only”: pull down the notification bar and choose “File transfer”.\n   3) The ADB driver is missing: install the Google USB Driver / Xiaomi driver, or try another port/cable.\n   4) No cable: Wireless debugging (Android 11+): “adb pair IP:PORT” and then “adb connect IP:PORT”.",
    "➜ Ni ADB ni Windows ven el teléfono. Prueba otro cable (algunos solo cargan) y otro puerto USB.":
        "➜ Neither ADB nor Windows can see the phone. Try another cable (some are charge-only) and another USB port.",
    "no pude leer el teléfono ({0}). Elige una carpeta concreta, p. ej. /sdcard/DCIM":
        "could not read the phone ({0}). Choose a specific folder, e.g. /sdcard/DCIM",
    "lectura incompleta": "incomplete read",
    "adb pull falló": "adb pull failed",
    # --- MTP / Windows device errors
    "no pude ejecutar PowerShell: {0}": "could not run PowerShell: {0}",
    "Windows ya no ve el aparato": "Windows can no longer see the device",
    "el aparato está bloqueado o en «Solo cargar»: desbloquéalo y, si es un teléfono, elige «Transferencia de archivos»":
        "the device is locked or set to “Charging only”: unlock it and, if it is a phone, choose “File transfer”",
    "no existe la carpeta «{0}» en el aparato": "the folder “{0}” does not exist on the device",
    ". Carpetas que sí hay: {0}": ". Folders that do exist: {0}",
    "el archivo ya no está en el aparato: {0}": "the file is no longer on the device: {0}",
    "Windows no pudo usar la carpeta de destino para recibir el archivo (revisa que exista y que tengas permiso de escritura)":
        "Windows could not use the destination folder to receive the file (check that it exists and that you have write permission)",
    "el aparato dejó de responder durante la copia": "the device stopped responding during the copy",
    "error desconocido": "unknown error",
    "no pude abrir el teléfono": "could not open the phone",
    "el teléfono no responde": "the phone is not responding",
    "se perdió la conexión con el teléfono": "the connection to the phone was lost",
    "el aparato no responde": "the device is not responding",
    "Windows dejó de responder al leer el teléfono. Desconecta y vuelve a conectar el cable":
        "Windows stopped responding while reading the phone. Unplug and reconnect the cable",
    "Windows dejó de responder al copiar el archivo": "Windows stopped responding while copying the file",
    "Windows no entregó el archivo": "Windows did not deliver the file",
    # --- connection check (steps)
    "Este equipo: ": "This PC: ",
    "Conéctalo con el cable USB y enciéndelo. Si es un teléfono, desbloquea su pantalla y, en la notificación «Cargando este dispositivo por USB», elige «Transferencia de archivos». Si es una GoPro, enciéndela y espera a que indique que está conectada por USB. Si no aparece, prueba con otro cable (algunos solo cargan) o con otro puerto USB.":
        "Connect it with the USB cable and turn it on. If it is a phone, unlock its screen and, in the “Charging this device via USB” notification, choose “File transfer”. If it is a GoPro, turn it on and wait for it to show that it is connected by USB. If it does not appear, try another cable (some are charge-only) or another USB port.",
    "No pude consultar a Windows": "Could not query Windows",
    "Cierra el programa y vuelve a abrirlo. Si sigue igual, reinicia el equipo.": "Close the program and open it again. If it still fails, restart the computer.",
    "Elige tu teléfono o cámara": "Choose your phone or camera",
    "Windows ve estos dispositivos: ": "Windows sees these devices: ",
    ". Elígelo en la lista (o escribe su nombre tal cual aparece en «Este equipo») y vuelve a probar.":
        ". Choose it from the list (or type its name exactly as it appears in “This PC”) and try again.",
    "Windows no ve ningún teléfono ni cámara": "Windows cannot see any phone or camera",
    "Windows no ve «{0}»": "Windows cannot see “{0}”",
    "\n\nWindows sí ve: {0}. Si ese es tu aparato, escribe su nombre exacto en el campo de la lista.":
        "\n\nWindows does see: {0}. If that is your device, type its exact name in the list field.",
    "Windows ve «{0}»": "Windows can see “{0}”",
    "Error: {0} - {1}": "Error: {0} - {1}",
    "El aparato no deja ver sus archivos": "The device does not let its files be seen",
    "Desbloquea su pantalla (si es un teléfono, elige «Transferencia de archivos» en la notificación USB). Si ya lo hiciste, desconecta el cable, vuelve a conectarlo y prueba otra vez.":
        "Unlock its screen (if it is a phone, choose “File transfer” in the USB notification). If you already did, unplug the cable, plug it back in and try again.",
    "Se pueden ver sus archivos": "Its files can be seen",
    "No encuentro la carpeta «{0}»": "Cannot find the folder “{0}”",
    "Elige otra carpeta del desplegable, por ejemplo DCIM o Pictures.": "Choose another folder from the drop-down list, for example DCIM or Pictures.",
    "Windows dejó de ver el aparato": "Windows stopped seeing the device",
    "No pude leer el aparato": "Could not read the device",
    "{0}{1}. Desconecta y vuelve a conectar el cable; si sigue igual, reinícialo.":
        "{0}{1}. Unplug and reconnect the cable; if it still fails, restart the device.",
    "La carpeta «{0}» está vacía": "The folder “{0}” is empty",
    "Elige otra carpeta del desplegable (por ejemplo DCIM o Pictures).": "Choose another folder from the drop-down list (for example DCIM or Pictures).",
    "Encontré archivos en «{0}»": "Found files in “{0}”",
    "Todo listo": "All set",
    "Pulsa «Guardar» para crear el perfil. El programa solo lee el teléfono: nunca borra ni cambia nada en tu teléfono o cámara.":
        "Press “Save” to create the profile. The program only reads the phone: it never deletes or changes anything on your phone or camera.",
    # --- technical report (diagnostic)
    "Lectura correcta: {0} archivos de muestra": "Read OK: {0} sample files",
    "FrancOS Backup versión {0}": "FrancOS Backup version {0}",
    "Lo que Windows muestra en «Este equipo» (nombre | es disco | ruta):": "What Windows shows in “This PC” (name | is disk | path):",
    "   (nada: PowerShell no devolvió datos)": "   (nothing: PowerShell returned no data)",
    "   error de PowerShell: ": "   PowerShell error: ",
    "\n➜ Mira la lista de arriba: si tu teléfono aparece, escribe ese nombre exacto en el campo del perfil.":
        "\n➜ Look at the list above: if your phone appears, type that exact name in the profile field.",
    "\n➜ «{0}» no está en esa lista. Si tu teléfono aparece arriba con otro nombre, escribe ese nombre exacto en el perfil. Si no aparece: conéctalo, desbloquéalo y elige «Transferencia de archivos» en la notificación USB.":
        "\n➜ “{0}” is not in that list. If your phone appears above under another name, type that exact name in the profile. If it does not appear: connect it, unlock it and choose “File transfer” in the USB notification.",
    "\nCarpeta «{0}»: {1} archivos.": "\nFolder “{0}”: {1} files.",
    "\n✔ Lectura correcta: ya puedes guardar el perfil.": "\n✔ Read OK: you can now save the profile.",
    # --- backup engine log
    "falta la carpeta destino": "the destination folder is missing",
    "el origen no está conectado": "the source is not connected",
    "no puedo usar el destino: {0}": "cannot use the destination: {0}",
    "[{0}] Iniciando respaldo ({1}) desde {2}": "[{0}] Starting backup ({1}) from {2}",
    "[{0}] Aviso: {1}": "[{0}] Notice: {1}",
    "Leyendo la lista de archivos del aparato… {0:,} encontrados · lleva {1}. Con miles de archivos puede tardar varios minutos.":
        "Reading the device’s file list… {0:,} found · {1} so far. With thousands of files this can take several minutes.",
    "[{0}] No pude guardar el índice: {1}": "[{0}] Could not save the index: {1}",
    " - sin cambios": " - no changes",
    " (detenido)": " (stopped)",
    "[{0}] Terminado en {1} s - {2} copiados{3}": "[{0}] Finished in {1} s - {2} copied{3}",
    "copiados": "copied", "actualizados": "updated", "borrados": "deleted", "a_papelera": "to_trash",
    "purgados": "purged", "omitidos": "skipped", "errores": "errors",
    "{0} archivos en el origen, {1} nuevos.": "{0} files at the source, {1} new.",
    "{0} archivos en el origen, {1} nuevos o modificados.": "{0} files at the source, {1} new or modified.",
    "Omitido (más grande que el espacio asignado): {0}": "Skipped (larger than the assigned space): {0}",
    "Sin espacio: borrado el más viejo -> {0} ({1})": "Out of space: deleted the oldest -> {0} ({1})",
    "No pude borrar {0}: {1}": "Could not delete {0}: {1}",
    "Error copiando {0}: {1}": "Error copying {0}: {1}",
    "El origen se desconectó. Respaldo interrumpido.": "The source was disconnected. Backup interrupted.",
    "Fallaron 5 archivos seguidos: detengo el respaldo para no repetir el mismo problema. Revisa el último error de arriba.":
        "5 files in a row failed: stopping the backup so the same problem is not repeated. Check the last error above.",
    "AVISO: {0} archivos parecen borrados del origen (¿lectura incompleta?). No toqué nada; confirma para mandarlos a la papelera.":
        "WARNING: {0} files seem to have been deleted from the source (incomplete read?). I did not touch anything; confirm to send them to the trash.",
    "Borrado en el origen -> a la papelera ({0} días): {1}": "Deleted at the source -> moved to the trash ({0} days): {1}",
    "Se alcanzó el espacio asignado (o el disco está lleno). Faltan archivos por respaldar; aumenta el espacio o libera la papelera.":
        "The assigned space was reached (or the disk is full). Some files are still not backed up; increase the space or empty the trash.",
    "Papelera: eliminado definitivamente (más de {0} días): {1}": "Trash: permanently deleted (older than {0} days): {1}",
    "Papelera: no pude eliminar {0}: {1}": "Trash: could not delete {0}: {1}",
    # --- stored reasons (shown in the trash window; keep the Spanish key in the data files)
    "borrado en el origen": "deleted at the source",
    "versión anterior": "previous version",
    # --- theme switch
    "Tema día, noche o automático (sigue el modo claro u oscuro de Windows), con un interruptor nuevo.":
        "Day, night or automatic theme (follows Windows light/dark mode), with a new switch.",
}
