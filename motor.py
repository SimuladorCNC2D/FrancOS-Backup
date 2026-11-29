# -*- coding: utf-8 -*-
"""
motor.py - Lógica de FrancoBackup (sin interfaz gráfica).

Dos modos de respaldo:
  * "rotacion": Dashcam / CCTV. Copia solo lo nuevo (los más recientes primero) y,
                si el espacio asignado se llena, borra los archivos más viejos del
                respaldo para hacerle sitio a los nuevos.
  * "espejo":   Teléfono / carpetas. Copia lo nuevo o modificado. Si borras algo en el
                origen, el respaldo NO lo borra: lo manda a una papelera interna
                (carpeta _Papelera) durante N días (30 por defecto) y luego lo elimina.

Seguridad:
  * Solo se borran archivos que el propio programa copió (están en su índice).
  * Las copias se hacen a un archivo temporal y se renombran al terminar, así que
    si sacas el USB a medias no queda un archivo corrupto.
  * Guardia anti-desastre: si de golpe "desaparece" más de la mitad del origen
    (USB mal leído, etc.), no se manda nada a la papelera sin confirmación.
"""
import os
import sys
import json
import shutil
import time
import uuid
import threading
import logging
import shlex
import queue
import subprocess
from logging.handlers import RotatingFileHandler

from i18n import _

APP = "FrancoBackup"
VERSION = "2026.11.29-s"            # se muestra en el título: así sabes qué .exe estás usando
GB = 1024 ** 3
RESERVA_BYTES = 512 * 1024 * 1024          # espacio que siempre se deja libre en el disco destino
CARPETA_PAPELERA = "_Papelera"
EXT_VIDEO = ".mp4 .mov .avi .mkv .ts .dav .jpg .jpeg .png .gpr"
MAX_VISTOS = 200_000
TROZO = 8 * 1024 * 1024                    # copia en trozos de 8 MB (se puede detener a mitad)
IGNORAR_DIRS = {"system volume information", "$recycle.bin", "recycler",
                CARPETA_PAPELERA.lower()}


class Detenido(Exception):
    """El usuario pidió detener el respaldo."""


# --------------------------------------------------------------------------- utilidades
def dir_app():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    ruta = os.path.join(base, APP)
    os.makedirs(ruta, exist_ok=True)
    return ruta


def fmt_bytes(n):
    n = float(n)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


class Registro:
    """Escribe en archivo (rotativo) y, si hay, avisa a la interfaz."""
    def __init__(self, callback=None):
        self.cb = callback
        self.logger = logging.getLogger("francobackup")
        self.logger.setLevel(logging.INFO)
        if not self.logger.handlers:
            h = RotatingFileHandler(os.path.join(dir_app(), "francobackup.log"),
                                    maxBytes=1_000_000, backupCount=3, encoding="utf-8")
            h.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%Y-%m-%d %H:%M:%S"))
            self.logger.addHandler(h)

    def __call__(self, msg):
        try:
            self.logger.info(msg)
        except Exception:
            pass
        if self.cb:
            self.cb(msg)


# --------------------------------------------------------------------------- configuración
def ruta_config():
    return os.path.join(dir_app(), "config.json")


def config_por_defecto():
    return {"version": 1, "primera_vez": True, "auto_activo": True,
            "iniciar_con_windows": False, "perfiles": []}


def cargar_config():
    try:
        with open(ruta_config(), "r", encoding="utf-8") as f:
            cfg = json.load(f)
        base = config_por_defecto()
        base.update(cfg)
        return base
    except (OSError, ValueError):
        return config_por_defecto()


def guardar_config(cfg):
    tmp = ruta_config() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, ruta_config())


def perfil_nuevo():
    return {
        "id": uuid.uuid4().hex[:8],
        "nombre": "",
        "activo": True,
        "modo": "rotacion",                       # "rotacion" | "espejo"
        "origen": {"tipo": "unidad", "serie": "", "etiqueta": "", "carpeta": ""},
        "subcarpeta": "",                         # p. ej. DCIM
        "destino": "",
        "max_bytes": 20 * GB,
        "dias_papelera": 30,
        "extensiones": EXT_VIDEO,                 # vacío = todos los archivos
        "ultimo": "",
        "creado": time.time(),                    # para los recordatorios si nunca se ha respaldado
    }


def dias_sin_respaldo(p, ahora=None):
    """Días desde el último respaldo del perfil (o desde que se creó si nunca se ha respaldado). None si no se sabe."""
    ahora = time.time() if ahora is None else ahora
    try:
        base = time.mktime(time.strptime(p.get("ultimo", ""), "%d/%m/%Y %H:%M"))
    except (ValueError, TypeError, OverflowError):
        base = p.get("creado")
    if not isinstance(base, (int, float)):
        return None
    return max(0.0, (ahora - base) / 86400.0)


def perfiles_a_recordar(cfg, ahora=None, presentes=None, ignorar_hoy=False):
    """Perfiles activos que llevan más días sin respaldo que el límite y de los que hoy no se ha avisado aún.
    Los que están conectados con el respaldo automático encendido se respaldan solos: no se avisa de esos."""
    ahora = time.time() if ahora is None else ahora
    if not cfg.get("recordar", True):
        return []
    limite = float(cfg.get("recordar_dias", 7))
    hoy = time.strftime("%Y-%m-%d", time.localtime(ahora))
    res = []
    for p in cfg.get("perfiles", []):
        if not p.get("activo") or not p.get("recordar", True) or (p.get("recordado") == hoy and not ignorar_hoy):
            continue
        if cfg.get("auto_activo") and presentes and presentes.get(p["id"]):
            continue
        d = dias_sin_respaldo(p, ahora)
        if d is not None and d >= limite:
            res.append((p, d))
    return res


# --------------------------------------------------------------------------- unidades (Windows)
def listar_unidades(incluir_fijas=False):
    """Unidades conectadas con etiqueta y número de serie del volumen.
    Se identifica por el NÚMERO DE SERIE, no por la letra (E:, F:...), que cambia."""
    if os.name != "nt":
        return []
    import ctypes
    k32 = ctypes.windll.kernel32
    k32.SetErrorMode(1)                            # sin ventanitas de "inserte un disco"
    mascara = k32.GetLogicalDrives()
    salida = []
    for i in range(26):
        if not mascara & (1 << i):
            continue
        raiz = f"{chr(65 + i)}:\\"
        tipo = k32.GetDriveTypeW(raiz)
        if tipo == 2:
            nombre_tipo = _('Extraíble')
        elif tipo == 3 and incluir_fijas:
            nombre_tipo = _('Disco fijo/externo')
        else:
            continue
        etiqueta = ctypes.create_unicode_buffer(261)
        fs = ctypes.create_unicode_buffer(261)
        serie = ctypes.c_uint32(0)
        ok = k32.GetVolumeInformationW(raiz, etiqueta, 261, ctypes.byref(serie),
                                       None, None, fs, 261)
        if not ok:
            continue
        try:
            total, _usado, libre = shutil.disk_usage(raiz)
        except OSError:
            continue
        ser = f"{serie.value:08X}"
        salida.append({
            "letra": raiz[:2], "raiz": raiz, "etiqueta": etiqueta.value or _('(sin nombre)'),
            "serie": ser, "fs": fs.value, "tipo": nombre_tipo, "total": total, "libre": libre,
            "texto": _('{0}  {1}  -  {2}  -  {3}  -  serie {4}-{5}').format(raiz[:2], etiqueta.value or _('(sin nombre)'), fmt_bytes(total), nombre_tipo, ser[:4], ser[4:]),
        })
    return salida


