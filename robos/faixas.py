"""Loja em faixas (modelo oficial, 15/12/2026): 1080x1350, ate 3 colecoes por imagem, so as skins.
Usado pelas artes do Instagram depois das 21h.

Teste sem enviar:  python robos/faixas.py <pasta>
"""
import colorsys, os, sys
from datetime import date

import estudio, loja, marca, loja_nova as arte, proxima_loja as px
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FAIXA = 1080, 1350, 450
CX_FIG, CX_DATA = 535, 898


PRECO = ""          # texto do preco (so nas separadas); quem chama limpa depois


def anton(t):
    return ImageFont.truetype(os.path.join(loja.PASTA, "Anton-Regular.ttf"), t)


def barlow(t):
    return ImageFont.truetype(os.path.join(loja.PASTA, "BarlowCondensed-ExtraBoldItalic.ttf"), t)


def letras(texto, tam, larg, inclina=0.0, fonte=anton):
    """Desenha 4x maior e reduz: borda lisa."""
    q = 4
    while fonte(tam).getlength(texto) > larg and tam > 24:
        tam -= 2
    f = fonte(tam * q)
    topo, base = f.getbbox("ÁÇ")[1], f.getbbox("A")[3]
    w, h = int(f.getlength(texto)) + 6 * q, base - topo + 14 * q
    m = Image.new("L", (w, h))
    ImageDraw.Draw(m).text((2 * q, 2 * q - topo), texto, font=f, fill=255)
    if inclina:
        m = m.transform((w + int(h * inclina), h), Image.AFFINE, (1, inclina, -inclina * h, 0, 1, 0), Image.BICUBIC)
    return arte.pinta(m.resize((round(m.width / q), round(m.height / q)), Image.LANCZOS), (255, 255, 255))


