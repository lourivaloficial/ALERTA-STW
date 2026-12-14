"""Gera a tabela.png (precos de V-Bucks). Mude os precos aqui e rode:  python ferramentas/gerar_tabela.py
Somente para o Telegram: nunca publicar em outra rede.
"""
import os
from PIL import Image, ImageDraw, ImageFont
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "robos"))
import marca

K = 2                                   # desenha em dobro e reduz (bordas lisas)
W, H = 1080, 1700
QUANTIDADES = [200, 300, 400, 500, 600, 800, 900, 1000, 1200, 1500, 1600, 2000, 2100,
               2200, 2400, 2600, 2800, 3000, 3500, 4000, 5000, 5500, 6000, 7500, 10000]
CENTAVOS_POR_VBUCK = 2.3                # 1.000 V-Bucks = R$ 23,00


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


def moeda(im, x, y, r):
    """Moeda oficial do V-Bucks (vbuck.png), a mesma dos alertas. (x, y) = centro, r = raio."""
    icone = Image.open(os.path.join(marca.PASTA, "vbuck.png")).convert("RGBA")
    icone = icone.crop(icone.getbbox()).resize((2 * r * K, 2 * r * K), Image.LANCZOS)
    im.alpha_composite(icone, ((x - r) * K, int((y - r) * K)))


def reais(q):
    v = round(q * CENTAVOS_POR_VBUCK) / 100
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def gerar():
    im = marca.fundo(W * K, H * K)
    d = ImageDraw.Draw(im)
    logo = marca.logo(690 * K, 340 * K)
    marca.sombra_de(im, logo, 40 * K, 30 * K, desfoque=12 * K, desce=10 * K)
    im.alpha_composite(logo, (40 * K, 30 * K))
    loribo = marca.mascote("loja", 350 * K, 378 * K)                 # feito em mascote.py
    marca.sombra_de(im, loribo, 892 * K - loribo.width // 2, 18 * K, desfoque=12 * K, desce=10 * K)
    im.alpha_composite(loribo, (892 * K - loribo.width // 2, 18 * K))
    for x0, y0, x1, y1, r in ((40, 398, 1040, 470, 24), (38, 492, 1042, 1374, 34), (60, 1402, 1020, 1476, 37),
                              (60, 1502, 1020, 1606, 30)):
        sombra(im, x0, y0, x1, y1, r)
    d = ImageDraw.Draw(im)
    caixa(d, 40, 398, 1040, 470, 24, marca.DESTAQUE, marca.MARINHO, 4)
    texto(d, 540, 434, "V-BUCKS COM O MELHOR PREÇO", anton(46), marca.MARINHO)

    caixa(d, 38, 492, 1042, 1374, 34, marca.CARTAO, marca.DESTAQUE, 5)
    for i, q in enumerate(QUANTIDADES):
        col, lin = divmod(i, 13)
        x, y = 60 + col * 490, 512 + lin * 65.5
        caixa(d, x, y, x + 470, y + 57, 18, marca.CARTAO_CLARO)
        moeda(im, x + 33, int(y + 29), 23)
        nome = f"{q:,}".replace(",", ".") + ("+" if q == 10000 else "")
        fn, fp = fonte("Poppins-SemiBold", 28), fonte("Poppins-Medium", 17)
        texto(d, x + 66, y + 29, nome, fn, ancora="lm")
        texto(d, x + 66 + d.textlength(nome, font=fn) / K + 10, y + 32, "V-Bucks", fp, marca.GELO, "lm")
        preco = reais(q)
        larg = d.textlength(preco, font=anton(32)) / K + 28
        caixa(d, x + 458 - larg, y + 8, x + 458, y + 49, 14, marca.DESTAQUE)
        texto(d, x + 458 - larg / 2, y + 29, preco, anton(32), marca.MARINHO)

    caixa(d, 60, 1402, 1020, 1476, 37, marca.CARTAO, marca.DESTAQUE, 4)
    for x in (380, 700):
        d.line(p(x, 1416, x, 1462), fill=marca.DESTAQUE, width=3 * K)
    for x, t in ((220, "PIX"), (540, "ENTREGA RÁPIDA"), (860, "SUPORTE")):
        texto(d, x, 1439, t, fonte("Poppins-SemiBold", 27))

    caixa(d, 60, 1502, 1020, 1606, 30, marca.DESTAQUE, marca.MARINHO, 6)
    texto(d, 540, 1554, "GARANTA JÁ SEUS V-BUCKS!", anton(58), marca.MARINHO)
    moeda(im, 56, 1520, 44)
    moeda(im, 1022, 1590, 50)
    texto(d, 540, 1672, "Conteúdo de fã, não afiliado à Epic Games", fonte("Poppins-Medium", 16), marca.GELO)
    im.convert("RGB").resize((W, H), Image.LANCZOS).save(os.path.join(marca.PASTA, "tabela.png"), optimize=True)


if __name__ == "__main__":
    gerar()