def buscar_unidad(serie, etiqueta="", incluir_fijas=True):
    for u in listar_unidades(incluir_fijas):
        if serie and serie != "00000000" and u["serie"] == serie:
            return u
    if not serie or serie == "00000000":
        for u in listar_unidades(incluir_fijas):
            if etiqueta and u["etiqueta"] == etiqueta:
                return u
    return None


# --------------------------------------------------------------------------- fuentes: carpeta/unidad y teléfono (ADB)
class ErrorFuente(Exception):
    """No se pudo leer el origen (teléfono sin autorizar, adb ausente, lectura incompleta...)."""


ADB_RUTA = ""                                   # la interfaz lo rellena desde la configuración
_NOWIN = 0x08000000 if os.name == "nt" else 0   # que adb no abra ventanitas de consola
ESTADO_ADB = {"unauthorized": _('acepta la depuración USB en el teléfono'),
              "offline": _('sin respuesta (reconecta el cable)'),
              "no permissions": _('sin permisos')}


def buscar_adb():
    cands = [ADB_RUTA, shutil.which("adb") or ""]
    exe = "adb.exe" if os.name == "nt" else "adb"
    bases = {os.path.dirname(os.path.abspath(sys.argv[0])), os.path.dirname(os.path.abspath(sys.executable)),
             os.getcwd()}
    for b in bases:
        for sub in ("", "platform-tools", "scrcpy"):
            cands.append(os.path.join(b, sub, exe))
    return next((c for c in cands if c and os.path.isfile(c)), None)


def _adb(args, timeout=30):
    adb = buscar_adb()
    if not adb:
        raise ErrorFuente(_('falta adb.exe (ponlo junto al programa o elige su ruta)'))
    try:
        r = subprocess.run([adb] + args, capture_output=True, timeout=timeout,
                           stdin=subprocess.DEVNULL, creationflags=_NOWIN)
    except subprocess.TimeoutExpired:
        raise ErrorFuente(_('adb no respondió a tiempo'))
    except OSError as ex:
        raise ErrorFuente(_('no pude ejecutar adb: {0}').format(ex))
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def listar_telefonos():
    """Teléfonos Android visibles por ADB (USB o Wi-Fi)."""
    if not buscar_adb():
        return []
    try:
        _rc, out, _x = _adb(["devices", "-l"], timeout=15)
    except ErrorFuente:
        return []
    res = []
    for linea in out.splitlines():
        partes = linea.split()
        if len(partes) < 2 or linea.startswith("*") or linea.startswith("List of"):
            continue
        serie, estado = partes[0], partes[1]
        modelo = next((x[6:] for x in partes[2:] if x.startswith("model:")), serie).replace("_", " ")
        extra = "" if estado == "device" else "  -  " + _(ESTADO_ADB.get(estado, estado))
        res.append({"serie": serie, "estado": estado, "modelo": modelo,
                    "texto": f"{modelo}  -  {serie}{extra}"})
    return res


def _telefonos_windows():
    """Teléfonos/dispositivos Android que Windows ve (MTP o interfaz ADB). None si no es Windows."""
    if os.name != "nt":
        return None
    cmd = ("Get-PnpDevice -PresentOnly | Where-Object { $_.Class -in 'WPD','AndroidUsbDeviceClass' "
           "-or $_.FriendlyName -match 'ADB' } | Select-Object -ExpandProperty FriendlyName")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, timeout=25,
                           stdin=subprocess.DEVNULL, creationflags=_NOWIN)
        return sorted({x.strip() for x in r.stdout.decode("utf-8", "replace").splitlines() if x.strip()})
    except (OSError, subprocess.TimeoutExpired):
        return []


def diagnostico_adb():
    """Texto que explica por qué se ve (o no) el teléfono."""
    L = []
    adb = buscar_adb()
    L.append(f"adb.exe: {adb or _('NO ENCONTRADO')}")
    hay_device = hay_no_autorizado = False
    if adb:
        try:
            _rc, out, _e = _adb(["version"], 15)
            L.append((out.strip().splitlines() or [_('adb sin respuesta')])[0])
            _rc, out, err = _adb(["devices", "-l"], 25)
            filas = [x for x in out.splitlines() if x.strip() and not x.startswith("*") and not x.startswith("List of")]
            L.append(_('Lo que ve ADB:'))
            L += ["   " + x for x in filas] or [_('   (ningún dispositivo)')]
            if err.strip():
                L.append("   aviso: " + err.strip().splitlines()[0])
            hay_device = any("\tdevice" in x or " device " in x for x in filas)
            hay_no_autorizado = any("unauthorized" in x for x in filas)
        except ErrorFuente as ex:
            L.append(_('Error: {0}').format(ex))
    win = _telefonos_windows()
    if win is not None:
        L.append(_('Lo que ve Windows: ') + (", ".join(win) if win else _('(ningún teléfono)')))
    L.append("")
    if not adb:
        L.append(_(('➜ Falta adb.exe. Copia adb.exe (con AdbWinApi.dll y AdbWinUsbApi.dll, están '
                     'en la carpeta de scrcpy) junto a FrancOS_Backup.exe, o usa «Elegir '
                     'adb.exe…».')))
    elif hay_device:
        L.append(_('✔ ADB ve el teléfono. Cierra esto y pulsa «Buscar».'))
    elif hay_no_autorizado:
        L.append(_(('➜ El teléfono está SIN AUTORIZAR: mira su pantalla y acepta «¿Permitir '
                     'depuración USB?» (marca «Siempre permitir»). Si no sale el aviso: '
                     'desconecta, Opciones de desarrollador → «Revocar autorizaciones de '
                     'depuración USB» y vuelve a conectar.')))
    elif win:
        L.append(_((('➜ Windows ve el teléfono pero ADB no. Casi siempre es una de estas:\n'
                     '   1) «Depuración USB» apagada (Ajustes → Opciones de desarrollador).\n'
                     '   2) El USB está en «Solo cargar»: baja la barra de notificaciones y elige «Transferencia de archivos».\n'
                     '   3) Falta el controlador ADB: instala el Google USB Driver / controlador Xiaomi, o usa otro puerto/cable.\n'
                     '   4) Sin cable: Depuración inalámbrica (Android 11+): «adb pair IP:PUERTO» y luego «adb connect IP:PUERTO».'))))
    else:
        L.append(_(('➜ Ni ADB ni Windows ven el teléfono. Prueba otro cable (algunos solo cargan)'
                     ' y otro puerto USB.')))
    return "\n".join(L)


