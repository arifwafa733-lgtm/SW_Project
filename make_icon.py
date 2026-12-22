"""Creates logo.ico (gold badge with a T) for the .exe file."""
from PIL import Image, ImageDraw

S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
# gold gradient badge
for y in range(S):
    k = y / S
    c = (int(227 - 58 * k), int(201 - 71 * k), int(143 - 79 * k), 255)
    d.line([(0, y), (S, y)], fill=c)
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=S // 4, fill=255)
img.putalpha(mask)
d = ImageDraw.Draw(img)
k = S / 64
ink = (21, 19, 15, 255)
# top arc, stem and inner arc of the T
d.arc([10 * k, 10 * k, 54 * k, 46 * k], 200, 340, fill=ink, width=int(5 * k))
d.polygon([(28.5 * k, 21 * k), (35.5 * k, 21 * k), (35.5 * k, 46 * k), (32 * k, 52 * k), (28.5 * k, 46 * k)], fill=ink)
d.arc([17 * k, 20 * k, 47 * k, 40 * k], 205, 335, fill=ink, width=int(3 * k))
img.save("logo.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
print("logo.ico created")
