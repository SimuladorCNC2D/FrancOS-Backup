# Genera FrancOS_Backup.ico / .png con el estilo de los iconos de FrancOS.
# Requiere:  py -m pip install pillow
import math
from PIL import Image, ImageDraw

S = 1024
def gradiente(c1, c2):
    g = Image.new("RGB", (S, S))
    px = g.load()
    for y in range(S):
        for x in range(S):
            t = (x + y) / (2 * (S - 1))
            px[x, y] = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
    return g

img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=230, fill=255)
img.paste(gradiente((0x0f, 0x76, 0x6e), (0x2d, 0xd4, 0xbf)), (0, 0), mask)
d = ImageDraw.Draw(img)

# cuerpo oscuro (como la calculadora de FrancOS) + conector USB mint
d.rounded_rectangle([262, 150, 762, 874], radius=70, fill="#0f172a")
d.rounded_rectangle([352, 220, 672, 360], radius=34, fill="#5eead4")

# flecha circular de respaldo
cx, cy, r, w = 512, 640, 118, 46
a0, a1 = 35, 305
d.arc([cx - r, cy - r, cx + r, cy + r], start=a0, end=a1, fill="#e2e8f0", width=w)
th = math.radians(a1)
ex, ey = cx + r * math.cos(th), cy + r * math.sin(th)
tx, ty = -math.sin(th), math.cos(th)          # tangente (sentido horario en pantalla)
nx, ny = math.cos(th), math.sin(th)           # normal
L, W = 78, 74
d.polygon([(ex + tx * L, ey + ty * L), (ex + nx * W, ey + ny * W), (ex - nx * W, ey - ny * W)], fill="#e2e8f0")
# puntas redondeadas del arco
for ang in (a0,):
    t = math.radians(ang); d.ellipse([cx + r*math.cos(t) - w/2, cy + r*math.sin(t) - w/2,
                                      cx + r*math.cos(t) + w/2, cy + r*math.sin(t) + w/2], fill="#e2e8f0")

img.resize((512, 512), Image.LANCZOS).save("FrancOS_Backup.png")
img.save("FrancOS_Backup.ico", format="ICO", sizes=[(256,256),(128,128),(64,64),(48,48),(32,32),(16,16)])
print("Listo: FrancOS_Backup.ico y FrancOS_Backup.png")