# --------------------------------------------------------------------------- teléfonos por MTP (lo mismo que ve el Explorador)
PS_EXE = "powershell"
SCRIPT_MTP = r"""
param([string]$Dispositivo, [string]$Ruta)
$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = $utf8
[Console]::InputEncoding = $utf8
$out = [Console]::Out
function Say([string]$s) { $out.WriteLine($s); $out.Flush() }
function NombreReal($it) {
  $n = [string]$it.Name
  if ($n.Contains('.')) { return $n }
  $f = $null
  try { $f = [string]$it.ExtendedProperty('System.FileName') } catch { }
  if ([string]::IsNullOrEmpty($f)) { return $n }
  return $f
}

$script:rapido = $false
$script:avisoIni = ''
$script:fallos = 0
try {
  Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
public static class FrancoMtp {
  [ComImport, Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  interface IShellItem {
    [PreserveSig] int BindToHandler(IntPtr pbc, ref Guid bhid, ref Guid riid, out IntPtr ppv);
  }
  [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
  static extern void SHCreateItemFromParsingName(string path, IntPtr pbc, ref Guid riid, [MarshalAs(UnmanagedType.Interface)] out IShellItem item);
  public static long Copiar(string origen, string destino) {
    Guid iidItem = new Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe");
    Guid bhidStream = new Guid("1cebb3ab-7c10-499a-a417-92ca16c4cb83");
    Guid iidStream = new Guid("0000000c-0000-0000-c000-000000000046");
    IShellItem item;
    SHCreateItemFromParsingName(origen, IntPtr.Zero, ref iidItem, out item);
    IntPtr ppv;
    int hr = item.BindToHandler(IntPtr.Zero, ref bhidStream, ref iidStream, out ppv);
    if (hr != 0 || ppv == IntPtr.Zero) throw new IOException("BIND " + hr);
    IStream s = (IStream)Marshal.GetObjectForIUnknown(ppv);
    Marshal.Release(ppv);
    IntPtr pn = Marshal.AllocHGlobal(8);
    long total = 0;
    try {
      byte[] buf = new byte[1 << 20];
      using (FileStream fs = new FileStream(destino, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 20)) {
        while (true) {
          Marshal.WriteInt32(pn, 0);
          s.Read(buf, buf.Length, pn);
          int n = Marshal.ReadInt32(pn);
          if (n <= 0) break;
          fs.Write(buf, 0, n);
          total += n;
        }
      }
    } finally {
      Marshal.FreeHGlobal(pn);
      Marshal.ReleaseComObject(s);
    }
    return total;
  }
}
'@
  $script:rapido = $true
} catch { $script:rapido = $false; $script:avisoIni = 'No se pudo preparar la copia rapida: ' + $_.Exception.Message }
try {
  $shell = New-Object -ComObject Shell.Application
  $pc = $shell.NameSpace(17)
  $dev = $null
  foreach ($i in $pc.Items()) { if ($i.Name -eq $Dispositivo) { $dev = $i; break } }
  if ($dev -eq $null) { throw 'NO_DISPOSITIVO' }
  $stores = @()
  foreach ($x in $dev.GetFolder.Items()) { $stores += $x }
  if ($stores.Count -eq 0) { throw 'SIN_ALMACENAMIENTO' }
  $segs = @($Ruta -split '[\\/]' | Where-Object { $_ -ne '' })
  $sel = $stores[0]
  if ($segs.Count -gt 0) {
    foreach ($st in $stores) {
      if ($st.Name -eq $segs[0]) {
        $sel = $st
        if ($segs.Count -gt 1) { $segs = @($segs[1..($segs.Count - 1)]) } else { $segs = @() }
        break
      }
    }
  }
  $base = $sel.GetFolder
  foreach ($s in $segs) {
    $next = $null
    foreach ($c in $base.Items()) { if ($c.Name -eq $s) { $next = $c; break } }
    if ($next -eq $null) {
      $otras = @()
      foreach ($c in $base.Items()) { if ($c.IsFolder -and $otras.Count -lt 15) { $otras += [string]$c.Name } }
      throw ('NO_RUTA:' + $s + '|' + ($otras -join ', '))
    }
    $base = $next.GetFolder
  }
} catch { Say ('ERR|' + $_.Exception.Message); exit 2 }

$script:cont = 0
$script:tope = 0
function Listar($folder, [string]$pref) {
  foreach ($it in $folder.Items()) {
    if ($script:tope -gt 0 -and $script:cont -ge $script:tope) { return }
    if ($it.IsFolder) {
      $nm = [string]$it.Name
      if (-not $nm.StartsWith('.')) { $sub = $it.GetFolder; Listar $sub ($pref + $nm + '/') }
    } else {
      $n = NombreReal $it
      if ($n.StartsWith('.')) { continue }
      $ep = 0
      try { $d = $it.ModifyDate; $ep = [int64](([DateTimeOffset]$d).ToUnixTimeSeconds()) } catch { }
      $sz = 0
      try { $sz = [int64]$it.Size } catch { }
      Say ('F|' + $sz + '|' + $ep + '|' + $pref + $n)
      $script:cont = $script:cont + 1
      if (($script:cont % 20) -eq 0) { Say ('P|' + $script:cont) }
    }
  }
}

$cache = @{}
function Mapa([string]$dirRel) {
  if ($cache.ContainsKey($dirRel)) { return $cache[$dirRel] }
  $f = $base
  if ($dirRel -ne '') {
    foreach ($seg in ($dirRel -split '/')) {
      $next = $null
      foreach ($c in $f.Items()) { if ($c.Name -eq $seg) { $next = $c; break } }
      if ($next -eq $null) { throw ('NO_RUTA:' + $seg) }
      $f = $next.GetFolder
    }
  }
  $m = @{}
  foreach ($c in $f.Items()) { if (-not $c.IsFolder) { $m[(NombreReal $c)] = $c } }
  $cache[$dirRel] = $m
  return $m
}

function Copiar([string]$rel, [string]$destdir, [int64]$tam) {
  $idx = $rel.LastIndexOf('/')
  if ($idx -ge 0) { $dirRel = $rel.Substring(0, $idx); $fn = $rel.Substring($idx + 1) } else { $dirRel = ''; $fn = $rel }
  $m = Mapa $dirRel
  if (-not $m.ContainsKey($fn)) { throw ('NO_ARCHIVO:' + $rel) }
  $it = $m[$fn]
  $esperado = 0
  if ($tam -gt 0) { $esperado = $tam } else { try { $esperado = [int64]$it.Size } catch { } }
  if ($script:avisoIni) { Say ('W|' + $script:avisoIni); $script:avisoIni = '' }
  $destdir = $destdir.Replace('/', '\')
  New-Item -ItemType Directory -Force -Path $destdir | Out-Null
  $destdir = (Resolve-Path -LiteralPath $destdir).ProviderPath
  $df = $shell.NameSpace($destdir)
  if ($df -eq $null) { $df = $shell.NameSpace((New-Object -ComObject Scripting.FileSystemObject).GetFolder($destdir).ShortPath) }
  if ($df -eq $null) { throw 'NO_DESTINO' }
  if ($script:rapido) {
    try {
      $dest1 = Join-Path $destdir $fn
      $n = [FrancoMtp]::Copiar([string]$it.Path, $dest1)
      if ($n -gt 0 -and ($esperado -le 0 -or $n -eq $esperado)) { $script:fallos = 0; return }
      Remove-Item -LiteralPath $dest1 -Force -ErrorAction SilentlyContinue
      $script:fallos++
      Say ('W|Copia rapida incompleta (' + $n + ' de ' + $esperado + ' bytes); uso el metodo de Windows')
    } catch {
      Remove-Item -LiteralPath (Join-Path $destdir $fn) -Force -ErrorAction SilentlyContinue
      $script:fallos++
      Say ('W|Copia rapida fallo: ' + $_.Exception.Message)
    }
    if ($script:fallos -ge 3) { $script:rapido = $false; Say 'W|Desactivo la copia rapida tras 3 fallos seguidos' }
  }
  $df.CopyHere($it, 1556)
  $ultimo = -1
  $cambio = Get-Date
  while ($true) {
    Start-Sleep -Milliseconds 400
    $arch = @(Get-ChildItem -LiteralPath $destdir -File -ErrorAction SilentlyContinue)
    if ($arch.Count -gt 0) {
      $len = $arch[0].Length
      if ($len -ne $ultimo) { $ultimo = $len; $cambio = Get-Date }
      $libre = $false
      try { $fs = [IO.File]::Open($arch[0].FullName, 'Open', 'Read', 'None'); $fs.Close(); $libre = $true } catch { }
      $quieto = ((Get-Date) - $cambio).TotalSeconds
      if ($libre -and $len -gt 0 -and $esperado -gt 0 -and $len -eq $esperado) { return }
      if ($libre -and $len -gt 0 -and $quieto -ge 15) { return }
    }
    if (((Get-Date) - $cambio).TotalSeconds -ge 120) { throw 'TIMEOUT' }
  }
}

Say 'READY'
while ($true) {
  $line = [Console]::In.ReadLine()
  if ($line -eq $null) { break }
  $p = $line -split "`t"
  try {
    switch ($p[0]) {
      'LIST' { $script:cont = 0; $script:tope = 0; Listar $base ''; Say 'END' }
      'PEEK' { $script:cont = 0; $script:tope = [int]$p[1]; Listar $base ''; Say 'END' }
      'COPY' { Copiar $p[1] $p[2] $p[3]; Say 'OK' }
      'QUIT' { exit 0 }
      default { Say 'ERR|comando desconocido' }
    }
  } catch { Say ('ERR|' + $_.Exception.Message) }
}
"""

