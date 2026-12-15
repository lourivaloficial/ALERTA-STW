# desenhos proprios para o fundo dos quadros, escolhidos pelo nome do material da Epic
import random
from PIL import Image, ImageDraw, ImageFilter
K = 3   # desenha maior e reduz (borda lisa)
def bolha(r):
    im = Image.new("RGBA", (2*r*K+8, 2*r*K+8)); d = ImageDraw.Draw(im); R = r*K; b = [4,4,4+2*R,4+2*R]
    d.ellipse(b, fill=(255,255,255,28), outline=(255,255,255,150), width=max(2,R//9))
    i = R*0.28; bb = [4+i,4+i,4+2*R-i,4+2*R-i]
    d.arc(bb, 190, 260, fill=(255,255,255,235), width=max(2,R//5)); d.arc(bb, 15, 75, fill=(255,255,255,150), width=max(2,R//7))
    return im
def rosquinha(r):
    im = Image.new("RGBA", (2*r*K+8, 2*r*K+8)); d = ImageDraw.Draw(im); R = r*K; c = 4+R
    d.ellipse([4,4,4+2*R,4+2*R], fill=(226,170,104,255))
    d.ellipse([c-R*0.87,c-R*0.87,c+R*0.87,c+R*0.87], fill=(250,178,214,255))
    for _ in range(22):
        a, q = random.uniform(0,6.28), random.uniform(0.47,0.74)
        import math
        x, y = c+math.cos(a)*R*q, c+math.sin(a)*R*q; t = random.uniform(0,3.14); L = R*0.09
        d.line([(x-math.cos(t)*L,y-math.sin(t)*L),(x+math.cos(t)*L,y+math.sin(t)*L)], fill=random.choice([(255,255,255),(255,220,60),(90,200,240),(150,110,230)]), width=max(2,R//13))
    d.ellipse([c-R*0.3,c-R*0.3,c+R*0.3,c+R*0.3], fill=(0,0,0,0))
    return im
def cola(c, im, x, y, op=1.0):
    im = im.resize((max(1,im.width//K), max(1,im.height//K)), Image.LANCZOS)
    if op < 1: im.putalpha(im.getchannel("A").point(lambda v:int(v*op)))
    cam = Image.new("RGBA", c.size); cam.paste(im, (int(x-im.width/2), int(y-im.height/2))); c.alpha_composite(cam)
def padrao(c, material, semente):
    random.seed(semente); w, h = c.size; m = (material or "").lower(); area = w*h/60000
    if "bikini" in m:
        for _ in range(int(3*area)+3):
            r = random.choice([9,11,14,19,26]); cola(c, bolha(r), random.uniform(0,w), random.uniform(0,h*0.78), 0.8)
    elif "donut" in m:
        for _ in range(int(2.2*area)+2):
            r = random.choice([20,26,34]); im = rosquinha(r).rotate(random.uniform(0,360), resample=Image.BICUBIC)
            cola(c, im, random.uniform(0,w), random.uniform(0,h*0.75), 0.45)
    elif "snow" in m:
        d = Image.new("RGBA",(w,h)); g = ImageDraw.Draw(d)
        for _ in range(int(45*area)+20):
            x, y, r = random.uniform(0,w), random.uniform(0,h*0.8), random.choice([1,1,1,2,2,3])
            g.ellipse([x-r,y-r,x+r,y+r], fill=(255,225,130,random.randint(110,230)))
        c.alpha_composite(d.filter(ImageFilter.GaussianBlur(0.6)))
