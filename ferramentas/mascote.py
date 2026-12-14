"""Loribo, o axolote mascote do grupo (um bichinho, nao um robo; desenho proprio). Um uniforme para cada tipo de aviso.

Uso:  python ferramentas/mascote.py     (recria as imagens da pasta mascotes/)
Os robos so usam os PNG prontos, por marca.mascote(nome, largura, altura).
"""
import os
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "robos"))
import marca

K = 3
P = PRETO = (20, 18, 34)
B = BRANCO = (255, 255, 255)
PAPEL, CINZA = (246, 241, 228), (130, 124, 112)
ANTON = os.path.join(marca.PASTA, "Anton-Regular.ttf")


def suave(pts, n=24):
    """Curva lisa fechada passando pelos pontos. Ponto com 3o valor 'v' = canto vivo."""
    out, total = [], len(pts)
    for i in range(total):
        p1, p2 = pts[i], pts[(i + 1) % total]
        p0 = p1 if len(p1) > 2 else pts[i - 1]
        p3 = p2 if len(p2) > 2 else pts[(i + 2) % total]
        for s in range(n):
            t = s / n
            out.append(tuple(0.5 * (2 * p1[j] + (p2[j] - p0[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                    + (3 * p1[j] - p0[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in (0, 1)))
    return out


class Des:
    """Desenho chapado: cor lisa, uma sombra dura e contorno grosso. Sem degrade e sem brilho."""

    def __init__(self):
        self.im = Image.new("RGBA", (600 * K, 660 * K))

    def _cola(self, cor, m):
        c = Image.new("RGBA", m.size, cor + (255,))
        c.putalpha(m)
        self.im.alpha_composite(c)

    def peca(self, pintar, cor, sombra=None, linha=9, desl=(20, 14)):
        m = Image.new("L", self.im.size)
        pintar(ImageDraw.Draw(m))
        if linha:
            fora = m.filter(ImageFilter.GaussianBlur(linha * K * 0.55)).point(lambda v: 255 if v > 9 else 0)
            self._cola(PRETO, fora.filter(ImageFilter.GaussianBlur(K * 0.7)))
        self._cola(cor, m)
        if sombra:
            d = Image.new("L", m.size)
            d.paste(m, (-desl[0] * K, -desl[1] * K))
            self._cola(sombra, ImageChops.subtract(m, d))

    def poli(self, pts, cor, **kw):
        self.peca(lambda d: d.polygon([(x * K, y * K) for x, y in pts], fill=255), cor, **kw)

    def forma(self, pts, cor, **kw):
        self.poli(suave(pts), cor, **kw)

    def oval(self, x, y, rx, ry, cor, **kw):
        self.peca(lambda d: d.ellipse([(x - rx) * K, (y - ry) * K, (x + rx) * K, (y + ry) * K], fill=255), cor, **kw)

    def caixa(self, x0, y0, x1, y1, r, cor, **kw):
        self.peca(lambda d: d.rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], r * K, fill=255), cor, **kw)

    def traco(self, pts, larg=9, cor=PRETO):
        d = ImageDraw.Draw(self.im)
        p = [(x * K, y * K) for x, y in pts]
        d.line(p, fill=cor, width=larg * K, joint="curve")
        for x, y in (p[0], p[-1]):
            r = larg * K / 2
            d.ellipse([x - r, y - r, x + r, y + r], fill=cor)

    def braco(self, pts, cor):
        self.traco(pts, 36, PRETO)
        self.traco(pts, 20, cor)

    def texto(self, x, y, t, tam, cor=PRETO):
        ImageDraw.Draw(self.im).text((x * K, y * K), t, font=ImageFont.truetype(ANTON, tam * K), fill=cor, anchor="mm")

    def rosto(self, y, cx=300, lente=(255, 255, 255), olhar=8):
        """Oculos redondos de nerd, olhos pequenos, uma sobrancelha levantada."""
        for lado in (-1, 1):
            x = cx + lado * 66
            self.oval(x, y, 52, 52, lente, linha=12)
            self.oval(x + olhar, y + 6, 13, 16, PRETO, linha=0)
            self.oval(x + olhar - 4, y, 4, 4, BRANCO, linha=0)
            self.traco([(cx + lado * 114, y - 8), (cx + lado * 142, y - 22)], 11)
        self.traco([(cx - 16, y - 6), (cx, y - 16), (cx + 16, y - 6)], 11)
        self.traco([(cx - 106, y - 72), (cx - 34, y - 66)], 14)
        self.traco([(cx + 30, y - 76), (cx + 70, y - 98), (cx + 104, y - 84)], 14)

    def boca(self, y, cx=300):
        self.traco([(cx - 32, y), (cx - 4, y + 12), (cx + 40, y - 8)], 10)

    def pronto(self):
        return self.im.resize((1200, 1320), Image.LANCZOS)


def olhos(b, y, dist=64, r=20, cx=300):
    for lado in (-1, 1):
        x = cx + lado * dist
        b.oval(x, y, r, r * 1.2, P, linha=0)
        b.oval(x - r * 0.3, y - r * 0.45, r * 0.34, r * 0.34, B, linha=0)


def oculos(b, y, aro, tipo="redondo", dist=66, cx=300):
    for lado in (-1, 1):
        x = cx + lado * dist
        if tipo == "redondo":
            b.oval(x, y, 60, 60, aro)
            b.oval(x, y, 43, 43, B, linha=5)
        else:
            b.caixa(x - 62, y - 50, x + 62, y + 50, 22, aro)
            b.caixa(x - 46, y - 34, x + 46, y + 34, 12, B, linha=5)
    b.traco([(cx - 16, y - 8), (cx, y - 16), (cx + 16, y - 8)], 16, P)
    olhos(b, y + 4, dist, 20, cx)


def sorriso(b, y, cx=300, aberto=False):
    if aberto:
        b.forma([(cx - 34, y, "v"), (cx, y + 8), (cx + 34, y, "v"), (cx + 18, y + 30), (cx, y + 36), (cx - 18, y + 30)],
                (110, 34, 48), linha=7)
    else:
        b.traco([(cx - 28, y), (cx - 10, y + 13), (cx + 10, y + 13), (cx + 28, y)], 10)


def jornal(b, x0, y0, w, h, titulo="NOTÍCIAS"):
    b.caixa(x0, y0, x0 + w, y0 + h, 8, PAPEL, linha=7)
    b.texto(x0 + w / 2, y0 + 28, titulo, 32)
    for k in range(3):
        y = y0 + 58 + k * 20
        if y < y0 + h - 10:
            b.traco([(x0 + 16, y), (x0 + w - 16, y)], 7, CINZA)


# cores
PELE, PELE_S, PONTA = (255, 168, 190), (232, 120, 150), (246, 96, 130)
ROUPA, ROUPA_S = (62, 64, 74), (42, 44, 52)     # cinza quase preto: roupa e bone
MARINHO, MARINHO_S = (40, 42, 52), (26, 28, 36)
BRANCA, BRANCA_S = (246, 248, 255), (206, 214, 232)
LARANJA, LARANJA_S = (255, 160, 40), (220, 118, 18)
VERM, VERM_S = (228, 70, 62), (184, 44, 44)


def base(roupa, roupa_s, aberto=False, gola=True):
    b = Des()
    for lado in (-1, 1):                                   # guelras
        x = lambda v: 300 + lado * v
        for a, c in (((x(150), 210), (x(232), 130)), ((x(166), 260), (x(262), 240)), ((x(160), 312), (x(244), 352))):
            b.traco([a, c], 46, P)
            b.traco([a, c], 28, PELE_S)
            b.oval(c[0], c[1], 24, 24, PONTA, linha=7)
    b.forma([(398, 510), (510, 524), (556, 446), (538, 572), (440, 600)], PELE, sombra=PELE_S)
    for x in (244, 356):
        b.caixa(x - 38, 544, x + 38, 612, 30, MARINHO, sombra=MARINHO_S, desl=(12, 8))
    b.forma([(196, 386), (404, 386), (434, 500), (398, 576), (202, 576), (166, 500)], roupa, sombra=roupa_s)
    b.forma([(300, 130), (428, 154), (488, 266), (456, 380), (300, 418), (144, 380), (112, 266), (172, 154)], PELE,
            sombra=PELE_S, desl=(26, 12))
    if gola:
        b.forma([(214, 396), (300, 428), (386, 396), (370, 428), (300, 452), (230, 428)], roupa_s, linha=6)
    oculos(b, 270, VERM, "redondo")      # oculos redondo vermelho em todas as versoes
    sorriso(b, 344, aberto=aberto)
    return b


def logo_no_peito(b, y=474, larg=150):
    lg = marca.logo(larg * K, 120 * K)
    b.im.alpha_composite(lg, (300 * K - lg.width // 2, y * K))


def braco(b, ombro, cotovelo, mao, roupa):
    b.traco([ombro, cotovelo, mao], 50, P)
    b.traco([ombro, cotovelo, mao], 32, roupa)


def mao(b, x, y):
    b.oval(x, y, 28, 30, PELE, sombra=PELE_S, desl=(8, 6))


def bone(b, cor, cor_s, aba=True):
    b.forma([(142, 196), (164, 108), (300, 64), (436, 108), (458, 196), (300, 168)], cor, sombra=cor_s)
    if aba:
        b.forma([(380, 150, "v"), (536, 176), (516, 210), (392, 190, "v")], cor_s)
    lg = marca.logo(120 * K, 66 * K)
    b.im.alpha_composite(lg, (288 * K - lg.width // 2, 92 * K))


def fones(b, cor, cor_s):
    b.traco([(146, 270), (162, 170), (240, 130), (300, 124), (360, 130), (438, 170), (454, 270)], 22)
    for x in (140, 460):
        b.caixa(x - 30, 236, x + 30, 336, 24, cor, sombra=cor_s, desl=(10, 8))


def reporter():
    b = base(ROUPA, ROUPA_S)
    logo_no_peito(b)
    bone(b, ROUPA, ROUPA_S)
    braco(b, (196, 440), (128, 500), (132, 420), ROUPA)
    b.poli([(112, 400), (146, 400), (138, 486), (120, 486)], (96, 102, 130), linha=8)        # microfone
    b.oval(129, 376, 36, 38, (70, 76, 104), sombra=P, desl=(10, 8))
    b.caixa(94, 408, 166, 448, 6, BRANCA, linha=6)
    b.texto(130, 427, "NEWS", 24, ROUPA)
    mao(b, 130, 466)
    braco(b, (404, 440), (476, 470), (470, 398), ROUPA)
    b.caixa(466, 334, 492, 396, 12, PELE, sombra=PELE_S, desl=(6, 4))
    mao(b, 476, 398)
    return b.pronto()


def jornaleiro():
    b = base(MARINHO, MARINHO_S)
    logo_no_peito(b)
    bone(b, MARINHO, MARINHO_S)
    braco(b, (196, 440), (126, 500), (110, 480), MARINHO)
    jornal(b, 24, 432, 156, 128, "EXTRA!")
    mao(b, 40, 500)
    braco(b, (404, 440), (472, 500), (476, 458), MARINHO)
    b.caixa(436, 452, 540, 548, 16, (170, 122, 78), sombra=(134, 92, 56))                    # bolsa
    b.caixa(448, 426, 528, 470, 6, PAPEL, linha=6)
    b.traco([(440, 472), (536, 472)], 8)
    mao(b, 452, 452)
    return b.pronto()


def alerta():
    b = base(LARANJA, LARANJA_S, aberto=True)
    logo_no_peito(b)
    capacete, capacete_s = (255, 196, 40), (224, 150, 20)                                    # Salve o Mundo
    b.forma([(152, 182), (180, 96), (300, 54), (420, 96), (448, 182), (300, 160)], capacete, sombra=capacete_s)
    b.caixa(118, 164, 482, 196, 16, capacete, sombra=capacete_s, desl=(10, 8))
    b.caixa(272, 52, 328, 160, 16, capacete_s, linha=6)
    braco(b, (404, 440), (482, 452), (478, 382), LARANJA)
    b.poli([(462, 346), (562, 288), (574, 436), (470, 388)], BRANCA, sombra=BRANCA_S, linha=8)    # megafone
    b.oval(570, 362, 18, 76, VERM, linha=8)
    mao(b, 478, 382)
    braco(b, (196, 440), (128, 492), (112, 430), LARANJA)
    b.poli([(108, 300), (184, 432), (32, 432)], VERM, sombra=VERM_S, linha=10)                  # placa de alerta
    b.texto(108, 392, "!", 74, B)
    mao(b, 112, 440)
    return b.pronto()


def gamer():
    b = base(ROUPA, ROUPA_S, aberto=True)
    logo_no_peito(b, 446, 128)
    fones(b, ROUPA, ROUPA_S)
    b.traco([(146, 336), (178, 398), (236, 404)], 11)
    b.oval(248, 404, 20, 16, P)
    braco(b, (196, 440), (150, 540), (226, 540), ROUPA)
    braco(b, (404, 440), (450, 540), (374, 540), ROUPA)
    b.forma([(226, 514), (300, 524), (374, 514), (410, 572), (382, 600), (340, 564), (260, 564), (218, 600),
             (190, 572)], BRANCA, sombra=BRANCA_S)                                              # controle
    b.traco([(232, 540), (260, 540)], 9)
    b.traco([(246, 526), (246, 554)], 9)
    for x, y, c in ((354, 532, VERM), (372, 550, ROUPA)):
        b.oval(x, y, 9, 9, c, linha=4)
    mao(b, 204, 560)
    mao(b, 396, 560)
    return b.pronto()


def lojista():
    b = base(BRANCA, BRANCA_S)
    b.forma([(196, 386), (260, 396), (286, 576, "v"), (202, 576), (168, 500)], ROUPA, sombra=ROUPA_S)       # colete
    b.forma([(404, 386), (340, 396), (314, 576, "v"), (398, 576), (432, 500)], ROUPA, sombra=ROUPA_S)
    bone(b, ROUPA, ROUPA_S, aba=False)
    braco(b, (196, 440), (126, 470), (104, 432), ROUPA)
    b.traco([(62, 462), (72, 424), (136, 424), (146, 462)], 14)
    b.poli([(36, 458), (172, 458), (184, 580), (24, 580)], ROUPA, sombra=ROUPA_S)                # sacola com a logo
    lg = marca.logo(118 * K, 80 * K)
    b.im.alpha_composite(lg, (104 * K - lg.width // 2, 486 * K))
    mao(b, 104, 424)
    braco(b, (404, 440), (478, 480), (490, 420), ROUPA)
    moeda = Image.open(os.path.join(marca.PASTA, "vbuck.png")).convert("RGBA")
    moeda = moeda.crop(moeda.getbbox()).resize((124 * K, 124 * K), Image.LANCZOS)
    b.oval(498, 372, 60, 60, MARINHO)
    b.im.alpha_composite(moeda, ((498 - 62) * K, (372 - 62) * K))
    mao(b, 488, 428)
    return b.pronto()


def cientista():
    b = base(BRANCA, BRANCA_S, gola=False)
    b.poli([(250, 408), (350, 408), (300, 500)], ROUPA, linha=6)
    b.traco([(232, 400), (300, 500), (368, 400)], 9)
    b.traco([(300, 500), (300, 572)], 7, (170, 180, 205))
    b.caixa(318, 488, 412, 552, 10, ROUPA, linha=6)                                            # cracha com a logo
    lg = marca.logo(82 * K, 56 * K)
    b.im.alpha_composite(lg, (365 * K - lg.width // 2, 498 * K))
    braco(b, (196, 440), (130, 496), (140, 424), BRANCA)
    b.caixa(70, 310, 196, 450, 16, MARINHO, sombra=MARINHO_S)                                 # tablet
    b.caixa(84, 324, 182, 432, 6, PAPEL, linha=0)
    b.texto(133, 348, "ALERTA", 27, VERM)
    for k, w in enumerate((76, 60, 70)):
        b.traco([(96, 376 + k * 20), (96 + w, 376 + k * 20)], 7, CINZA)
    mao(b, 140, 446)
    braco(b, (404, 440), (478, 470), (464, 404), BRANCA)
    b.caixa(450, 336, 478, 402, 13, PELE, sombra=PELE_S, desl=(6, 4))
    mao(b, 462, 406)
    return b.pronto()


VERSOES = {"reporter": reporter, "jornaleiro": jornaleiro, "alerta": alerta, "gamer": gamer,
           "loja": lojista, "cientista": cientista}


def main():
    pasta = os.path.join(marca.PASTA, "mascotes")
    os.makedirs(pasta, exist_ok=True)
    for nome, fn in VERSOES.items():
        im = fn()
        im.crop(im.getchannel("A").getbbox()).save(os.path.join(pasta, nome + ".png"), optimize=True)
    foto = marca.fundo(1280, 1280, claro=120)                      # foto do bot no Telegram
    rep = ImageOps.contain(Image.open(os.path.join(pasta, "reporter.png")), (1000, 1000), Image.LANCZOS)
    x, y = (1280 - rep.width) // 2, (1280 - rep.height) // 2
    marca.sombra_de(foto, rep, x, y, 0.45, 18, 14)
    foto.alpha_composite(rep, (x, y))
    foto.convert("RGB").save(os.path.join(pasta, "foto_do_bot.jpg"), quality=95, subsampling=0)


if __name__ == "__main__":
    main()