_CMD_ENTRADAS = ("[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false); "
                 "$s = New-Object -ComObject Shell.Application; "
                 "foreach ($i in $s.NameSpace(17).Items()) { '{0}|{1}|{2}' -f $i.Name, $i.IsFileSystem, $i.Path }")
ULTIMO_ERROR_PS = ""


def entradas_este_equipo():
    """TODO lo que Windows lista en «Este equipo»: [(nombre, es_unidad_de_archivos, ruta)]."""
    global ULTIMO_ERROR_PS
    ULTIMO_ERROR_PS = ""
    if os.name != "nt" and PS_EXE == "powershell":
        return []
    try:
        r = subprocess.run([PS_EXE, "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-Command", _CMD_ENTRADAS],
                           capture_output=True, timeout=60, stdin=subprocess.DEVNULL, creationflags=_NOWIN)
    except (OSError, subprocess.TimeoutExpired) as ex:
        ULTIMO_ERROR_PS = _('no pude ejecutar PowerShell: {0}').format(ex)
        return []
    if r.returncode != 0 and r.stderr:
        ULTIMO_ERROR_PS = r.stderr.decode("utf-8", "replace").strip()[:400]
    filas = []
    for x in r.stdout.decode("utf-8-sig", "replace").splitlines():
        p = x.strip().split("|", 2)
        if len(p) == 3 and p[0]:
            filas.append((p[0], p[1].lower() == "true", p[2]))
    return filas


def listar_este_equipo():
    """Nombres de todo lo que aparece en «Este equipo» (unidades y dispositivos)."""
    return sorted({n for n, _fs, _r in entradas_este_equipo()})


def listar_dispositivos_mtp():
    """Teléfonos/cámaras (dispositivos que no son unidades de disco). [] si no es Windows."""
    return sorted({n for n, fs, ruta in entradas_este_equipo() if (not fs) or "#" in ruta})


def _error_mtp(m):
    e = ErrorFuente(_msg_mtp(m))
    e.codigo = (m or "").strip().split(":")[0].split("|")[0]
    return e


def fmt_tiempo(seg):
    seg = int(seg)
    if seg < 60:
        return f"{seg} s"
    if seg < 3600:
        return f"{seg // 60} min" + (f" {seg % 60} s" if seg < 600 else "")
    return f"{seg // 3600} h {(seg % 3600) // 60} min"


def _msg_mtp(m):
    m = (m or "").strip()
    if m.startswith("NO_DISPOSITIVO"):
        return _('Windows ya no ve el aparato')
    if m.startswith("SIN_ALMACENAMIENTO"):
        return _(('el aparato está bloqueado o en «Solo cargar»: desbloquéalo y, si es un '
                   'teléfono, elige «Transferencia de archivos»'))
    if m.startswith("NO_RUTA:"):
        seg, _x, otras = m[8:].partition("|")
        return _('no existe la carpeta «{0}» en el aparato').format(seg) + (_('. Carpetas que sí hay: {0}').format(otras) if otras else "")
    if m.startswith("NO_ARCHIVO:"):
        return _('el archivo ya no está en el aparato: {0}').format(m[11:])
    if m.startswith("NO_DESTINO"):
        return _(('Windows no pudo usar la carpeta de destino para recibir el archivo (revisa '
                   'que exista y que tengas permiso de escritura)'))
    if m.startswith("TIMEOUT"):
        return _('el aparato dejó de responder durante la copia')
    return m or _('error desconocido')


