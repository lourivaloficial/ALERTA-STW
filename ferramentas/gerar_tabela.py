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
ALFA = 105                              # transparencia dos quadros (mais fechada sobre arte de fundo)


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
        d.rounded_rectangle(p(*c), raio * K, fill=QUADRO + (ALFA,), outline=(255, 255, 255, 40), width=2 * K)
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


def fundo_de_arte(caminho):
    """Arte wallpaper como fundo: preenche o quadro todo, escurece e suaviza para as letras ficarem legiveis."""
    from PIL import ImageEnhance, ImageFilter
    a = Image.open(caminho).convert("RGB")
    a = ImageOps.fit(a, (W * K, H * K), Image.LANCZOS, centering=(0.5, 0.35))
    a = a.filter(ImageFilter.GaussianBlur(1 * K))
    a = ImageEnhance.Color(a).enhance(0.9)
    a = Image.blend(a, Image.new("RGB", a.size, marca.AZUL), 0.5)          # veu azul da marca: a arte vira textura
    veu = Image.new("L", (1, H))                       # mais escuro onde ficam a tabela e o rodape
    veu.putdata([int(30 + 80 * min(1, max(0, (y - 400) / 160))) for y in range(H)])
    veu = veu.resize((W * K, H * K))
    return Image.composite(Image.new("RGB", a.size, (2, 14, 52)), a, veu).convert("RGBA")


def gerar(tema=None, arte=None, sem_botao=False, titulo_neutro=False):
    """Sem tema: azul da marca, salvo em arte/tabela.png. Com tema {fundo, quadro}: devolve o PNG nas cores dele.
    Com arte (caminho de um wallpaper): usa a arte de fundo e devolve o PNG."""
    global QUADRO, SOMBRA, ALFA
    ALFA = 190 if arte else (130 if tema else 105)
    if arte:
        QUADRO = SOMBRA = (2, 18, 64)
        im = fundo_de_arte(arte)
        tema = tema or {"quadro": QUADRO}
    elif tema:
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
    if arte:
        vidro(im, [(150, 404, 930, 464)], 30)                  # faixa atras do titulo: a arte de fundo e vistosa
    marcos = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dm = ImageDraw.Draw(marcos)
    extra = (548, 488 + 12 * 68)                           # o 26o quadro: o buraco no canto vira contato
    vidro(im, [(extra[0], extra[1], extra[0] + 492, extra[1] + 60)], 18)
    dm.rounded_rectangle(p(extra[0], extra[1], extra[0] + 492, extra[1] + 60), 18 * K,
                         outline=marca.DESTAQUE + (210,), width=2 * K)
    im.alpha_composite(marcos)
    d = ImageDraw.Draw(im)
    leve(d, extra[0] + 246, extra[1] + 19, "Outro valor? Fale comigo", fonte("Poppins-SemiBold", 23), marca.BRANCO)
    leve(d, extra[0] + 246, extra[1] + 43, "t.me/lorivasvb", fonte("Poppins-Medium", 19), marca.DESTAQUE)
    f = fonte("Poppins-SemiBold", 44)                        # titulo em duas cores, entre duas linhas
    branco, amarelo = ("Tabela de ", "V-Bucks") if titulo_neutro else ("V-Bucks com o ", "melhor preço")
    wb, wa = d.textlength(branco, font=f) / K, d.textlength(amarelo, font=f) / K
    x = 540 - (wb + wa) / 2
    leve(d, x, 434, branco, f, marca.BRANCO, "lm")
    leve(d, x + wb, 434, amarelo, f, marca.DESTAQUE, "lm")
    for x0, x1 in ((60, x - 24), (x + wb + wa + 24, 1020)):
        d.rounded_rectangle(p(x0, 433, x1, 436), 2 * K, fill=marca.DESTAQUE)

    for q, x, y in linhas:
        moeda(im, x + 36, int(y + 30), 22)
        nome = f"{q:,}".replace(",", ".")
        fn, fp = fonte("Poppins-SemiBold", 31), fonte("Poppins-Regular", 17)
        leve(d, x + 70, y + 30, nome, fn, marca.BRANCO, "lm")
        leve(d, x + 70 + d.textlength(nome, font=fn) / K + 10, y + 33, "V-Bucks", fp, (170, 200, 235), "lm")
        leve(d, x + 470, y + 30, reais(q), fonte("Poppins-SemiBold", 31), marca.DESTAQUE, "rm")

    for x in (380, 700):
        d.line(p(x, 1412, x, 1446), fill=marca.DESTAQUE, width=2 * K)
    for x, t in ((220, "PIX"), (540, "Entrega rápida"), (860, "Suporte")):
        leve(d, x, 1429, t, fonte("Poppins-Medium", 27), marca.BRANCO)

    altura = H
    if sem_botao:                                    # o Telegram ja tem o botao de verdade: imagem mais curta
        texto(d, 540, 1500, "Conteúdo de fã, não afiliado à Epic Games", fonte("Poppins-Regular", 17), marca.GELO)
        altura = 1530
        im = im.crop((0, 0, W * K, altura * K))
    else:
        sombra(im, 90, 1500, 990, 1594, 47)
        d = ImageDraw.Draw(im)
        caixa(d, 90, 1500, 990, 1594, 47, marca.DESTAQUE)
        texto(d, 540, 1547, "Garanta já seus V-Bucks!", fonte("Poppins-SemiBold", 42), marca.MARINHO)
        moeda(im, 100, 1520, 40)
        moeda(im, 984, 1578, 46)
        texto(d, 540, 1668, "Conteúdo de fã, não afiliado à Epic Games", fonte("Poppins-Regular", 17), marca.GELO)
    im = im.convert("RGB").resize((W, altura), Image.LANCZOS)
    if not tema:
        im.save(os.path.join(marca.PASTA, "tabela.png"), optimize=True)
        return None
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


if __name__ == "__main__":
    gerar()
