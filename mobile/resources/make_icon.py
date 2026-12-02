# App icon: "COR" in front of level scales of justice (leveling the playing field).
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
NAVY, GOLD, GOLD_D, CREAM = (31, 47, 79), (176, 141, 60), (120, 95, 40), (246, 241, 230)
S = 1024
def icon(size=S, out="icon.png"):
    k = 4; W = size * k
    im = Image.new("RGB", (W, W), NAVY)
    d = ImageDraw.Draw(im)
    def L(*p, w, c=GOLD): d.line([(x * W, y * W) for x, y in p], fill=c, width=int(w * W), joint="curve")
    # column and base
    d.rectangle([0.485 * W, 0.20 * W, 0.515 * W, 0.80 * W], fill=GOLD)
    d.polygon([(0.36 * W, 0.86 * W), (0.64 * W, 0.86 * W), (0.58 * W, 0.80 * W), (0.42 * W, 0.80 * W)], fill=GOLD)
    d.ellipse([0.47 * W, 0.15 * W, 0.53 * W, 0.21 * W], fill=GOLD)                       # finial
    # level beam
    d.rounded_rectangle([0.14 * W, 0.215 * W, 0.86 * W, 0.24 * W], radius=0.012 * W, fill=GOLD)
    for cx in (0.19, 0.81):
        d.ellipse([(cx - 0.018) * W, 0.21 * W, (cx + 0.018) * W, 0.246 * W], fill=GOLD)
        L((cx, 0.235), (cx - 0.11, 0.53), w=0.006)                                        # chains
        L((cx, 0.235), (cx + 0.11, 0.53), w=0.006)
        d.chord([(cx - 0.15) * W, 0.45 * W, (cx + 0.15) * W, 0.60 * W], 0, 180, fill=GOLD)  # pans, level
        d.line([((cx - 0.15) * W, 0.525 * W), ((cx + 0.15) * W, 0.525 * W)], fill=GOLD_D, width=int(0.006 * W))
    # dim the scales so the letters lead
    veil = Image.new("RGB", (W, W), NAVY)
    im = Image.blend(im, veil, 0.38)
    # COR, with a soft shadow for legibility
    f = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf", int(0.36 * W))
    shadow = Image.new("L", (W, W), 0)
    sd = ImageDraw.Draw(shadow)
    tw = sd.textlength("COR", font=f)
    box = sd.textbbox((0, 0), "COR", font=f)
    x, y = (W - tw) / 2 - box[0], 0.47 * W - (box[3] - box[1]) / 2 - box[1]
    sd.text((x, y), "COR", font=f, fill=255, stroke_width=int(0.02 * W), stroke_fill=255)
    shadow = shadow.filter(ImageFilter.GaussianBlur(0.02 * W))
    im.paste(Image.new("RGB", (W, W), (14, 22, 40)), (0, 0), shadow)
    ImageDraw.Draw(im).text((x, y), "COR", font=f, fill=CREAM, stroke_width=int(0.006 * W), stroke_fill=GOLD)
    im.resize((size, size), Image.LANCZOS).save(out)
if __name__ == "__main__":
    icon(1024, sys.argv[1] if len(sys.argv) > 1 else "icon.png")