class FuenteMtp:
    """Lee el teléfono como lo hace el Explorador de Windows (Shell.Application), con un PowerShell
    persistente por respaldo. No necesita ADB ni activar la depuración."""
    def __init__(self, dispositivo, ruta):
        self.dispositivo, self.ruta = dispositivo, (ruta or "DCIM").strip("\\/ ")
        self.proc, self.q, self.err = None, None, []
        self._avisos = set()
        self.on_aviso = None
        self.on_progreso = None

    def __str__(self):
        return _('teléfono {0}\\{1}').format(self.dispositivo, self.ruta)

    # -- proceso
    def _lector(self, proc, q):
        try:
            for raw in proc.stdout:
                q.put(raw.decode("utf-8-sig", "replace").rstrip("\r\n"))
        finally:
            q.put(None)

    def _lector_err(self, proc):
        for raw in proc.stderr:
            self.err.append(raw.decode("utf-8", "replace").strip())
            self.err = self.err[-5:]

    def _avisar(self, msg):
        if msg in self._avisos:
            return
        self._avisos.add(msg)
        if getattr(self, "on_aviso", None):
            self.on_aviso(msg)

    def _iniciar(self):
        if self.proc and self.proc.poll() is None:
            return
        ruta_ps = os.path.join(dir_app(), "mtp_worker.ps1")
        if not os.path.exists(ruta_ps) or open(ruta_ps, encoding="ascii", errors="replace").read() != SCRIPT_MTP:
            with open(ruta_ps, "w", encoding="ascii", newline="\r\n") as f:
                f.write(SCRIPT_MTP)
        self.q = queue.Queue()
        self.proc = subprocess.Popen(
            [PS_EXE, "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", ruta_ps,
             "-Dispositivo", self.dispositivo, "-Ruta", self.ruta],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_NOWIN)
        threading.Thread(target=self._lector, args=(self.proc, self.q), daemon=True).start()
        threading.Thread(target=self._lector_err, args=(self.proc,), daemon=True).start()
        linea = self._leer(90)
        if linea != "READY":
            self.cerrar()
            raise _error_mtp(linea[4:] if (linea or "").startswith("ERR|") else (self.err[-1] if self.err else _('no pude abrir el teléfono')))

    def _leer(self, timeout):
        try:
            return self.q.get(timeout=timeout)
        except queue.Empty:
            raise ErrorFuente(_('el teléfono no responde'))

    def _enviar(self, linea):
        try:
            self.proc.stdin.write((linea + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except (OSError, ValueError):
            raise ErrorFuente(_('se perdió la conexión con el teléfono'))

    def cerrar(self):
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            try:
                p.stdin.write(b"QUIT\n")
                p.stdin.flush()
                p.wait(timeout=3)
            except Exception:
                pass
            if p.poll() is None:
                p.kill()

    # -- interfaz común de fuentes
    def disponible(self):
        return self.dispositivo in listar_este_equipo()

    def escanear(self, exts):
        return self._listar("LIST", exts)

    def muestra(self, n=10):
        """Lectura rápida: solo los primeros n archivos (para comprobar que todo funciona)."""
        return self._listar(f"PEEK\t{n}", set())

    def _listar(self, orden, exts):
        self._iniciar()
        self._enviar(orden)
        salida = []
        n, t0, ultimo = 0, time.time(), time.time()
        while True:
            try:
                l = self.q.get(timeout=2)
            except queue.Empty:
                if time.time() - ultimo > 900:
                    raise ErrorFuente(_('el aparato no responde'))
                if self.on_progreso:
                    self.on_progreso(n, int(time.time() - t0))
                continue
            ultimo = time.time()
            if l is not None and l.startswith("P|"):
                try:
                    n = int(l[2:])
                except ValueError:
                    pass
                if self.on_progreso:
                    self.on_progreso(n, int(time.time() - t0))
                continue
            if l is None:
                raise ErrorFuente(_(('Windows dejó de responder al leer el teléfono. Desconecta y vuelve a '
                                      'conectar el cable')))
            if l == "END":
                return salida
            if l.startswith("ERR|"):
                raise _error_mtp(l[4:])
            if not l.startswith("F|"):
                continue
            partes = l[2:].split("|", 2)
            if len(partes) != 3:
                continue
            try:
                tam, mt = int(partes[0]), float(partes[1])
            except ValueError:
                continue
            rel = partes[2]
            if exts and os.path.splitext(rel)[1].lower() not in exts:
                continue
            salida.append((rel, tam, mt))

    def copiar(self, rel, dst, stop, mt, tam=0):
        stage = os.path.abspath(os.path.normpath(dst)) + ".francostage"   # Windows exige barras homogéneas
        shutil.rmtree(stage, ignore_errors=True)
        os.makedirs(stage, exist_ok=True)
        try:
            self._iniciar()
            self._enviar(f"COPY\t{rel}\t{stage}\t{int(tam or 0)}")
            while True:
                try:
                    l = self.q.get(timeout=0.5)
                except queue.Empty:
                    if stop.is_set():
                        self.cerrar()
                        raise Detenido()
                    continue
                if l is None:
                    raise OSError(_('Windows dejó de responder al copiar el archivo'))
                if l.startswith("W|"):
                    self._avisar(l[2:])
                    continue
                if l == "OK":
                    break
                if l.startswith("ERR|"):
                    raise OSError(_msg_mtp(l[4:]))
            archivos = [f for f in os.listdir(stage)]
            if not archivos:
                raise OSError(_('Windows no entregó el archivo'))
            origen = os.path.join(stage, archivos[0])
            if mt and mt > 0:
                os.utime(origen, (mt, mt))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.replace(origen, dst)
        finally:
            shutil.rmtree(stage, ignore_errors=True)


def comprobar_telefono(dispositivo, ruta):
    """Comprobación paso a paso pensada para la persona que usa el programa.
    Devuelve (pasos, informe_tecnico); cada paso = (estado, titulo, detalle) con estado ok | mal | aviso."""
    ruta = (ruta or "DCIM").strip("\\/ ") or "DCIM"
    pasos = []
    todo = entradas_este_equipo()
    tec = [f"FrancOS Backup {VERSION}", f"telefono={dispositivo!r} carpeta={ruta!r}",
           _('Este equipo: ') + "; ".join(f"{n}|{'disco' if fs else 'dispositivo'}|{r[:60]}" for n, fs, r in todo)]
    if ULTIMO_ERROR_PS:
        tec.append("PowerShell: " + ULTIMO_ERROR_PS)
    ayuda = (_(('Conéctalo con el cable USB y enciéndelo. Si es un teléfono, desbloquea su '
                 'pantalla y, en la notificación «Cargando este dispositivo por USB», elige '
                 '«Transferencia de archivos». Si es una GoPro, enciéndela y espera a que '
                 'indique que está conectada por USB. Si no aparece, prueba con otro cable '
                 '(algunos solo cargan) o con otro puerto USB.')))
    if not todo:
        pasos.append(("mal", _('No pude consultar a Windows'),
                      _('Cierra el programa y vuelve a abrirlo. Si sigue igual, reinicia el equipo.')))
        return pasos, "\n".join(tec)
    otros = [n for n, fs, r in todo if (not fs) or "#" in r]
    if not dispositivo:
        if otros:
            pasos.append(("aviso", _('Elige tu teléfono o cámara'),
                          _('Windows ve estos dispositivos: ') + ", ".join(otros) + _(('. Elígelo en la lista (o escribe su nombre tal cual aparece en «Este '
                                                                                        'equipo») y vuelve a probar.'))))
        else:
            pasos.append(("mal", _('Windows no ve ningún teléfono ni cámara'), ayuda))
        return pasos, "\n".join(tec)
    if dispositivo not in [n for n, _fs, _r in todo]:
        det = ayuda
        if otros:
            det += _(('\n'
                       '\n'
                       'Windows sí ve: {0}. Si ese es tu aparato, escribe su nombre exacto en el '
                       'campo de la lista.')).format(', '.join(otros))
        pasos.append(("mal", _('Windows no ve «{0}»').format(dispositivo), det))
        return pasos, "\n".join(tec)
    pasos.append(("ok", _('Windows ve «{0}»').format(dispositivo), ""))
    f = FuenteMtp(dispositivo, ruta)
    try:
        filas = f.muestra(10)
    except ErrorFuente as ex:
        cod = getattr(ex, "codigo", "")
        tec.append(_('Error: {0} - {1}').format(cod, ex))
        if cod == "SIN_ALMACENAMIENTO":
            pasos.append(("mal", _('El aparato no deja ver sus archivos'),
                          _(('Desbloquea su pantalla (si es un teléfono, elige «Transferencia de archivos»'
                              ' en la notificación USB). Si ya lo hiciste, desconecta el cable, vuelve a '
                              'conectarlo y prueba otra vez.'))))
        elif cod == "NO_RUTA":
            pasos.append(("ok", _('Se pueden ver sus archivos'), ""))
            pasos.append(("mal", _('No encuentro la carpeta «{0}»').format(ruta),
                          str(ex).split(". ", 1)[-1] if ". " in str(ex) else _('Elige otra carpeta del desplegable, por ejemplo DCIM o Pictures.')))
        elif cod == "NO_DISPOSITIVO":
            pasos.append(("mal", _('Windows dejó de ver el aparato'), ayuda))
        else:
            pasos.append(("mal", _('No pude leer el aparato'),
                          _('{0}{1}. Desconecta y vuelve a conectar el cable; si sigue igual, reinícialo.').format(str(ex)[:1].upper(), str(ex)[1:])))
        return pasos, "\n".join(tec)
    finally:
        f.cerrar()
    pasos.append(("ok", _('Se pueden ver sus archivos'), ""))
    if not filas:
        pasos.append(("aviso", _('La carpeta «{0}» está vacía').format(ruta),
                      _('Elige otra carpeta del desplegable (por ejemplo DCIM o Pictures).')))
        return pasos, "\n".join(tec)
    ej = "\n".join(f"{time.strftime('%d/%m/%Y', time.localtime(mt)) if mt else '--/--/----'}   "
                   f"{fmt_bytes(tam):>9}   {rel}" for rel, tam, mt in filas[:8])
    pasos.append(("ok", _('Encontré archivos en «{0}»').format(ruta), ej))
    pasos.append(("ok", _('Todo listo'), _(('Pulsa «Guardar» para crear el perfil. El programa solo lee el teléfono: '
                                             'nunca borra ni cambia nada en tu teléfono o cámara.'))))
    tec.append(_('Lectura correcta: {0} archivos de muestra').format(len(filas)))
    return pasos, "\n".join(tec)


def diagnostico_mtp(dispositivo, ruta):
    L = []
    L.append(_('FrancOS Backup versión {0}').format(VERSION))
    todo = entradas_este_equipo()
    L.append(_('Lo que Windows muestra en «Este equipo» (nombre | es disco | ruta):'))
    L += ["   " + f"{n} | {'disco' if fs else 'dispositivo'} | {r[:70]}" for n, fs, r in todo] or [_('   (nada: PowerShell no devolvió datos)')]
    if ULTIMO_ERROR_PS:
        L.append(_('   error de PowerShell: ') + ULTIMO_ERROR_PS)
    if not dispositivo:
        L.append(_(('\n'
                     '➜ Mira la lista de arriba: si tu teléfono aparece, escribe ese nombre exacto'
                     ' en el campo del perfil.')))
        return "\n".join(L)
    if dispositivo not in {n for n, _fs, _r in todo}:
        L.append(_(('\n'
                     '➜ «{0}» no está en esa lista. Si tu teléfono aparece arriba con otro nombre,'
                     ' escribe ese nombre exacto en el perfil. Si no aparece: conéctalo, '
                     'desbloquéalo y elige «Transferencia de archivos» en la notificación USB.')).format(dispositivo))
        return "\n".join(L)
    f = FuenteMtp(dispositivo, ruta)
    try:
        filas = f.escanear(set())
        L.append(_(('\n'
                     'Carpeta «{0}»: {1} archivos.')).format(f.ruta, len(filas)))
        for rel, tam, mt in sorted(filas, key=lambda x: -x[2])[:12]:
            L.append(f"   {time.strftime('%d/%m/%Y %H:%M', time.localtime(mt)) if mt else '?':<17} {fmt_bytes(tam):>9}  {rel}")
        L.append(_(('\n'
                     '✔ Lectura correcta: ya puedes guardar el perfil.')))
    except ErrorFuente as ex:
        L.append(f"\n➜ {ex}")
    finally:
        f.cerrar()
    return "\n".join(L)


class FuenteLocal:
    def __init__(self, base):
        self.base = base

    def __str__(self):
        return self.base

    def disponible(self):
        return os.path.isdir(self.base)

    def escanear(self, exts):
        return _escanear(self.base, exts)

    def copiar(self, rel, dst, stop, mt, tam=0):
        _copiar(os.path.join(self.base, rel), dst, stop)


class FuenteAdb:
    def __init__(self, serie, base, etiqueta=""):
        self.serie, self.etiqueta = serie, etiqueta
        self.base = base.rstrip("/") or "/"

    def __str__(self):
        return _('teléfono {0}:{1}').format(self.etiqueta or self.serie, self.base)

    def disponible(self):
        try:
            rc, out, _x = _adb(["-s", self.serie, "get-state"], timeout=10)
        except ErrorFuente:
            return False
        return rc == 0 and out.strip() == "device"

    def escanear(self, exts):
        cmd = f"find {shlex.quote(self.base + '/')} -type f -exec stat -c '%s|%Y|%n' {{}} +"
        rc, out, err = _adb(["-s", self.serie, "shell", cmd], timeout=1200)
        if rc != 0:
            # Mejor fallar que dar una lista incompleta: una lista corta haría creer que borraste archivos.
            msg = (err.strip().splitlines() or [_('lectura incompleta')])[0]
            raise ErrorFuente(_('no pude leer el teléfono ({0}). Elige una carpeta concreta, p. ej. /sdcard/DCIM').format(msg))
        prefijo = self.base.rstrip("/") + "/"
        salida = []
        for linea in out.splitlines():
            partes = linea.split("|", 2)
            if len(partes) != 3:
                continue
            try:
                tam, mt = int(partes[0]), float(partes[1])
            except ValueError:
                continue
            ruta = partes[2].replace("//", "/")
            if not ruta.startswith(prefijo):
                continue
            rel = ruta[len(prefijo):]
            if not rel or any(c.startswith(".") for c in rel.split("/")):
                continue
            if exts and os.path.splitext(rel)[1].lower() not in exts:
                continue
            salida.append((rel, tam, mt))
        return salida

    def copiar(self, rel, dst, stop, mt, tam=0):
        adb = buscar_adb()
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + ".francopart"
        proc = None
        try:
            proc = subprocess.Popen([adb, "-s", self.serie, "pull", "-a", f"{self.base}/{rel}", tmp],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.PIPE, creationflags=_NOWIN)
            while True:
                try:
                    proc.wait(timeout=0.5)
                    break
                except subprocess.TimeoutExpired:
                    if stop.is_set():
                        proc.kill()
                        proc.wait()
                        raise Detenido()
            if proc.returncode != 0 or not os.path.exists(tmp):
                err = proc.stderr.read().decode("utf-8", "replace").strip()
                raise OSError(err or _('adb pull falló'))
            os.utime(tmp, (mt, mt))
            os.replace(tmp, dst)
        except BaseException:
            if proc and proc.poll() is None:
                proc.kill()
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise


def resolver_fuente(p):
    """Objeto fuente listo para usar ahora mismo, o None si no está conectado."""
    o = p["origen"]
    sub = (p.get("subcarpeta") or "").strip("\\/ ")
    if o.get("tipo") == "mtp":
        ruta = (o.get("carpeta") or "DCIM").replace("/", "\\")
        if sub:
            ruta += "\\" + sub.replace("/", "\\")
        f = FuenteMtp(o.get("etiqueta", ""), ruta)
        return f if f.disponible() else None
    if o.get("tipo") == "adb":
        base = (o.get("carpeta") or "/sdcard/DCIM").rstrip("/")
        if sub:
            base += "/" + sub.replace("\\", "/")
        f = FuenteAdb(o.get("serie", ""), base, o.get("etiqueta", ""))
        return f if f.disponible() else None
    if o.get("tipo") == "carpeta":
        base = o.get("carpeta", "")
    else:
        u = buscar_unidad(o.get("serie", ""), o.get("etiqueta", ""))
        base = u["raiz"] if u else ""
    if not base or not os.path.isdir(base):
        return None
    if sub:
        base = os.path.join(base, sub)
    return FuenteLocal(base) if os.path.isdir(base) else None


# --------------------------------------------------------------------------- estado por perfil
def _clave(orig, tam, mtime):
    return f"{orig}|{tam}|{int(mtime)}"


class Estado:
    """Índice de lo que el programa copió. Vive en el destino (si mueves la carpeta, se va con ella)."""
    def __init__(self, destino, pid):
        self.destino = destino
        self.ruta = os.path.join(destino, f".francobackup_{pid}.json")
        self.archivos = {}      # ruta_en_destino -> {orig, tam, mtime}
        self.vistos = []        # claves de todo lo que alguna vez se copió (aunque luego se borre)
        self._vistos = set()
        self.papelera = []      # {ruta, orig, tam, borrado(epoch), motivo}
        self._cargar()

    def _cargar(self):
        try:
            with open(self.ruta, "r", encoding="utf-8") as f:
                d = json.load(f)
        except OSError:
            return
        except ValueError:
            try:
                os.replace(self.ruta, self.ruta + ".dañado")
            except OSError:
                pass
            return
        self.archivos = d.get("archivos", {})
        self.vistos = d.get("vistos", [])
        self._vistos = set(self.vistos)
        self.papelera = d.get("papelera", [])

    def guardar(self):
        os.makedirs(self.destino, exist_ok=True)
        if len(self.vistos) > MAX_VISTOS:
            self.vistos = self.vistos[-MAX_VISTOS:]
            self._vistos = set(self.vistos)
        tmp = self.ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"archivos": self.archivos, "vistos": self.vistos,
                       "papelera": self.papelera}, f, ensure_ascii=False)
        os.replace(tmp, self.ruta)

    def visto(self, clave):
        return clave in self._vistos

    def agregar(self, destrel, orig, tam, mtime):
        self.archivos[destrel] = {"orig": orig, "tam": tam, "mtime": mtime}
        k = _clave(orig, tam, mtime)
        if k not in self._vistos:
            self._vistos.add(k)
            self.vistos.append(k)

    def quitar(self, destrel):
        self.archivos.pop(destrel, None)

    def usado(self):
        return (sum(r["tam"] for r in self.archivos.values())
                + sum(e["tam"] for e in self.papelera))

    def mas_viejo(self):
        if not self.archivos:
            return None
        k = min(self.archivos, key=lambda x: self.archivos[x]["mtime"])
        return k, self.archivos[k]

    def limpiar_inexistentes(self):
        """Si alguien borró a mano un archivo del respaldo, lo olvidamos (no lo trates como 'borrado del origen')."""
        for k in list(self.archivos):
            if not os.path.exists(os.path.join(self.destino, k)):
                self.archivos.pop(k)