def poe(base, im, x, y):
    """Cola com sombra curta, sem endurecer a borda."""
    cam = Image.new("RGBA", base.size)
    cam.paste(im, (round(x), round(y)))
    sombra = arte.pinta(cam.getchannel("A").point(lambda v: v * 90 // 255), (0, 0, 0)).filter(ImageFilter.GaussianBlur(7))
    base.alpha_composite(sombra, (0, 6))
    base.alpha_composite(cam)


def so_o_corpo(im):
    """Tira a sombra do chao e o que flutua solto (fica so o maior pedaco)."""
    a = im.getchannel("A")
    k = 300 / max(im.size)
    p = a.resize((max(1, int(im.width * k)), max(1, int(im.height * k)))).point(lambda v: 255 if v > 200 else 0)
    w, h = p.size
    px_, vistos, maior = p.load(), set(), []
    for y in range(h):
        for x in range(w):
            if px_[x, y] and (x, y) not in vistos:
                pilha, grupo = [(x, y)], []
                vistos.add((x, y))
                while pilha:
                    cx, cy = pilha.pop()
                    grupo.append((cx, cy))
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if 0 <= nx < w and 0 <= ny < h and px_[nx, ny] and (nx, ny) not in vistos:
                            vistos.add((nx, ny))
                            pilha.append((nx, ny))
                if len(grupo) > len(maior):
                    maior = grupo
    m = Image.new("L", (w, h))
    pm = m.load()
    for x, y in maior:
        pm[x, y] = 255
    m = m.filter(ImageFilter.MaxFilter(5)).resize(im.size, Image.BILINEAR)
    im = im.copy()
    im.putalpha(ImageChops.multiply(a, m))
    return arte.apara(im)


# skins em que a arte "de catalogo" da Epic e o boneco LEGO: usa a da loja
ARTE_LEGO = ("character_carrotcake",)     # Loki


def figura(i):
    """Corpo da skin sem mochila nem picareta."""
    im = i.get("images") or {}
    u = im.get("featured")
    if not u or i["id"].lower() in ARTE_LEGO:
        return so_o_corpo(arte.melhor(i))
    return so_o_corpo(arte.apara(arte.baixa(u)))


def cor_do_fundo(url):
    bg = arte.baixa(url) if url else None
    if bg is None or bg.width < 100:
        return (0.6, 0.8)
    r, g, b = bg.convert("RGB").resize((1, 1), Image.BOX).getpixel((0, 0))
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return (h, min(0.8, max(0.45, s)))


def fundo_liso(url):
    """Fundo limpo na cor da colecao: claro no meio, escuro nas pontas."""
    h, s = cor_do_fundo(url)
    cor = lambda l: tuple(int(c * 255) for c in colorsys.hls_to_rgb(h, l, s))
    m = Image.new("L", (108, 45))
    m.putdata([int(255 * min(1, (((x - 54) / 62) ** 2 + ((y - 16) / 55) ** 2) ** 0.5)) for y in range(45) for x in range(108)])
    return Image.composite(Image.new("RGBA", (W, FAIXA), cor(0.07) + (255,)), Image.new("RGBA", (W, FAIXA), cor(0.27) + (255,)),
                           m.resize((W, FAIXA), Image.BICUBIC))


def fundo_oficial(url):
    """O papel de parede da colecao (o mesmo da loja), um pouco escuro dos lados por causa do texto."""
    bg = arte.baixa(url) if url else None
    if bg is None or bg.width < 100:
        return fundo_liso(url)
    k = max(W / bg.width, FAIXA / bg.height)
    bg = bg.resize((round(bg.width * k), round(bg.height * k)), Image.LANCZOS)
    x, y = (bg.width - W) // 2, (bg.height - FAIXA) // 2
    base = bg.crop((x, y, x + W, y + FAIXA)).convert("RGBA")
    g = Image.new("L", (W, 1))
    g.putdata([int(140 * min(1, max(0, (abs(x - W / 2) - 120) / 380))) for x in range(W)])
    base.alpha_composite(arte.pinta(g.resize((W, FAIXA)), (6, 6, 18)))
    return base


def duas_linhas(texto):
    p = texto.upper().split()
    if len(p) < 2 or barlow(80).getlength(texto.upper()) <= 300:
        return [texto.upper()]
    k = min(range(1, len(p)), key=lambda k: max(len(" ".join(p[:k])), len(" ".join(p[k:]))))
    return [" ".join(p[:k]), " ".join(p[k:])]


def nomes_da_faixa(linhas):
    """Todas as linhas no mesmo tamanho; nome comprido ganha mais uma linha em vez de ficar miudo."""
    quebradas = []
    for t in linhas:
        p = t.split()
        if len(p) > 1 and barlow(60).getlength(t) > 300:
            k = min(range(1, len(p)), key=lambda k: max(len(" ".join(p[:k])), len(" ".join(p[k:]))))
            partes = [" ".join(p[:k]), " ".join(p[k:])]
            quebradas += partes if min(map(len, partes)) > 3 else [t]      # nada de "NO" sozinho numa linha
        else:
            quebradas.append(t)
    linhas = quebradas
    tam = 80
    while tam > 40 and any(barlow(tam).getlength(t) > 300 for t in linhas):
        tam -= 2
    return [letras(t, tam, 300, fonte=barlow) for t in linhas]


def afastar_do_nome(figs, centros, textos, limite):
    """Quanto empurrar as skins para a direita para nao cobrir o nome (sem encolher e sem invadir a data)."""
    if not figs:
        return 0
    mascara = Image.new("L", (W, FAIXA))
    for im, y in textos:
        mascara.paste(im.getchannel("A"), (46, y), im.getchannel("A"))
    folga = limite - max(cx + f.width / 2 for f, cx in zip(figs, centros))
    passo = 0
    while passo + 8 <= folga:
        cam = Image.new("L", (W, FAIXA))
        for f, cx in zip(figs, centros):
            a = f.getchannel("A").point(lambda v: 255 if v > 128 else 0)
            cam.paste(a, (round(cx + passo - f.width / 2), FAIXA - f.height + 4), a)
        if ImageChops.multiply(cam, mascara).histogram()[255] < 40:
            break
        passo += 8
    return passo


CORTE_MIN = 0.7         # o corte pelas pernas deixa pelo menos isto do corpo a mostra
SOBREPOE = 0.12         # quanto uma skin pode passar na frente da outra


def mesma_escala(figs, largura, alvo):
    """Skins no tamanho certo: as artes da Epic saem todas na mesma escala, entao UM fator so para todas mantem a
    altura real entre elas (Ryu e Chun-Li). Pisam no mesmo chao e, se passarem de `alvo`, o corte e na mesma linha das
    pernas. Devolve (figuras prontas, centros em relacao ao meio do grupo)."""
    if not figs:
        return [], []
    # figura larga (item, mascote, carro) aparece inteira
    corte = CORTE_MIN if all(f.height / f.width > 1.3 for f in figs) else 1.0
    alto = max(f.height for f in figs)
    k = alvo / (alto * corte)
    for _ in range(12):                                # o corte tira largura das pernas: mede de novo ate caber
        tira = max(0, round(alto * k) - alvo)
        prontas = []
        for f in figs:
            g = f.resize((max(1, round(f.width * k)), max(1, round(f.height * k))), Image.LANCZOS)
            if tira:
                g = arte.apara(g.crop((0, 0, g.width, max(1, g.height - tira))))
            prontas.append(g)
        ov = SOBREPOE * min(g.width for g in prontas) if len(prontas) > 1 else 0
        soma = sum(g.width for g in prontas) - ov * (len(prontas) - 1)
        if soma <= largura:
            break
        k *= max(0.8, min(0.99, largura / soma))
    x, centros = -soma / 2, []
    for g in prontas:
        centros.append(x + g.width / 2)
        x += g.width - ov
    return prontas, centros


def escurece(base, y0, y1, forca):
    """Degrade escuro de y0 (nada) ate y1 (forca), para o texto ler por cima do fundo e das pernas."""
    g = Image.new("L", (1, base.height))
    g.putdata([int(forca * min(1, max(0, (y - y0) / (y1 - y0)))) for y in range(base.height)])
    base.alpha_composite(arte.pinta(g.resize(base.size), (6, 6, 18)))


ALT_CARTAZ = (0.70, 0.85)       # altura da skin no cartaz (regra do dono, 29/12: 70 a 85%, vazio em cima ate 15%)


def fundo_carro_cartaz(url):
    """A cena oficial do carro em pe: carro na largura toda, sem os icones da esquerda; cor da beirada completa."""
    im = arte.baixa(url)
    if im.width < 100 or im.getchannel("A").resize((1, 1), Image.BOX).getpixel((0, 0)) < 200:
        return None
    lado = 1660
    im = im.convert("RGBA").resize((lado, round(im.height * lado / im.width)), Image.LANCZOS)
    im = im.crop((415, 24, 415 + W, im.height - 24))
    y = min(0, H - im.height) if im.height >= H else (H - im.height) // 2 + 20
    base = Image.new("RGBA", (W, H))
    base.paste(im.crop((0, 0, W, 6)).resize((W, 1), Image.BOX).resize((W, max(1, y + 40))), (0, 0))
    fim = y + im.height
    if fim < H:
        base.paste(im.crop((0, im.height - 6, W, im.height)).resize((W, 1), Image.BOX).resize((W, H - fim + 40)), (0, fim - 40))
    m = Image.new("L", (1, im.height), 255)
    for i in range(40):
        m.putpixel((0, i), 255 * i // 40)
        m.putpixel((0, im.height - 1 - i), 255 * i // 40)
    base.paste(im, (0, y), m.resize(im.size))
    base.putalpha(255)
    return base


def cartaz(linhas, fundo, figs, rotulo, parceria, colab, primeira=True, ultima=True, carro=None):
    """Uma colecao sozinha em 1080x1350: skin grande apoiada embaixo, nome e data em cima, preco e codigo no pe.
    Devolve (imagem, altura da skin / altura da arte); a medida e None quando nao ha skin em pe (carro, mascote, so a logo)."""
    global FAIXA
    antes, FAIXA = FAIXA, H
    try:
        base = carro if carro is not None else fundo_oficial(fundo)
    finally:
        FAIXA = antes
    escurece(base, 330, 0, 150)
    medida = None
    em_pe = bool(figs) and all(f.height / f.width > 1.3 for f in figs)

    # topo: nome (ou a logo que ja e o nome) a esquerda; FORTNITE e a data a direita
    fn = arte.pinta(arte.cabe(arte.abre("fn_logo.png"), 170, 50).getchannel("A"), (255, 255, 255))
    dt = letras(rotulo, 92, 250)
    direita = max(fn.width, dt.width)
    topo = [(fn, W - 46 - direita / 2 - fn.width / 2, 34), (dt, W - 46 - direita / 2 - dt.width / 2, 34 + fn.height + 10)]
    logo_pe = None
    sozinha = parceria is not None and not figs and carro is None      # sem skin confirmada: a logo e a arte
    if linhas and not sozinha:
        tam = 84
        while tam > 40 and (any(barlow(tam).getlength(t) > 560 for t in linhas) or len(linhas) * tam > 175):
            tam -= 2
        y = 34
        for t in linhas:
            im = letras(t, tam, 560, fonte=barlow)
            topo.append((im, 46, y))
            y += im.height
        if parceria is not None:
            logo_pe = arte.cabe(parceria, 260, 90)
    elif parceria is not None and not sozinha:
        topo.append((arte.cabe(parceria, 460, 160), 46, 36))
    fim_topo = max(y + im.height for im, _, y in topo)

    if em_pe:
        mascara = Image.new("L", (W, H))
        for im, x, y in topo:
            mascara.paste(im.getchannel("A"), (round(x), round(y)), im.getchannel("A"))
        alvo = int(H * ALT_CARTAZ[1])
        while True:                                    # desce um pouco se encostar no texto; nunca abaixo de 70%
            prontas, centros = mesma_escala(figs, W - 30, alvo)
            cam = Image.new("L", (W, H))
            for f, c in zip(prontas, centros):
                a = f.getchannel("A").point(lambda v: 255 if v > 128 else 0)
                cam.paste(a, (round(W / 2 + c - f.width / 2), H - f.height), a)
            if ImageChops.multiply(cam, mascara).histogram()[255] < 40 or alvo <= H * (ALT_CARTAZ[0] + 0.02):
                break
            alvo -= 20
        for f, c in zip(prontas, centros):
            arte.personagem(base, estudio.contraluz(f), W / 2 + c, H - f.height / 2 + 2)
        caixa = cam.getbbox()
        medida = (H - caixa[1]) / H
    elif figs:                                         # item ou mascote: inteiros, em diagonal, enchendo a area
        meios = [(W / 2, (fim_topo + H - 150) / 2)] if len(figs) == 1 else [(330, 500), (750, 900)]
        for f, (x, y) in zip(figs, meios):
            f = arte.cabe(arte.apara(f), *((960, 860) if len(figs) == 1 else (640, 560)))
            arte.personagem(base, f, x, y)
    elif sozinha:
        grande = arte.cabe(parceria, 900, 560)
        poe(base, grande, (W - grande.width) / 2, (H - grande.height) / 2)

    elif carro is None:                                # nada confirmado e sem logo: o nome grande no meio
        topo = topo[:2]
        tam = 170
        while tam > 60 and any(barlow(tam).getlength(t) > W - 120 for t in linhas):
            tam -= 4
        nomes = [letras(t, tam, W - 120, fonte=barlow) for t in linhas]
        y = (H - sum(i.height for i in nomes)) / 2
        for im in nomes:
            topo.append((im, (W - im.width) / 2, y))
            y += im.height

    # pe: etiquetas e preco a esquerda, logo Lorivas e codigo a direita, por cima das pernas
    escurece(base, H - 330, H, 215)
    for im, x, y in topo:
        poe(base, im, x, y)
    d = ImageDraw.Draw(base)
    x, f = 46, anton(30)
    for texto, fundo_t, cor in (("COLAB" if colab else "NOVO", (240, 226, 120), (15, 20, 30)), ("LOJA", (10, 14, 26), (255, 255, 255))):
        w = int(f.getlength(texto)) + 22
        d.rectangle([x, H - 82, x + w, H - 36], fill=fundo_t, outline=(235, 235, 235), width=1)
        d.text((x + w / 2, H - 59), texto, font=f, fill=cor, anchor="mm")
        x += w + 8
    y = H - 118
    if PRECO:
        num = PRECO.replace("A PARTIR DE ", "")
        xx = 46
        if num != PRECO:
            fa = ImageFont.truetype(os.path.join(loja.PASTA, "Poppins-Medium.ttf"), 26)
            estudio.escrever(d, (xx, y), "a partir de ", fa, (225, 230, 242), "lm", 2)
            xx += fa.getlength("a partir de ")
        moeda = arte.cabe(arte.abre("vbuck.png"), 42, 42)
        base.alpha_composite(moeda, (round(xx), round(y - moeda.height / 2)))
        estudio.escrever(d, (xx + moeda.width + 10, y), num, ImageFont.truetype(os.path.join(loja.PASTA, "Poppins-SemiBold.ttf"), 42),
                         (255, 255, 255), "lm", 2)
        y -= 44
    if logo_pe is not None:
        poe(base, logo_pe, 46, y - logo_pe.height + 10)
    if ultima:
        d = ImageDraw.Draw(base)
        x = W - 40
        for texto, cor in (("  |  #EPICPARTNER", "white"), ("LORIVAS", marca.DESTAQUE), ("CÓDIGO: ", "white")):
            d.text((x + 2, H - 48), texto, font=anton(30), fill=(0, 0, 0), anchor="rm")
            d.text((x, H - 50), texto, font=anton(30), fill=cor, anchor="rm")
            x -= anton(30).getlength(texto)
    if primeira:
        lv = arte.cabe(arte.abre("logo.png"), 220, 116)
        poe(base, lv, W - 40 - lv.width, H - 86 - lv.height)
    return base, medida


def faixa(linhas, fundo, figs, rotulo, parceria, colab, primeira, ultima, pronto=None):
    """Acabamento novo (robos/estudio.py); se falhar, o antigo. ARTE_ANTIGA=1 forca o antigo."""
    if not os.environ.get("ARTE_ANTIGA"):
        try:
            return desenha_faixa(linhas, fundo, figs, rotulo, parceria, colab, primeira, ultima,
                                 None if pronto is None else pronto.copy(), True)
        except Exception as e:
            print("acabamento novo da faixa falhou (uso o antigo):", repr(e))
    return desenha_faixa(linhas, fundo, figs, rotulo, parceria, colab, primeira, ultima, pronto, False)


def desenha_faixa(linhas, fundo, figs, rotulo, parceria, colab, primeira, ultima, pronto, novo):
    base = pronto if pronto is not None else fundo_oficial(fundo)
    if novo and pronto is None:                       # fundo claro: escurece mais atras do nome e da data
        claro = max(base.crop(c).convert("L").resize((1, 1), Image.BOX).getpixel((0, 0))
                    for c in ((30, 90, 340, FAIXA - 90), (760, 90, 1050, FAIXA - 90)))
        if claro > 105:
            forca = min(150, (claro - 105) * 2)
            g = Image.new("L", (W, 1))
            g.putdata([int(forca * min(1, max(0, (abs(x - W / 2) - 100) / 300))) for x in range(W)])
            base.alpha_composite(arte.pinta(g.resize((W, FAIXA)), (6, 6, 18)))
    n = len(figs)
    cortadas = []
    for f in ([] if novo else figs):
        f = arte.busto(f, 0.7)
        k = min((FAIXA - 22) / f.height, {1: 430, 2: 265}.get(n, 265) * (1.25 if FAIXA > 500 else 1) / f.width)
        cortadas.append(f.resize((round(f.width * k), round(f.height * k)), Image.LANCZOS))
    if n == 2 and not novo:                           # skin larga (corpo inteiro) ao lado de busto alto: nao fica miudinha
        alvo = 0.85 * max(c.height for c in cortadas)
        cortadas = [c if c.height >= alvo else c.resize((round(c.width * min(alvo / c.height, 400 / c.width)),
                    round(c.height * min(alvo / c.height, 400 / c.width))), Image.LANCZOS) for c in cortadas]
    # esquerda: nome (no maximo duas linhas), logo da parceria e etiquetas
    ims = ([] if not (n or parceria is None) else
           nomes_da_faixa(linhas) if novo else [letras(t, 80, 300, fonte=barlow) for t in linhas])
    logo = arte.cabe(parceria, 150, 46 if FAIXA < 400 else 62) if parceria is not None and n else None
    if parceria is not None and not n:          # skins ainda nao divulgadas: a logo grande no meio
        grande = arte.cabe(parceria, 500, 250)
        poe(base, grande, 370 - grande.width / 2, (FAIXA - grande.height) / 2)
    if logo and not ims:                              # so a logo: ela entra no lugar do nome, maior
        logo = arte.cabe(parceria, 300, 120 if FAIXA < 400 else 150)
    passo = 200 if n == 2 else 0
    alt = sum(i.height for i in ims) + (logo.height + (18 if ims else 0) if logo else 0)
    y = max(6, min((FAIXA - alt) // 2 - 18, FAIXA - 90 - alt))      # nome e logo nunca encostam nas etiquetas
    centros = [CX_FIG + (i - (n - 1) / 2) * passo for i in range(n)]
    if novo and n:                                     # mesma escala para todas, entre o nome e a data
        ini = 46 + max(i.width for i in (ims or [logo])) + 6 if (ims or logo) else 46
        cortadas, desvios = mesma_escala(figs, 765 - ini, FAIXA - 22)
        centros = [max(CX_FIG, (ini + 765) / 2) + c for c in desvios]
        folga = 775 - max(c + f.width / 2 for f, c in zip(cortadas, centros))
        centros = [c + min(0, folga) for c in centros]
    if novo:
        textos, yt = [], y
        for im in ims:
            textos.append((im, yt))
            yt += im.height
        if logo and not ims:
            textos.append((logo, y))
        empurra = afastar_do_nome(cortadas[:n], centros, textos, 775)
        centros = [c + empurra for c in centros]
    for i in range(n):
        f = estudio.contraluz(cortadas[i]) if novo else cortadas[i]
        arte.personagem(base, f, centros[i], FAIXA - f.height / 2 + 4)
    for im in ims:
        poe(base, im, 46, y)
        y += im.height
    if logo:
        poe(base, logo, 50, y + (18 if ims else 0))

    d = ImageDraw.Draw(base)
    x, f = 50, anton(24 if novo else 19)
    for texto, fundo_t, cor in (("COLAB" if colab else "NOVO", (240, 226, 120), (15, 20, 30)), ("LOJA", (10, 14, 26), (255, 255, 255))):
        w = int(f.getlength(texto)) + 16
        d.rectangle([x, FAIXA - (68 if novo else 62), x + w, FAIXA - (32 if novo else 34)], fill=fundo_t,
                    outline=(235, 235, 235), width=1)
        d.text((x + w / 2, FAIXA - (50 if novo else 48)), texto, font=f, fill=cor, anchor="mm")
        x += w + 6
    if PRECO:                                          # so nas artes separadas: preco discreto logo abaixo do nome
        num = PRECO.replace("A PARTIR DE ", "")
        fp = ImageFont.truetype(os.path.join(loja.PASTA, "Poppins-SemiBold.ttf"), 27)
        fa = ImageFont.truetype(os.path.join(loja.PASTA, "Poppins-Medium.ttf"), 19)
        moeda = arte.cabe(arte.abre("vbuck.png"), 27, 27)
        pre = "a partir de " if num != PRECO else ""
        fim_nome = y + ((logo.height + (18 if ims else 0)) if logo else 0)
        topo_etq = FAIXA - (68 if novo else 62)
        meio = min(fim_nome + 30, topo_etq - 30)       # 12 px de folga do nome e das etiquetas
        if meio - 16 < fim_nome + 4:                   # nome alto demais: vai como 3a etiqueta, no mesmo desenho
            meio = FAIXA - (50 if novo else 48)
            moeda = arte.cabe(arte.abre("vbuck.png"), 22, 22)
            w = 8 + moeda.width + 6 + int(f.getlength(num)) + 9
            d.rectangle([x, topo_etq, x + w, FAIXA - (32 if novo else 34)], fill=(10, 14, 26),
                        outline=(235, 235, 235), width=1)
            base.alpha_composite(moeda, (x + 8, round(meio - moeda.height / 2)))
            d.text((x + 8 + moeda.width + 6, meio), num, font=f, fill="white", anchor="lm")
        else:
            cam = Image.new("RGBA", base.size)
            dc = ImageDraw.Draw(cam)
            xx = 52
            if pre:
                dc.text((xx, meio + 1), pre, font=fa, fill=(225, 230, 242), anchor="lm")
                xx += fa.getlength(pre)
            cam.alpha_composite(moeda, (round(xx), round(meio - moeda.height / 2)))
            dc.text((xx + moeda.width + 8, meio + 1), num, font=fp, fill="white", anchor="lm")
            sombra = arte.pinta(cam.getchannel("A").point(lambda v: v * 120 // 255), (0, 0, 0)).filter(ImageFilter.GaussianBlur(3))
            base.alpha_composite(sombra, (0, 2))
            base.alpha_composite(cam)
            d = ImageDraw.Draw(base)

    # direita: FORTNITE, data
    fn = arte.pinta(arte.cabe(arte.abre("fn_logo.png"), 200, 60).getchannel("A"), (255, 255, 255))
    dt = letras(rotulo, 112, 270)
    y = (FAIXA - (fn.height + 14 + dt.height)) // 2
    if primeira:                                       # a logo Lorivas fica embaixo: a data nunca passa por cima dela
        lv = arte.cabe(arte.abre("logo.png"), *((180, 95) if novo else (130, 70)))
        topo_logo = FAIXA - lv.height - (52 if ultima else 16)
        y = max(4, min(y, topo_logo - 8 - (fn.height + 14 + dt.height)))
    poe(base, fn, CX_DATA - fn.width / 2, y)
    poe(base, dt, CX_DATA - dt.width / 2, y + fn.height + 14)
    d = ImageDraw.Draw(base)
    if primeira:
        poe(base, lv, CX_DATA - lv.width / 2, topo_logo)      # logo na mesma coluna de FORTNITE / data
    if ultima and novo:
        x = W - 22
        for texto, cor in (("  |  #EPICPARTNER", "white"), ("LORIVAS", marca.DESTAQUE), ("CÓDIGO: ", "white")):
            d.text((x + 2, FAIXA - 24), texto, font=anton(25), fill=(0, 0, 0), anchor="rm")
            d.text((x, FAIXA - 26), texto, font=anton(25), fill=cor, anchor="rm")
            x -= anton(25).getlength(texto)
    elif ultima:
        d.text((W - 22, FAIXA - 24), "CÓDIGO: LORIVAS  |  #EPICPARTNER", font=anton(21), fill="white", anchor="rm")
    if novo and not primeira:                          # divisa entre uma faixa e outra
        linha = Image.new("RGBA", (W, 2), (255, 255, 255, 70))
        base.alpha_composite(linha, (0, 0))
    return base


def curto(nome):
    return (nome or "").split(" (")[0].split(",")[0]


def figuras_da_loja(nome, ofertas):
    """(principal, outras): so as skins, uma de cada. Principal = a que da nome a colecao (vai sozinha)."""
    outras, principal, vistos = [], [], set()
    for e in ofertas:
        if marca.chave(arte.secao(e)) != marca.chave(nome):
            continue
        for i in arte.itens(e):
            n = curto(i.get("name"))
            if not arte.skin(i) or n in vistos:
                continue
            vistos.add(n)
            if marca.chave(n) in marca.chave(nome) and not principal:
                principal = [i]
            elif arte.tipo(i) == "outfit":
                outras.append(i)
    return principal, outras


def grupos(skins):
    """2 por faixa, juntando por conjunto. Nunca 3: fica apertado e uma tampa a outra."""
    ordem = []
    for s in skins:
        c = (s.get("set") or {}).get("value") or ""
        if c not in ordem:
            ordem.append(c)
    skins = sorted(skins, key=lambda s: ordem.index((s.get("set") or {}).get("value") or ""))
    return [skins[i:i + 2] for i in range(0, len(skins), 2)]


def titulo(g, colecao, parc, cedo=False):
    if cedo:
        return duas_linhas("Bob Esponja" if colecao.startswith("Bob") else colecao)
    if len(g) == 1 and isinstance(g[0], dict):
        return duas_linhas(curto(g[0]["name"]))
    if len(g) == 2 and all(isinstance(s, dict) for s in g):
        return [curto(s["name"]).upper() for s in g]
    return duas_linhas("Bob Esponja" if colecao.startswith("Bob") else colecao)


def sem_falhas(figs):
    return [f for f in figs if f.width > 20 and f.height > 20]


def escolher(nome, parc, ofertas, catalogo, cedo):
    """Lista de grupos de skins (um por faixa) da colecao; [[]] = so a logo; [] = fica fora das imagens."""
    principal, outras = figuras_da_loja(nome, ofertas)
    if (principal or outras) and not cedo:            # as 19h, o que sobrou na loja nao confirma o que vem
        grupos_ = ([principal] if principal else []) + (grupos(outras) if outras else [])
        return grupos_
    tipo, urls = px.figuras(nome, catalogo, ofertas)
    if tipo == "skins" and urls:
        return [urls[i:i + 2] for i in range(0, min(len(urls), 4), 2)]
    pelo_nome = [c for c in catalogo.get("br") or [] if c["type"]["value"] in ("outfit", "sidekick")
                 and marca.chave(curto(c.get("name"))) == marca.chave(nome) and (c.get("images") or {}).get("featured")]
    if pelo_nome:
        return [[pelo_nome[-1]["images"]["featured"]]]
    return [[]] if parc is not None and not cedo else []   # sem certeza as 19h: so na lista, sem faixa vazia


def montar(dia, secoes, ofertas, catalogo, cedo=False, nomes=None):
    """secoes = [(nome, abas, fundo)] que chegam no dia. Devolve as imagens (jpg) na ordem da loja.
    nomes = lista que recebe, por imagem, as colecoes que estao nela."""
    arte._dados.clear()
    arte._dados.extend(e for e in ofertas if arte.itens(e))
    d = date.fromisoformat(dia)
    rotulo = f"{loja.MESES[d.month - 1]} {d.day}"
    faixas = []                                       # (colecao, fundo, figuras, parceria)
    for nome, abas, fundo in secoes:
        arq = marca.arquivo_da_parceria(nome)
        parc = arte.apara(Image.open(arq).convert("RGBA")) if arq and os.path.exists(arq) else None
        faixas += [(nome, fundo, g, parc) for g in escolher(nome, parc, ofertas, catalogo, cedo)]
    faixas = faixas[:30]                              # 10 imagens: limite do carrossel e do album
    saidas, inicio, total = [], 0, -(-len(faixas) // 3)
    global FAIXA
    for p in range(total):
        quantas = -(-(len(faixas) - inicio) // (total - p))
        trio = faixas[inicio:inicio + quantas]
        inicio += quantas
        if nomes is not None:
            nomes.append(list(dict.fromkeys(c for c, _, _, _ in trio)))
        FAIXA = H // len(trio)                        # quem chama faixa() usa esta altura
        tela = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        for j, (col, fundo, g, parc) in enumerate(trio):
            figs = sem_falhas([figura(s) if isinstance(s, dict) else so_o_corpo(arte.apara(arte.baixa(s))) for s in g])
            tela.alpha_composite(faixa(titulo(g, col, parc, cedo), fundo, figs, rotulo, parc, parc is not None,
                                       j == 0, j == len(trio) - 1), (0, j * FAIXA))
        saidas.append(arte.jpg(tela, 95))
    arte._cache.clear()
    return saidas


if __name__ == "__main__":
    pasta = sys.argv[1]
    os.makedirs(pasta, exist_ok=True)
    atual = px.ler_json(loja.URL_LOJA)["data"]
    dia = atual["date"][:10]
    ofertas = atual["entries"]
    if os.environ.get("CEDO"):                        # simula as 19h: sem o que so entra as 21h
        ofertas = [e for e in ofertas if (e.get("inDate") or "")[:10] < dia]
    secoes = px.secoes_novas(px.ler_json(px.URL_SECOES)["shopData"]["sections"], dia)
    imagens = montar(dia, secoes, ofertas, px.ler_json(px.URL_ITENS)["data"], bool(os.environ.get("CEDO")))
    for i, b in enumerate(imagens, 1):
        open(os.path.join(pasta, f"{i:02d}.jpg"), "wb").write(b)
    print(len(imagens), "imagens")
