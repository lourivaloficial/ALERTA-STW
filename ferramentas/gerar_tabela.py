"""Gera a tabela.png (precos de V-Bucks). Mude os precos aqui e rode:  python ferramentas/gerar_tabela.py
Somente para o Telegram: nunca publicar em outra rede.
"""
import io
import os
from PIL import Image, ImageDraw, ImageFont, ImageOps
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "robos"))
import marca

K = 2                                   # desenha em dobro e reduz (bordas lisas)
W, H = 1080, 1700
QUANTIDADES = [200, 300, 400, 500, 600, 800, 900, 1000, 1200, 1500, 1600, 2000, 2100,
               2200, 2400, 2600, 2800, 3000, 3500, 4000, 5000, 5500, 6000, 7500, 10000]
CENTAVOS_POR_VBUCK = 2.3                # 1.000 V-Bucks = R$ 23,00
QUADRO, SOMBRA = (0, 30, 120), (0, 30, 95)     # mudam com o tema do heroi do dia


def fonte(nome, tam):
    return ImageFont.truetype(os.path.join(marca.PASTA, nome + ".ttf"), tam * K)


def anton(tam):
    return fonte("Anton-Regular", tam)


def p(*v):
    return [x * K for x in v]


def caixa(d, x0, y0, x1, y1, raio, cor, borda=None, esp=0):
    d.rounded_rectangle(p(x0, y0, x1, y1), raio * K, fill=cor, outline=borda, width=esp * K)


def sombra(im, x0, y0, x1, y1, raio):
    marca.sombra_quadros(im, [(x0 * K, y0 * K, (x1 - x0) * K, (y1 - y0) * K)], raio * K, 9 * K, 11 * K)


def texto(d, x, y, t, f, cor=marca.BRANCO, ancora="mm", contorno=0):
    d.text((x * K, y * K), t, font=f, fill=cor, anchor=ancora, stroke_width=contorno * K, stroke_fill=marca.MARINHO)


def vidro(im, caixas, raio):
    """Quadros escuros suaves, meio transparentes, como nos alertas."""
    camada = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    for c in caixas:
        d.rounded_rectangle(p(*c), raio * K, fill=QUADRO + (105,), outline=(255, 255, 255, 40), width=2 * K)
    im.alpha_composite(camada)


def leve(d, x, y, t, f, cor, ancora="mm"):
    """Texto com sombra curta, sem contorno."""
    texto(d, x, y + 2, t, f, SOMBRA, ancora)
    texto(d, x, y, t, f, cor, ancora)


def moeda(im, x, y, r):
    """Moeda oficial do V-Bucks (vbuck.png), a mesma dos alertas. (x, y) = centro, r = raio."""
    icone = Image.open(os.path.join(marca.PASTA, "vbuck.png")).convert("RGBA")
    icone = icone.crop(icone.getbbox()).resize((2 * r * K, 2 * r * K), Image.LANCZOS)
    im.alpha_composite(icone, ((x - r) * K, int((y - r) * K)))


def reais(q):
    v = round(q * CENTAVOS_POR_VBUCK) / 100
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def gerar(tema=None):
    """Sem tema: azul da marca, salvo em arte/tabela.png. Com tema {fundo, quadro}: devolve o PNG nas cores dele."""
    global QUADRO, SOMBRA
    if tema:
        QUADRO = SOMBRA = tema["quadro"]
        g = Image.radial_gradient("L").resize((W * K, H * K), Image.BICUBIC)
        im = ImageOps.colorize(g, *tema["fundo"]).convert("RGBA")
    else:
        QUADRO, SOMBRA = (0, 30, 120), (0, 30, 95)
        im = marca.fundo(W * K, H * K)
    d = ImageDraw.Draw(im)
    logo = marca.logo(690 * K, 340 * K)
    marca.sombra_de(im, logo, 40 * K, 30 * K, desfoque=12 * K, desce=10 * K)
    im.alpha_composite(logo, (40 * K, 30 * K))
    loribo = marca.mascote("loja", 350 * K, 378 * K)                 # feito em mascote.py
    marca.sombra_de(im, loribo, 892 * K - loribo.width // 2, 18 * K, desfoque=12 * K, desce=10 * K)
    im.alpha_composite(loribo, (892 * K - loribo.width // 2, 18 * K))
    # mesmo estilo dos alertas: quadros escuros suaves, letras leves, sem bordas grossas
    linhas = []
    for i, q in enumerate(QUANTIDADES):
        col, lin = divmod(i, 13)
        linhas.append((q, 40 + col * 508, 488 + lin * 68))
    vidro(im, [(x, y, x + 492, y + 60) for _, x, y in linhas], 18)
    vidro(im, [(60, 1394, 1020, 1464)], 35)
    d = ImageDraw.Draw(im)
    f = fonte("Poppins-SemiBold", 44)                        # titulo em duas cores, entre duas linhas
    branco, amarelo = "V-Bucks com o ", "melhor preço"
    wb, wa = d.textlength(branco, font=f) / K, d.textlength(amarelo, font=f) / K
    x = 540 - (wb + wa) / 2
    leve(d, x, 434, branco, f, marca.BRANCO, "lm")
    leve(d, x + wb, 434, amarelo, f, marca.DESTAQUE, "lm")
    for x0, x1 in ((60, x - 24), (x + wb + wa + 24, 1020)):
        d.rounded_rectangle(p(x0, 433, x1, 436), 2 * K, fill=marca.DESTAQUE)

    for q, x, y in linhas:
        moeda(im, x + 36, int(y + 30), 22)
        nome = f"{q:,}".replace(",", ".")
        fn, fp = fonte("Poppins-SemiBold", 28), fonte("Poppins-Regular", 18)
        leve(d, x + 70, y + 30, nome, fn, marca.BRANCO, "lm")
        leve(d, x + 70 + d.textlength(nome, font=fn) / K + 10, y + 33, "V-Bucks", fp, (150, 225, 255), "lm")
        leve(d, x + 470, y + 30, reais(q), fonte("Poppins-SemiBold", 29), marca.DESTAQUE, "rm")

    for x in (380, 700):
        d.line(p(x, 1412, x, 1446), fill=marca.DESTAQUE, width=2 * K)
    for x, t in ((220, "PIX"), (540, "Entrega rápida"), (860, "Suporte")):
        leve(d, x, 1429, t, fonte("Poppins-Medium", 27), marca.BRANCO)

    sombra(im, 90, 1500, 990, 1594, 47)
    d = ImageDraw.Draw(im)
    caixa(d, 90, 1500, 990, 1594, 47, marca.DESTAQUE)
    texto(d, 540, 1547, "Garanta já seus V-Bucks!", fonte("Poppins-SemiBold", 42), marca.MARINHO)
    moeda(im, 100, 1520, 40)
    moeda(im, 984, 1578, 46)
    texto(d, 540, 1668, "Conteúdo de fã, não afiliado à Epic Games", fonte("Poppins-Regular", 17), marca.GELO)
    im = im.convert("RGB").resize((W, H), Image.LANCZOS)
    if not tema:
        im.save(os.path.join(marca.PASTA, "tabela.png"), optimize=True)
        return None
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


if __name__ == "__main__":
    gerar()
