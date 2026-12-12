"""Gera a tabela.png (precos de V-Bucks). Mude os precos aqui e rode:  python gerar_tabela.py
Somente para o Telegram: nunca publicar em outra rede.
"""
import os
from PIL import Image, ImageDraw, ImageFont
import marca

K = 2                                   # desenha em dobro e reduz (bordas lisas)
W, H = 1080, 1700
QUANTIDADES = [200, 300, 400, 500, 600, 800, 900, 1000, 1200, 1500, 1600, 2000, 2100,
               2200, 2400, 2600, 2800, 3000, 3500, 4000, 5000, 5500, 6000, 7500, 10000]
CENTAVOS_POR_VBUCK = 2.3                # 1.000 V-Bucks = R$ 23,00
AZUL_MOEDA = (0, 150, 255)


def fonte(nome, tam):
    return ImageFont.truetype(os.path.join(marca.PASTA, nome + ".ttf"), tam * K)


def anton(tam):
    return fonte("Anton-Regular", tam)


def p(*v):
    return [x * K for x in v]


def caixa(d, x0, y0, x1, y1, raio, cor, borda=None, esp=0):
    d.rounded_rectangle(p(x0, y0, x1, y1), raio * K, fill=cor, outline=borda, width=esp * K)


def texto(d, x, y, t, f, cor=marca.BRANCO, ancora="mm", contorno=0):
    d.text((x * K, y * K), t, font=f, fill=cor, anchor=ancora, stroke_width=contorno * K, stroke_fill=marca.MARINHO)


def moeda(d, x, y, r):
    d.ellipse(p(x - r, y - r, x + r, y + r), fill=AZUL_MOEDA, outline=marca.BRANCO, width=max(2, r // 8) * K)
    d.ellipse(p(x - r * 0.76, y - r * 0.76, x + r * 0.76, y + r * 0.76), outline=(150, 220, 255), width=max(1, r // 16) * K)
    texto(d, x, y, "V", anton(int(r * 1.15)))


def robo(d, cx, topo):
    """Mascote: robo segurando a moeda."""
    y = topo
    raio = [(8, 0), (-18, 34), (-2, 34), (-12, 62), (20, 24), (4, 24), (18, 0)]
    d.polygon([((cx + a) * K, (y + b) * K) for a, b in raio], fill=marca.BRANCO)
    d.line(p(cx, y + 56, cx, y + 80), fill=marca.BRANCO, width=8 * K)
    for lado in (-1, 1):                                   # pes e orelhas
        caixa(d, cx + lado * 30 - 20, y + 335, cx + lado * 30 + 20, y + 372, 10, marca.BRANCO, marca.MARINHO, 4)
        d.ellipse(p(cx + lado * 96 - 20, y + 118, cx + lado * 96 + 20, y + 158), fill=marca.BRANCO,
                  outline=marca.MARINHO, width=5 * K)
    caixa(d, cx - 80, y + 196, cx + 80, y + 346, 40, marca.GELO, marca.MARINHO, 6)
    caixa(d, cx - 94, y + 74, cx + 94, y + 204, 44, marca.BRANCO, marca.MARINHO, 6)
    caixa(d, cx - 68, y + 100, cx + 68, y + 180, 28, marca.MARINHO)
    for lado in (-1, 1):
        d.ellipse(p(cx + lado * 32 - 17, y + 116, cx + lado * 32 + 17, y + 150), fill=marca.CIANO)
        d.ellipse(p(cx + lado * 32 - 3, y + 121, cx + lado * 32 + 9, y + 133), fill=marca.BRANCO)
    d.arc(p(cx - 26, y + 140, cx + 26, y + 170), 25, 155, fill=marca.CIANO, width=5 * K)
    moeda(d, cx, y + 268, 68)
    for lado in (-1, 1):
        d.ellipse(p(cx + lado * 76 - 22, y + 260, cx + lado * 76 + 22, y + 304), fill=marca.BRANCO,
                  outline=marca.MARINHO, width=5 * K)


def reais(q):
    v = round(q * CENTAVOS_POR_VBUCK) / 100
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def gerar():
    im = marca.fundo(W * K, H * K)
    d = ImageDraw.Draw(im)
    logo = marca.logo(690 * K, 340 * K)
    im.alpha_composite(logo, (40 * K, 30 * K))
    d = ImageDraw.Draw(im)
    robo(d, 902, 40)
    caixa(d, 40, 398, 1040, 470, 24, marca.BRANCO, marca.MARINHO, 4)
    texto(d, 540, 434, "V-BUCKS COM O MELHOR PREÇO", anton(46), marca.MARINHO)

    caixa(d, 38, 492, 1042, 1374, 34, marca.CARTAO, marca.BRANCO, 5)
    for i, q in enumerate(QUANTIDADES):
        col, lin = divmod(i, 13)
        x, y = 60 + col * 490, 512 + lin * 65.5
        caixa(d, x, y, x + 470, y + 57, 18, marca.CARTAO_CLARO)
        moeda(d, x + 33, y + 29, 20)
        nome = f"{q:,}".replace(",", ".") + ("+" if q == 10000 else "")
        fn, fp = fonte("Poppins-SemiBold", 28), fonte("Poppins-Medium", 17)
        texto(d, x + 66, y + 29, nome, fn, ancora="lm")
        texto(d, x + 66 + d.textlength(nome, font=fn) / K + 10, y + 32, "V-Bucks", fp, marca.GELO, "lm")
        preco = reais(q)
        larg = d.textlength(preco, font=anton(32)) / K + 28
        caixa(d, x + 458 - larg, y + 8, x + 458, y + 49, 14, marca.BRANCO)
        texto(d, x + 458 - larg / 2, y + 29, preco, anton(32), marca.MARINHO)

    caixa(d, 60, 1402, 1020, 1476, 37, marca.CARTAO, marca.BRANCO, 4)
    for x in (380, 700):
        d.line(p(x, 1416, x, 1462), fill=marca.BRANCO, width=3 * K)
    for x, t in ((220, "PIX"), (540, "ENTREGA RÁPIDA"), (860, "SUPORTE")):
        texto(d, x, 1439, t, fonte("Poppins-SemiBold", 27))

    caixa(d, 60, 1502, 1020, 1606, 30, marca.BRANCO, marca.MARINHO, 6)
    texto(d, 540, 1554, "GARANTA JÁ SEUS V-BUCKS!", anton(58), marca.MARINHO)
    moeda(d, 50, 1520, 32)
    moeda(d, 1032, 1590, 38)
    texto(d, 540, 1672, "Conteúdo de fã, não afiliado à Epic Games", fonte("Poppins-Medium", 16), marca.GELO)
    im.convert("RGB").resize((W, H), Image.LANCZOS).save(os.path.join(marca.PASTA, "tabela.png"), optimize=True)


if __name__ == "__main__":
    gerar()