def info_destino(destino, pid):
    """(espacio libre del disco, bytes que ya usa este perfil) -> para calcular el rango del deslizador."""
    p = destino
    while p and not os.path.exists(p):
        padre = os.path.dirname(p)
        if padre == p:
            break
        p = padre
    try:
        libre = shutil.disk_usage(p or ".").free
    except OSError:
        libre = 0
    usado = Estado(destino, pid).usado() if os.path.isdir(destino) else 0
    return libre, usado


# --------------------------------------------------------------------------- operaciones de archivo
def _parse_exts(texto):
    return {e if e.startswith(".") else "." + e
            for e in (texto or "").lower().replace(",", " ").split()}


def _escanear(raiz, exts):
    salida = []
    for dp, dn, fn in os.walk(raiz):
        dn[:] = [d for d in dn if d.lower() not in IGNORAR_DIRS and not d.startswith(".")]
        for f in fn:
            if f.startswith(".") or f.startswith("~$") or f.lower().endswith(".francopart"):
                continue
            if exts and os.path.splitext(f)[1].lower() not in exts:
                continue
            ruta = os.path.join(dp, f)
            try:
                st = os.stat(ruta)
            except OSError:
                continue
            salida.append((os.path.relpath(ruta, raiz).replace("\\", "/"), st.st_size, st.st_mtime))
    return salida


