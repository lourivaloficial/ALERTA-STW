"""Gera a logo Lorivas em alta resolucao (mesmo desenho aprovado em 12/12/2026).

Uso:  python ferramentas/logo_nova/gerar_logo.py
Cria arte/logo.png (usada pelos robos), ferramentas/logo_nova/logo_branca.png e logo_nova/foto_do_grupo.jpg.
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont, ImageOps

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.join(os.path.dirname(os.path.dirname(AQUI)), "arte")
FONTE = os.path.join(AQUI, "LuckiestGuy-Regular.ttf")
K = 4                       # o desenho original tem 1000 px; aqui sai 4 vezes maior
N = 1000 * K
BRANCO = (255, 255, 255, 255)

MOLDURA = [(60, 330), (235, 322), (233, 362), (112, 372), (150, 660), (850, 690), (895, 345),
           (765, 338), (764, 294), (955, 305), (895, 755), (105, 715)]


def desenhar():
    mascara = Image.new("L", (N * 2, N * 2))
    ImageDraw.Draw(mascara).polygon([(x * K * 2, y * K * 2) for x, y in MOLDURA], fill=255)
    logo = Image.new("RGBA", (N, N), BRANCO)
    logo.putalpha(mascara.resize((N, N), Image.LANCZOS))
    d = ImageDraw.Draw(logo)
    # "FORTNITE BR" na abertura da moldura
    f = ImageFont.truetype(FONTE, 62 * K)
    larguras = [d.textlength(c, font=f) for c in "FORTNITE BR"]
    x = 500 * K - (sum(larguras) + 8 * K * 10) / 2
    for c, w in zip("FORTNITE BR", larguras):
        d.text((x, 318 * K), c, font=f, fill=BRANCO, anchor="lm")
        x += w + 8 * K
    # "LORIVAS"
    g = ImageFont.truetype(FONTE, 400 * K)
    x0, y0, x1, y1 = g.getbbox("LORIVAS")
    nome = Image.new("RGBA", (x1 - x0, y1 - y0), (255, 255, 255, 0))
    ImageDraw.Draw(nome).text((-x0, -y0), "LORIVAS", font=g, fill=BRANCO)
    nome = nome.resize((650 * K, 250 * K), Image.LANCZOS)
    logo.alpha_composite(nome, (505 * K - nome.width // 2, 525 * K - nome.height // 2))
    branco = Image.new("RGBA", logo.size, BRANCO)          # tudo branco puro, sem borda cinza
    branco.putalpha(logo.getchannel("A"))
    return branco.crop(branco.getbbox())


def main():
    logo = desenhar()
    logo.save(os.path.join(AQUI, "logo_branca.png"), optimize=True)
    ImageOps.contain(logo, (1800, 1800), Image.LANCZOS).save(os.path.join(RAIZ, "logo.png"), optimize=True)
    g = Image.radial_gradient("L").resize((2048, 2048), Image.BICUBIC)
    foto = ImageOps.colorize(g, (0, 178, 250), (0, 62, 216)).convert("RGBA")
    menor = ImageOps.contain(logo, (1638, 1638), Image.LANCZOS)
    foto.alpha_composite(menor, ((2048 - menor.width) // 2, (2048 - menor.height) // 2))
    foto.convert("RGB").save(os.path.join(AQUI, "foto_do_grupo.jpg"), quality=96, subsampling=0)
    print("logo:", logo.size)


if __name__ == "__main__":
    sys.exit(main())