def _copiar(src, dst, stop):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".francopart"
    try:
        with open(src, "rb") as fi, open(tmp, "wb") as fo:
            while True:
                if stop.is_set():
                    raise Detenido()
                b = fi.read(TROZO)
                if not b:
                    break
                fo.write(b)
        shutil.copystat(src, tmp)               # conserva la fecha original del video
        os.replace(tmp, dst)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _podar_vacias(destino, ruta_archivo):
    d = os.path.dirname(ruta_archivo)
    raiz = os.path.abspath(destino)
    while os.path.abspath(d) != raiz and os.path.abspath(d).startswith(raiz):
        try:
            os.rmdir(d)
        except OSError:
            break
        d = os.path.dirname(d)


def _hay_espacio(destino, cap, usado, necesita):
    try:
        libre = shutil.disk_usage(destino).free
    except OSError:
        return False
    return usado + necesita <= cap and libre - necesita >= RESERVA_BYTES


def _destrel_rotacion(rel, mtime, destino, estado):
    dia = time.strftime("%Y-%m-%d", time.localtime(mtime))
    nombre = os.path.basename(rel)
    cand = f"{dia}/{nombre}"
    n = 1
    while cand in estado.archivos or os.path.exists(os.path.join(destino, cand)):
        base, ext = os.path.splitext(nombre)
        cand = f"{dia}/{base}_{n}{ext}"
        n += 1
    return cand


def _a_papelera(estado, destino, destrel, motivo):
    src = os.path.join(destino, destrel)
    reg = estado.archivos.get(destrel)
    if not os.path.exists(src):
        estado.quitar(destrel)
        return False
    ahora = time.time()
    trel = f"{time.strftime('%Y-%m-%d', time.localtime(ahora))}/{destrel}"
    tdst = os.path.join(destino, CARPETA_PAPELERA, trel)
    if os.path.exists(tdst):
        base, ext = os.path.splitext(trel)
        trel = f"{base}_{time.strftime('%H%M%S', time.localtime(ahora))}{ext}"
        tdst = os.path.join(destino, CARPETA_PAPELERA, trel)
    os.makedirs(os.path.dirname(tdst), exist_ok=True)
    shutil.move(src, tdst)
    estado.papelera.append({"ruta": trel, "orig": destrel,
                            "tam": reg["tam"] if reg else os.path.getsize(tdst),
                            "borrado": ahora, "motivo": motivo})
    estado.quitar(destrel)
    _podar_vacias(destino, src)
    return True


def _purgar(estado, destino, dias, log):
    limite = time.time() - dias * 86400
    quedan, purgados = [], 0
    for e in estado.papelera:
        ruta = os.path.join(destino, CARPETA_PAPELERA, e["ruta"])
        if not os.path.exists(ruta):
            continue                                  # el usuario ya lo sacó/borró
        if e["borrado"] < limite:
            try:
                os.remove(ruta)
                _podar_vacias(os.path.join(destino, CARPETA_PAPELERA), ruta)
                purgados += 1
                log(_('Papelera: eliminado definitivamente (más de {0} días): {1}').format(dias, e['orig']))
            except OSError as ex:
                log(_('Papelera: no pude eliminar {0}: {1}').format(e['orig'], ex))
                quedan.append(e)
        else:
            quedan.append(e)
    estado.papelera = quedan
    return purgados


# --------------------------------------------------------------------------- papelera: listar / restaurar
def listar_papelera(p):
    est = Estado(p["destino"], p["id"])
    salida = []
    for e in est.papelera:
        if os.path.exists(os.path.join(p["destino"], CARPETA_PAPELERA, e["ruta"])):
            dias = max(1, int(p.get("dias_papelera", 30)))
            quedan = max(0, dias - int((time.time() - e["borrado"]) // 86400))
            salida.append({**e, "quedan_dias": quedan})
    return salida


def restaurar(p, ruta_en_papelera):
    """Devuelve un archivo de la papelera a su sitio. Queda fuera del índice, así que el
    programa no volverá a mandarlo a la papelera aunque ya no exista en el teléfono."""
    est = Estado(p["destino"], p["id"])
    for e in est.papelera:
        if e["ruta"] == ruta_en_papelera:
            src = os.path.join(p["destino"], CARPETA_PAPELERA, e["ruta"])
            dst = os.path.join(p["destino"], e["orig"])
            if os.path.exists(dst):
                base, ext = os.path.splitext(dst)
                dst = f"{base}_restaurado{ext}"
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            _podar_vacias(os.path.join(p["destino"], CARPETA_PAPELERA), src)
            est.papelera.remove(e)
            est.guardar()
            return dst
    return None


# --------------------------------------------------------------------------- modos
def _rotacion(p, fuente, escaneo, estado, log, stop, progreso):
    destino, cap = p["destino"], int(p["max_bytes"])
    res = dict(copiados=0, borrados=0, omitidos=0, errores=0, bytes=0)
    estado.limpiar_inexistentes()
    nuevos = [(r, t, m) for r, t, m in escaneo if not estado.visto(_clave(r, t, m))]
    nuevos.sort(key=lambda x: x[2], reverse=True)       # los más recientes primero
    log(_('{0} archivos en el origen, {1} nuevos.').format(len(escaneo), len(nuevos)))
    usado = estado.usado()
    seguidos = 0
    for i, (rel, tam, mt) in enumerate(nuevos):
        if stop.is_set():
            break
        if progreso:
            progreso(i, len(nuevos), os.path.basename(rel))
        if tam > cap:
            log(_('Omitido (más grande que el espacio asignado): {0}').format(rel))
            res["omitidos"] += 1
            continue
        while not _hay_espacio(destino, cap, usado, tam):
            viejo = estado.mas_viejo()
            if viejo is None or viejo[1]["mtime"] >= mt:   # nunca borrar algo más nuevo que lo que entra
                break
            k, reg = viejo
            try:
                os.remove(os.path.join(destino, k))
            except OSError as ex:
                log(_('No pude borrar {0}: {1}').format(k, ex))
                break
            _podar_vacias(destino, os.path.join(destino, k))
            estado.quitar(k)
            usado -= reg["tam"]
            res["borrados"] += 1
            log(_('Sin espacio: borrado el más viejo -> {0} ({1})').format(k, fmt_bytes(reg['tam'])))
        if not _hay_espacio(destino, cap, usado, tam):
            res["omitidos"] += 1                          # es más viejo que todo lo guardado
            continue
        destrel = _destrel_rotacion(rel, mt, destino, estado)
        try:
            fuente.copiar(rel, os.path.join(destino, destrel), stop, mt, tam)
        except Detenido:
            break
        except OSError as ex:
            log(_('Error copiando {0}: {1}').format(rel, ex))
            res["errores"] += 1
            seguidos += 1
            if not fuente.disponible():
                log(_('El origen se desconectó. Respaldo interrumpido.'))
                break
            if seguidos >= 5:
                log(_(('Fallaron 5 archivos seguidos: detengo el respaldo para no repetir el mismo '
                        'problema. Revisa el último error de arriba.')))
                res["abortado"] = True
                break
            continue
        seguidos = 0
        estado.agregar(destrel, rel, tam, mt)
        usado += tam
        res["copiados"] += 1
        res["bytes"] += tam
        if res["copiados"] % 20 == 0:
            estado.guardar()
    return res


def _espejo(p, fuente, escaneo, estado, log, stop, progreso, forzar):
    destino, cap = p["destino"], int(p["max_bytes"])
    dias = max(1, int(p.get("dias_papelera", 30)))
    res = dict(copiados=0, actualizados=0, a_papelera=0, purgados=0, omitidos=0,
               errores=0, bytes=0, guardia=0)
    res["purgados"] = _purgar(estado, destino, dias, log)
    estado.limpiar_inexistentes()
    en_origen = {r: (t, m) for r, t, m in escaneo}

    # 1) lo que ya no está en el origen -> papelera (no se borra de inmediato)
    faltan = [k for k, r in estado.archivos.items() if r["orig"] not in en_origen]
    if faltan and not forzar:
        sospechoso = (not en_origen) or (len(estado.archivos) >= 20 and len(faltan) > 0.5 * len(estado.archivos))
        if sospechoso:
            res["guardia"] = len(faltan)
            log(_(('AVISO: {0} archivos parecen borrados del origen (¿lectura incompleta?). No '
                    'toqué nada; confirma para mandarlos a la papelera.')).format(len(faltan)))
            faltan = []
    for k in faltan:
        if _a_papelera(estado, destino, k, _('borrado en el origen')):
            res["a_papelera"] += 1
            log(_('Borrado en el origen -> a la papelera ({0} días): {1}').format(dias, k))

    # 2) nuevos o modificados
    pend = []
    for rel, (tam, mt) in sorted(en_origen.items()):
        reg = estado.archivos.get(rel)
        if reg and reg["tam"] == tam and int(reg["mtime"]) == int(mt):
            continue
        pend.append((rel, tam, mt, reg))
    log(_('{0} archivos en el origen, {1} nuevos o modificados.').format(len(en_origen), len(pend)))
    usado = estado.usado()
    seguidos = 0
    for i, (rel, tam, mt, reg) in enumerate(pend):
        if stop.is_set():
            break
        if progreso:
            progreso(i, len(pend), os.path.basename(rel))
        if not _hay_espacio(destino, cap, usado, tam):
            res["omitidos"] += len(pend) - i
            log(_(('Se alcanzó el espacio asignado (o el disco está lleno). Faltan archivos por '
                    'respaldar; aumenta el espacio o libera la papelera.')))
            break
        try:
            if reg:
                _a_papelera(estado, destino, rel, _('versión anterior'))
            fuente.copiar(rel, os.path.join(destino, rel), stop, mt, tam)
        except Detenido:
            break
        except OSError as ex:
            log(_('Error copiando {0}: {1}').format(rel, ex))
            res["errores"] += 1
            seguidos += 1
            if not fuente.disponible():
                log(_('El origen se desconectó. Respaldo interrumpido.'))
                break
            if seguidos >= 5:
                log(_(('Fallaron 5 archivos seguidos: detengo el respaldo para no repetir el mismo '
                        'problema. Revisa el último error de arriba.')))
                res["abortado"] = True
                break
            continue
        seguidos = 0
        estado.agregar(rel, rel, tam, mt)
        usado += tam
        res["actualizados" if reg else "copiados"] += 1
        res["bytes"] += tam
        if (res["copiados"] + res["actualizados"]) % 20 == 0:
            estado.guardar()
    return res


def ejecutar_perfil(p, log=None, stop=None, progreso=None, forzar=False):
    """Corre un respaldo completo del perfil. Devuelve un dict con el resumen."""
    log = log or Registro()
    stop = stop or threading.Event()
    nombre = p.get("nombre") or p["id"]
    fuente = resolver_fuente(p)
    if not fuente:
        if p["origen"].get("tipo") == "adb" and not buscar_adb():
            return {"ok": False, "motivo": _('falta adb.exe (ponlo junto al programa o elige su ruta)')}
        return {"ok": False, "motivo": _('el origen no está conectado')}
    destino = p.get("destino")
    if not destino:
        return {"ok": False, "motivo": _('falta la carpeta destino')}
    try:
        os.makedirs(destino, exist_ok=True)
    except OSError as ex:
        return {"ok": False, "motivo": _('no puedo usar el destino: {0}').format(ex)}

    nombre_modo = _("Dashcam / CCTV") if p["modo"] == "rotacion" else _("Teléfono / carpetas")
    log(_('[{0}] Iniciando respaldo ({1}) desde {2}').format(nombre, nombre_modo, fuente))
    t0 = time.time()
    if hasattr(fuente, "on_aviso"):
        fuente.on_aviso = lambda msg: log(_('[{0}] Aviso: {1}').format(nombre, msg))
    if progreso and hasattr(fuente, "on_progreso"):
        fuente.on_progreso = lambda n, seg: progreso(
            n, 0, _(('Leyendo la lista de archivos del aparato… {0:,} encontrados · lleva {1}. Con'
                      ' miles de archivos puede tardar varios minutos.')).format(n, fmt_tiempo(seg)))
    estado = Estado(destino, p["id"])
    try:
        try:
            escaneo = fuente.escanear(_parse_exts(p.get("extensiones")))
        except ErrorFuente as ex:
            log(f"[{nombre}] {ex}")
            return {"ok": False, "motivo": str(ex)}
        if p["modo"] == "rotacion":
            res = _rotacion(p, fuente, escaneo, estado, log, stop, progreso)
        else:
            res = _espejo(p, fuente, escaneo, estado, log, stop, progreso, forzar)
    finally:
        if hasattr(fuente, "cerrar"):
            fuente.cerrar()
        try:
            estado.guardar()
        except OSError as ex:
            log(_('[{0}] No pude guardar el índice: {1}').format(nombre, ex))
    res["ok"] = True
    res["detenido"] = stop.is_set()
    res["segundos"] = round(time.time() - t0, 1)
    partes = [f"{_(k)}={v}" for k, v in res.items() if k in
              ("copiados", "actualizados", "borrados", "a_papelera", "purgados", "omitidos", "errores") and v]
    detalle = (" - " + ", ".join(partes)) if partes else _(" - sin cambios")
    if res["detenido"]:
        detalle += _(" (detenido)")
    log(_('[{0}] Terminado en {1} s - {2} copiados{3}').format(nombre, res['segundos'], fmt_bytes(res['bytes']), detalle))
    return res


# --------------------------------------------------------------------------- inicio con Windows
def comando_inicio():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimizado'
    pyw = sys.executable.replace("python.exe", "pythonw.exe")
    return f'"{pyw}" "{os.path.abspath(sys.argv[0])}" --minimizado'


def poner_inicio_windows(activar):
    if os.name != "nt":
        return False
    import winreg
    clave = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
    try:
        if activar:
            winreg.SetValueEx(clave, APP, 0, winreg.REG_SZ, comando_inicio())
        else:
            try:
                winreg.DeleteValue(clave, APP)
            except FileNotFoundError:
                pass
    finally:
        winreg.CloseKey(clave)
    return True
