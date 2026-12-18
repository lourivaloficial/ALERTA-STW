"""Biblioteca visual Lorivas: letras, fundos, quadros, assinatura, layout e conferencia das artes.

Tudo local, so Pillow. Quem usa deve chamar dentro de try e ter a arte antiga como reserva:
qualquer problema aqui (fonte que falta, texto que nao cabe) vira excecao.
"""
import colorsys
import io
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

import marca

SOMBRA = (0, 6, 30)
BRANCO = (255, 255, 255)
APAGADO = (222, 224, 234)
MINIMO = 20                      # menor letra aceita numa arte de 1080 de largura

# fundo de cada quadro puxado para a cor da raridade / serie
RARIDADE = {
    "common": (112, 122, 134), "uncommon": (62, 142, 48), "rare": (36, 122, 214),
    "epic": (146, 70, 204), "legendary": (206, 112, 40), "mythic": (196, 154, 44),
    "marvel": (178, 36, 44), "dc": (44, 82, 160), "icon": (38, 160, 172), "gaminglegends": (96, 62, 188),
    "starwars": (40, 78, 130), "frozen": (86, 164, 214), "lava": (190, 74, 36), "shadow": (86, 86, 96),
    "slurp": (26, 164, 158), "dark": (146, 48, 150),
}


class Reprovada(Exception):
    """A arte nao passou na conferencia."""


# ---------- letras ----------
def letra(tam, fonte="Poppins-SemiBold"):
    if tam < MINIMO:
        raise Reprovada(f"letra pequena demais ({tam})")
    return ImageFont.truetype(os.path.join(marca.PASTA, fonte + ".ttf"), tam)


def titulo(tam):
    return letra(tam, "Anton-Regular")


def escrever(d, xy, texto, fonte, cor=BRANCO, ancora="la", sombra=3):
    """Texto com sombra curta (nada de contorno)."""
    if sombra:
        d.text((xy[0], xy[1] + sombra), texto, font=fonte, fill=SOMBRA, anchor=ancora)
    d.text(xy, texto, font=fonte, fill=cor, anchor=ancora)


def quebrar(d, texto, fonte, largura, linhas=2):
    """Linhas que cabem na largura, ou None se precisar de mais do que o permitido."""
    palavras = texto.split()
    if len(palavras) > 1 and len(palavras[-1].rstrip("…")) <= 2:       # "+1" ou "X" nao ficam sozinhos
        palavras[-2:] = [palavras[-2] + " " + palavras[-1]]
    saida = [""]
    for palavra in palavras:
        junto = (saida[-1] + " " + palavra).strip()
        if not saida[-1] or d.textlength(junto, font=fonte) <= largura:
            saida[-1] = junto
        else:
            saida.append(palavra)
    if len(saida) > linhas or any(d.textlength(l, font=fonte) > largura for l in saida):
        return None
    return saida


def nomes_iguais(d, caixas, tam_max=27, tam_min=MINIMO):
    """Um tamanho so para todos os nomes da pagina. caixas: [(nome, largura)].
    Devolve (fonte, linhas de cada um); so o que nao couber no menor tamanho ganha reticencias."""
    for tam in range(tam_max, tam_min - 1, -1):
        f = letra(tam)
        linhas = [quebrar(d, nome, f, larg) for nome, larg in caixas]
        if all(linhas):
            return f, linhas
    f = letra(tam_min)
    linhas = []
    for nome, larg in caixas:
        ls = quebrar(d, nome, f, larg)
        curto = nome
        while ls is None and len(curto) > 4:
            curto = curto[:-1]
            ls = quebrar(d, curto.rstrip() + "…", f, larg)
        linhas.append(ls or ["…"])
    return f, linhas


# ---------- fundos e efeitos ----------
def vertical(w, h, cima, baixo):
    return ImageOps.colorize(Image.linear_gradient("L").resize((w, h)), cima, baixo).convert("RGBA")


def radial(w, h, centro, borda, altura_luz=0.4):
    """Luz no alto do quadro, escurecendo para as bordas."""
    g = Image.radial_gradient("L").resize((w * 2, h * 2), Image.BICUBIC)
    g = g.crop((w // 2, h - int(h * altura_luz), w // 2 + w, 2 * h - int(h * altura_luz)))
    return ImageOps.colorize(g.point(lambda v: min(255, int(v * 1.25))), centro, borda).convert("RGBA")


def misturar(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def granulado(im, forca=7, semente=1):
    """Grao bem leve: tira as listras do degrade no JPEG e da textura ao fundo."""
    w, h = im.width // 2, im.height // 2
    ruido = Image.frombytes("L", (w, h), random.Random(semente).randbytes(w * h)).resize(im.size)
    ruido = ruido.point(lambda v: 128 + (v - 128) * forca // 128).convert("RGB")
    return ImageChops.add(im.convert("RGB"), ruido, 1, -128).convert("RGBA")


def diagonais(w, h, alfa=16, largura=10, passo=30):
    camada = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(camada)
    for x in range(-h, w + h, passo):
        d.line([(x, h), (x + h, 0)], fill=(255, 255, 255, alfa), width=largura)
    return camada


def sombra_da_figura(tela, figura, x, y, forca=0.5, desfoque=9, desce=9):
    folga = desfoque * 3
    m = Image.new("L", (figura.width + 2 * folga, figura.height + 2 * folga))
    m.paste(figura.getchannel("A"), (folga, folga))
    m = m.filter(ImageFilter.GaussianBlur(desfoque)).point(lambda v: int(v * forca))
    camada = Image.new("RGBA", tela.size)
    camada.paste(SOMBRA + (255,), (x - folga, y - folga + desce), m)
    tela.alpha_composite(camada)


def contraluz(figura, cor=(175, 205, 255), forca=0.55):
    """Filete de luz no alto e na esquerda, para a skin escura nao sumir no fundo."""
    a = figura.getchannel("A")
    borda = ImageChops.subtract(a, ImageChops.offset(a, 4, 4)).filter(ImageFilter.GaussianBlur(1.4))
    luz = Image.new("RGBA", figura.size, cor + (0,))
    luz.putalpha(ImageChops.multiply(borda, a).point(lambda v: int(v * forca)))
    saida = figura.copy()
    saida.alpha_composite(luz)
    return saida


# ---------- marca ----------
def logo(largura, altura):
    lg = marca.logo(largura, altura)
    if lg is None:
        raise Reprovada("logo nao encontrada")
    return lg


def assinatura(im, y, margem=34):
    """Rodape unico: codigo de criador a esquerda, #EpicPartner a direita."""
    d = ImageDraw.Draw(im)
    f = titulo(38)
    escrever(d, (margem, y), "CÓDIGO ", f, BRANCO, "lm")
    escrever(d, (margem + d.textlength("CÓDIGO ", font=f), y), "LORIVAS", f, marca.DESTAQUE, "lm")
    escrever(d, (im.width - margem, y), "#EpicPartner", letra(26, "BarlowSemiCondensed-SemiBold"), APAGADO, "rm")


# ---------- layout ----------
def linhas_de_quadros(itens, largo, colunas=4):
    """Encaixa os itens em linhas de `colunas` casas; pacote/carro vale 2. Devolve [[(item, casas)]]."""
    fila = [(i, 2 if largo(i) else 1) for i in itens]
    linhas, atual, livre = [], [], colunas
    while fila:
        indice = next((n for n, (_, casas) in enumerate(fila) if casas <= livre), None)
        if indice is None:
            linhas.append(atual)
            atual, livre = [], colunas
            continue
        atual.append(fila.pop(indice))
        livre -= atual[-1][1]
    return linhas + [atual] if atual else linhas


def paginas(itens, largo, colunas=4, linhas_max=3, paginas_max=10):
    """Divide em slides de tamanho parecido (o carrossel aceita ate 10)."""
    linhas = linhas_de_quadros(itens, largo, colunas)
    n = max(1, math.ceil(len(linhas) / linhas_max))
    if n > paginas_max:
        linhas_max, n = math.ceil(len(linhas) / paginas_max), paginas_max
    saida, inicio = [], 0
    for p in range(n):
        quantas = math.ceil((len(linhas) - inicio) / (n - p))
        saida.append(linhas[inicio:inicio + quantas])
        inicio += quantas
    return saida


def caixas_da_pagina(linhas, x0, y0, larg, alt, colunas=4, gap=14, altura_max=320):
    """Posicao de cada quadro. Linha incompleta fica centralizada; poucas linhas ficam no meio da area."""
    casa = (larg - gap * (colunas - 1)) / colunas
    h = min(altura_max, int((alt - gap * (len(linhas) - 1)) / len(linhas)))
    y = y0 + (alt - len(linhas) * h - gap * (len(linhas) - 1)) // 2
    caixas = []
    for linha in linhas:
        ws = [int(casa * casas + gap * (casas - 1)) for _, casas in linha]
        x = x0 + (larg - sum(ws) - gap * (len(ws) - 1)) // 2
        for (item, _), w in zip(linha, ws):
            caixas.append((item, x, y, w, h))
            x += w + gap
        y += h + gap
    return caixas


# ---------- quadro de item ----------
def esfumar(img, lados, quanto):
    """Some aos poucos nas bordas em que a arte original ja vem cortada (e, d, baixo)."""
    w, h = img.size
    m = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(m)
    n = max(2, int(max(w, h) * quanto))
    for i in range(n):
        v = int(255 * i / n)
        if "e" in lados:
            d.line([(i, 0), (i, h)], fill=v)
        if "d" in lados:
            d.line([(w - 1 - i, 0), (w - 1 - i, h)], fill=v)
    if "b" in lados:
        baixo = Image.new("L", (w, h), 255)
        db = ImageDraw.Draw(baixo)
        for i in range(n):
            db.line([(0, h - 1 - i), (w, h - 1 - i)], fill=int(255 * i / n))
        m = ImageChops.multiply(m, baixo)
    img = img.copy()
    img.putalpha(ImageChops.multiply(img.getchannel("A"), m))
    return img


def luz_atras(tela, cx, cy, rx, ry, alfa=48):
    m = Image.new("L", tela.size)
    ImageDraw.Draw(m).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=alfa)
    camada = Image.new("RGBA", tela.size, BRANCO + (0,))
    camada.putalpha(m.filter(ImageFilter.GaussianBlur(34)))
    tela.alpha_composite(camada)


def por_arte(tela, img, area):
    """Arte do item no quadro. O tamanho e medido pela area livre; o pe pode passar por tras do nome."""
    w, h = tela.size
    if img is None:
        return
    if img.getchannel("A").getextrema()[0] >= 20:                      # arte cheia (tem fundo proprio): cobre
        if img.width / img.height > 1.35 * w / area:
            tela.alpha_composite(ImageOps.fit(img, (w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(18)))
            a = ImageOps.contain(img, (w, area), Image.LANCZOS)
            tela.alpha_composite(a, ((w - a.width) // 2, (area - a.height) // 2))
        else:
            tela.alpha_composite(ImageOps.fit(img, (w, h), Image.LANCZOS, centering=(0.5, 0.15)))
        return
    visivel = img.getchannel("A").point(lambda v: 255 if v > 12 else 0)
    l, t, r, b = visivel.getbbox() or (0, 0) + img.size
    folga = 2
    lados = ("e" if l <= folga else "") + ("d" if r >= img.width - folga else "")
    cortada = b >= img.height - folga                                  # pernas cortadas na propria arte
    img = img.crop((l, t, r, b))
    if lados or cortada:
        img = esfumar(img, lados + ("b" if cortada else ""), 0.14)
    inteiro = min((w - 16) / img.width, (area - 8) / img.height)
    k = inteiro
    if img.height > img.width * 1.7:                                   # corpo inteiro: aproxima e corta nas pernas
        k = min((w - 16) / img.width, inteiro * 1.3)
    a = img.resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.LANCZOS)
    x, y = (w - a.width) // 2, max(6, (area - a.height) // 2)
    if cortada or y + a.height > area:                                 # desce ate sumir atras do nome
        y = max(6, area + 24 - a.height)
    luz_atras(tela, w // 2, area // 2, int(w * 0.3), int(area * 0.36))
    sombra_da_figura(tela, a, x, y)
    tela.alpha_composite(a, (x, y))


def _cabe_lado_a_lado(w, nome, fonte, preco, riscado):
    soma = 37 + letra(28).getlength(preco) + (10 + letra(24, "Poppins-Medium").getlength(riscado) if riscado else 0)
    return 14 + fonte.getlength(nome) + 18 + soma + 14 <= w


def quadro(im, x, y, w, h, raridade, img, nome_linhas, nome_fonte, preco, riscado, vbuck, apoio=None):
    cor = RARIDADE.get(raridade, RARIDADE["common"])
    escuro = (20, 22, 32)
    ov = radial(w, h, misturar(cor, BRANCO, 0.12), misturar(cor, escuro, 0.72))
    entre = int(nome_fonte.size * 1.14)
    largo = apoio is None and w > h * 1.2 and len(nome_linhas) == 1 and _cabe_lado_a_lado(w, nome_linhas[0], nome_fonte, preco, riscado)
    pe = 62 if largo else 58 + entre * len(nome_linhas)                 # espaco reservado para nome e preco
    area = h - pe + (6 if largo else 14)
    if area < 80:
        raise Reprovada("quadro baixo demais para a arte")
    por_arte(ov, img, area)
    faixa = pe + 36
    g = Image.linear_gradient("L").resize((w, faixa)).point(lambda v: min(238, int(v * 1.9)))
    base = Image.new("RGBA", (w, faixa), (10, 11, 20, 0))
    base.putalpha(g)
    ov.alpha_composite(base, (0, h - faixa))
    ImageDraw.Draw(ov).rectangle([0, h - 5, w, h], fill=misturar(cor, BRANCO, 0.18))   # risco na cor da raridade

    d = ImageDraw.Draw(ov)
    yp = h - 29
    fp, fr = letra(28), letra(24, "Poppins-Medium")
    xp = 14
    if largo:                                                           # preco encostado a direita
        soma = 37 + d.textlength(preco, font=fp) + (10 + d.textlength(riscado, font=fr) if riscado else 0)
        xp = int(w - 14 - soma)
        escrever(d, (14, yp), nome_linhas[0], nome_fonte, BRANCO, "lm", 2)
    else:
        for i, l in enumerate(reversed(nome_linhas)):
            escrever(d, (14, yp - 34 - i * entre), l, nome_fonte, BRANCO, "lm", 2)
    if apoio is not None:
        fa = letra(22, "BarlowSemiCondensed-SemiBold")
        if fa.getlength(apoio) > w - 28:                                # nao cabe: fica so a colecao
            apoio = apoio.split("  •  ")[0]
        while fa.getlength(apoio) > w - 28 and len(apoio) > 4:
            apoio = apoio[:-2].rstrip() + "…"
        escrever(d, (14, yp), apoio, fa, APAGADO, "lm", 2)
    elif vbuck is not None:
        ov.alpha_composite(vbuck.resize((30, 30), Image.LANCZOS), (xp, yp - 15))
        xp += 37
    if preco is not None:
        escrever(d, (xp, yp), preco, fp, BRANCO, "lm", 2)
    if riscado:
        xr = xp + d.textlength(preco, font=fp) + 10
        fim = xr + d.textlength(riscado, font=fr)
        if fim <= w - 8:
            escrever(d, (xr, yp + 1), riscado, fr, APAGADO, "lm", 2)
            d.line([xr, yp + 1, fim, yp + 1], fill=APAGADO, width=2)

    # borda fina: luz em cima, some embaixo
    mascara = Image.new("L", (w * 3, h * 3))
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, w * 3 - 1, h * 3 - 1], 54, fill=255)
    mascara = mascara.resize((w, h), Image.LANCZOS)
    aro = Image.new("L", (w * 3, h * 3))
    ImageDraw.Draw(aro).rounded_rectangle([1, 1, w * 3 - 2, h * 3 - 2], 54, outline=255, width=6)
    aro = ImageChops.multiply(aro.resize((w, h), Image.LANCZOS),
                              Image.linear_gradient("L").resize((w, h)).point(lambda v: 150 - v * 120 // 255))
    ov.paste(BRANCO + (255,), (0, 0), aro)
    im.paste(ov, (x, y), mascara)


# ---------- Ultima chance ----------
def fundo_ultima(w, h, topo):
    im = vertical(w, h, (78, 16, 30), (14, 14, 22))
    cab = vertical(w, topo, (232, 40, 52), (140, 12, 30))
    cab.alpha_composite(diagonais(w, topo))
    im.alpha_composite(cab, (0, 0))
    im = granulado(im)
    sombra = vertical(w, 40, (0, 0, 0), (0, 0, 0))
    sombra.putalpha(Image.linear_gradient("L").resize((w, 40)).point(lambda v: (255 - v) * 120 // 255))
    im.alpha_composite(sombra, (0, topo + 6))
    ImageDraw.Draw(im).rectangle([0, topo, w, topo + 6], fill=marca.DESTAQUE)
    return im


def ultima_chance(cartoes, mes, dia, imagens, vbuck, largo, preco, stories=False):
    """Slides 1080x1350 da Ultima chance (lista de JPEG em bytes). stories=True: 1080x1920, com as mesmas
    paginas, e o cabecalho e o codigo afastados das areas que o Instagram cobre (em cima e embaixo)."""
    W, H, TOPO, RODAPE = 1080, 1350, 302, 82
    cima = baixo = 0
    if stories:
        H, cima, baixo = 1920, 190, 210
    divididas = paginas(cartoes, largo)
    saidas = []
    for n, linhas in enumerate(divididas, 1):
        im = fundo_ultima(W, H, TOPO + cima)
        lg = logo(260, 136)
        marca.sombra_de(im, lg, (W - lg.width) // 2, 12 + cima)
        im.alpha_composite(lg, ((W - lg.width) // 2, 12 + cima))
        d = ImageDraw.Draw(im)
        escrever(d, (W / 2, 196 + cima), "ÚLTIMA CHANCE", titulo(98), BRANCO, "mm", 5)
        partes = [("SAI ÀS ", BRANCO), ("21H", marca.DESTAQUE), (f"   •   LOJA DE {mes} {dia}", BRANCO)]
        if len(divididas) > 1:
            partes.append((f"   •   {n}/{len(divididas)}", BRANCO))
        f = titulo(36)
        x = (W - sum(d.textlength(t, font=f) for t, _ in partes)) / 2
        for texto, cor in partes:
            escrever(d, (x, 274 + cima), texto, f, cor, "lm", 3)
            x += d.textlength(texto, font=f)

        caixas = caixas_da_pagina(linhas, 26, TOPO + cima + 30, W - 52, H - TOPO - cima - 30 - RODAPE - baixo,
                                  altura_max=370 if stories else 320)
        marca.sombra_quadros(im, [c[1:] for c in caixas], raio=18, desce=9, desfoque=12, cor=(4, 4, 12))
        fonte_nome, nomes = nomes_iguais(d, [(c[0]["nome"], c[3] - 28) for c in caixas])
        for (c, x, y, w, h), nome in zip(caixas, nomes):
            if x < 0 or y < TOPO + cima or x + w > W or y + h > H - RODAPE - baixo + 1:
                raise Reprovada("quadro fora da area")
            tem_desconto = c["regular"] and c["regular"] > c["final"]
            quadro(im, x, y, w, h, c["rar"], imagens.get(c["img"]), nome, fonte_nome,
                   preco(c["final"]), preco(c["regular"]) if tem_desconto else None, vbuck)
        assinatura(im, H - baixo - RODAPE // 2)
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "JPEG", quality=96, subsampling=0)
        saidas.append(buf.getvalue())
    return saidas


# ---------- Skins novas ----------
W, H = 1080, 1350


def jpg(im):
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=96, subsampling=0)
    return buf.getvalue()


def fundo_raridade(raridade):
    cor = RARIDADE.get(raridade, RARIDADE["common"])
    escuro = (10, 11, 24)
    im = radial(W, H, misturar(cor, BRANCO, 0.14), misturar(cor, escuro, 0.82), 0.45)
    im.alpha_composite(diagonais(W, H, 9, 26, 90))
    return granulado(im)


def poster(nome, apoio, raridade, img, chamada, sobre):
    """Uma skin (ou item) em destaque: chamada gigante atras, figura grande, nome embaixo."""
    im = fundo_raridade(raridade)
    cor = RARIDADE.get(raridade, RARIDADE["common"])
    d = ImageDraw.Draw(im)
    tam = 330
    while titulo(tam).getlength(chamada) > W - 60:
        tam -= 6
    escrever(d, (W / 2, 348), chamada, titulo(tam), marca.DESTAQUE, "mm", 9)

    if img is None:
        raise Reprovada("sem a arte do item")
    if img.getchannel("A").getextrema()[0] >= 20:                      # arte cheia (tela de carregamento): moldura
        a = ImageOps.contain(img, (W - 80, 620), Image.LANCZOS)
        m = Image.new("L", a.size)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, a.width - 1, a.height - 1], 24, fill=255)
        a.putalpha(m)
        x, y = (W - a.width) // 2, 520 + (620 - a.height) // 2
        sombra_da_figura(im, a, x, y, 0.6, 20, 18)
        im.alpha_composite(a, (x, y))
    else:
        img = img.crop(img.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox() or (0, 0) + img.size)
        corpo = img.height > img.width * 1.25
        if corpo:                                                       # corpo inteiro: grande, ate o rodape
            a = ImageOps.contain(img, (W - 40, 930), Image.LANCZOS)
            x, y = (W - a.width) // 2, 1125 - a.height
        else:                                                           # busto ou acessorio: no meio
            a = ImageOps.contain(img, (W - 120, 720), Image.LANCZOS)
            x, y = (W - a.width) // 2, 430 + (720 - a.height) // 2
        luz_atras(im, W // 2, y + a.height // 2, 330, min(460, a.height // 2), 55)
        a = contraluz(a, misturar(cor, BRANCO, 0.65), 0.7)
        sombra_da_figura(im, a, x, y, 0.55, 22, 20)
        im.alpha_composite(a, (x, y))

    pe = vertical(W, 340, (8, 9, 20), (8, 9, 20))
    pe.putalpha(Image.linear_gradient("L").resize((W, 340)).point(lambda v: min(245, int(v * 1.6))))
    im.alpha_composite(pe, (0, H - 340))

    lg = logo(300, 156)
    marca.sombra_de(im, lg, (W - lg.width) // 2, 20)
    im.alpha_composite(lg, ((W - lg.width) // 2, 20))

    d = ImageDraw.Draw(im)
    f = letra(26)
    larg = d.textlength(sobre, font=f) + 44
    d.rounded_rectangle([40, 1078, 40 + larg, 1126], 24, fill=misturar(cor, BRANCO, 0.1))
    escrever(d, (40 + larg / 2, 1102), sobre, f, BRANCO, "mm", 2)
    texto = nome.upper()
    tam = 112
    while titulo(tam).getlength(texto) > W - 80 and tam > 56:
        tam -= 4
    linhas = quebrar(d, texto, titulo(tam), W - 80, 1)
    if linhas is None:
        raise Reprovada("nome comprido demais para o poster")
    escrever(d, (40, 1180), texto, titulo(tam), BRANCO, "lm", 6)
    if apoio:
        escrever(d, (42, 1263), apoio, letra(32, "BarlowSemiCondensed-SemiBold"), APAGADO, "lm")
    assinatura(im, H - 40, 40)
    return jpg(im)


def grade_skins(itens, imagens, chamada, sobre, por_pagina=9):
    """Varias skins: quadros na cor da raridade. itens: [{id, nome, raridade, apoio}]."""
    divididas = [itens[i:i + por_pagina] for i in range(0, len(itens), por_pagina)]
    saidas = []
    for n, pag in enumerate(divididas, 1):
        im = vertical(W, H, (32, 28, 78), (9, 10, 22))
        im.alpha_composite(diagonais(W, H, 8, 26, 90))
        im = granulado(im)
        lg = logo(300, 156)
        marca.sombra_de(im, lg, 34, 24)
        im.alpha_composite(lg, (34, 24))
        d = ImageDraw.Draw(im)
        escrever(d, (W - 34, 88), chamada, titulo(128), marca.DESTAQUE, "rm", 6)
        parte = f"   •   {n}/{len(divididas)}" if len(divididas) > 1 else ""
        escrever(d, (W - 34, 176), sobre + parte, titulo(42), BRANCO, "rm")
        ImageDraw.Draw(im).rectangle([34, 218, W - 34, 224], fill=marca.DESTAQUE)

        linhas = linhas_de_quadros(pag, lambda i: False, 3)
        caixas = caixas_da_pagina(linhas, 26, 244, W - 52, H - 244 - 82, 3, altura_max=400)
        marca.sombra_quadros(im, [c[1:] for c in caixas], raio=18, desce=9, desfoque=12, cor=(4, 4, 12))
        fonte_nome, nomes = nomes_iguais(ImageDraw.Draw(im), [(c[0]["nome"], c[3] - 28) for c in caixas], 30)
        for (s, x, y, w, h), nome in zip(caixas, nomes):
            quadro(im, x, y, w, h, s["raridade"], imagens.get(s["id"]), nome, fonte_nome, None, None, None,
                   apoio=s["apoio"])
        assinatura(im, H - 42)
        saidas.append(jpg(im))
    return saidas


# ---------- Salve o Mundo ----------
def fundo_stw(w, h, cores, cenario=None):
    claro, escuro = cores
    im = vertical(w, h, misturar(claro, escuro, 0.25), escuro)
    if cenario:
        cenario(im)
    return granulado(im)


def aviso_stw(titulo_linhas, destaque_, detalhe, chip, heroi, cores, cenario=None, alto=940):
    """Hora do Poder, Lhama: texto grande a esquerda, heroi grande a direita."""
    im = fundo_stw(W, H, cores, cenario)
    if heroi is not None:
        a = ImageOps.contain(heroi, (640, alto), Image.LANCZOS)
        x, y = max(W - a.width - 10, W - 330 - a.width // 2), H - 70 - a.height
        luz_atras(im, x + a.width // 2, y + a.height // 2, 260, 400, 40)
        a = contraluz(a, misturar(cores[0], BRANCO, 0.7), 0.6)
        sombra_da_figura(im, a, x, y, 0.55, 22, 20)
        im.alpha_composite(a, (x, y))
    escuro = Image.new("RGBA", (W, H), (6, 8, 20, 0))                   # para o texto ler bem
    escuro.putalpha(Image.linear_gradient("L").rotate(-90).resize((W, H)).point(lambda v: max(0, v - 100)))
    im.alpha_composite(escuro)

    lg = logo(360, 188)
    marca.sombra_de(im, lg, 40, 34)
    im.alpha_composite(lg, (40, 34))
    d = ImageDraw.Draw(im)
    escrever(d, (48, 292), "SALVE O MUNDO", titulo(46), BRANCO, "ls")
    d.rectangle([48, 312, 208, 320], fill=marca.DESTAQUE)

    largura = 640
    tam = 190
    while max(titulo(tam).getlength(t) for t in titulo_linhas) > largura and tam > 80:
        tam -= 4
    y = 350
    for t in titulo_linhas:
        escrever(d, (48, y), t, titulo(tam), marca.DESTAQUE, "la", 8)
        y += int(tam * 1.2)
    y += 50
    for texto, maximo, fonte_, cor in ((destaque_, 96, "Anton-Regular", BRANCO),
                                       (detalhe, 48, "BarlowSemiCondensed-SemiBold", APAGADO)):
        if not texto:
            continue
        tam = maximo
        while letra(tam, fonte_).getlength(texto) > largura and tam > 28:
            tam -= 2
        if letra(tam, fonte_).getlength(texto) > W - 96:
            raise Reprovada("texto do aviso nao cabe")
        escrever(d, (48, y), texto, letra(tam, fonte_), cor, "la", 4)
        y += int(tam * 1.45)
    if chip:
        f = titulo(46)
        larg = d.textlength(chip, font=f) + 56
        d.rounded_rectangle([48, y + 20, 48 + larg, y + 106], 20, fill=misturar(cores[0], (10, 12, 26), 0.35),
                            outline=marca.DESTAQUE, width=3)
        escrever(d, (48 + larg / 2, y + 63), chip, f, BRANCO, "mm")
    assinatura(im, H - 40, 40)
    return jpg(im)


def grade_stw(itens, titulo_, data, cores, cenario=None, altura=None):
    """Loja semanal, herois e armas. itens: [{nome, raridade, preco, selo, arte}]."""
    colunas, gap, topo, rodape = 4, 14, 250, 82
    linhas = linhas_de_quadros(itens, lambda i: False, colunas)
    cabe = (H - topo - rodape - gap * (len(linhas) - 1)) // len(linhas)
    cel = min(330, max(305, cabe))
    alto = max(900, topo + len(linhas) * (cel + gap) - gap + rodape + 16)
    dy = 0
    if altura:                                             # Instagram: sempre 4:5
        alto, cel = altura, min(360, cabe)
        if altura > 1500:                                  # Stories 9:16: cabecalho e grade descem, longe da barra do perfil
            dy = 150
            topo += dy - 20
            cabe = (alto - topo - rodape - gap * (len(linhas) - 1)) // len(linhas)    # a grade cresce e enche a tela
            cel = min(400, cabe)
    im = fundo_stw(W, alto, cores, cenario)
    lg = logo(300, 156)
    marca.sombra_de(im, lg, 34, 26 + dy)
    im.alpha_composite(lg, (34, 26 + dy))
    d = ImageDraw.Draw(im)
    tam = 100
    while titulo(tam).getlength(titulo_) > W - 34 - 34 - lg.width - 30 and tam > 50:
        tam -= 2
    escrever(d, (W - 34, 92 + dy), titulo_, titulo(tam), marca.DESTAQUE, "rm", 6)
    escrever(d, (W - 34, 176 + dy), f"SALVE O MUNDO   •   {data}", titulo(40), BRANCO, "rm")
    d.rectangle([34, 218 + dy, W - 34, 224 + dy], fill=marca.DESTAQUE)

    caixas = caixas_da_pagina(linhas, 26, topo, W - 52, alto - topo - rodape, colunas, gap, altura_max=cel)
    marca.sombra_quadros(im, [c[1:] for c in caixas], raio=18, desce=9, desfoque=12, cor=(4, 4, 12))
    fonte_nome, nomes = nomes_iguais(ImageDraw.Draw(im), [(c[0]["nome"], c[3] - 28) for c in caixas], 26)
    for (it, x, y, w, h), nome in zip(caixas, nomes):
        quadro(im, x, y, w, h, it["raridade"], it["arte"], nome, fonte_nome, it["preco"], None, None)
        if it["selo"]:
            d = ImageDraw.Draw(im)
            f = letra(20)
            larg = d.textlength(it["selo"], font=f) + 22
            d.rounded_rectangle([x + w - larg - 9, y + 9, x + w - 9, y + 41], 16, fill=(10, 12, 26))
            d.text((x + w - 9 - larg / 2, y + 25), it["selo"], font=f, fill=BRANCO, anchor="mm")
    assinatura(im, alto - 42)
    return jpg(im)


def recortar_heroi(img):
    """Tira a sombra de chao que ja vem na arte da skin (ela denuncia a colagem) e a sobra transparente."""
    a = img.getchannel("A")
    firme = a.point(lambda v: 255 if v > 200 else 0).filter(ImageFilter.MaxFilter(5))
    img = img.copy()
    img.putalpha(ImageChops.multiply(a, firme))
    return img.crop(img.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())


def na_cena(figura, interno=""):
    """Uma luz so, a do sol da arte (alto, a direita): filete quente nessas bordas, reflexo da areia
    nas pernas e sombra arroxeada a esquerda. `interno` ("e"/"d") escurece o lado virado para o heroi da frente."""
    a = figura.getchannel("A")
    w, h = figura.size
    cor = figura.convert("RGB")

    def tingir(base, tom, mascara):
        return Image.composite(ImageChops.multiply(base, Image.new("RGB", (w, h), tom)), base, mascara)

    pernas = Image.linear_gradient("L").resize((w, h)).point(lambda v: max(0, min(90, (v - 140))))
    cor = tingir(cor, (225, 160, 125), pernas)
    lado = Image.linear_gradient("L").rotate(90).resize((w, h))                  # claro a direita
    if lado.getpixel((0, 0)) > lado.getpixel((w - 1, 0)):
        lado = ImageOps.mirror(lado)
    cor = tingir(cor, (80, 45, 110), ImageOps.invert(lado).point(lambda v: max(0, v - 110) * 64 // 145))
    if interno:
        faixa = Image.new("L", (w, h))
        d = ImageDraw.Draw(faixa)
        for i in range(150):
            xi = w - 1 - i if interno == "d" else i
            d.line([(xi, 0), (xi, h)], fill=int(95 * (1 - i / 150)))
        cor = Image.composite(Image.new("RGB", (w, h), (28, 10, 40)), cor, faixa)
    borda = ImageChops.subtract(a, ImageChops.offset(a, -6, 5)).filter(ImageFilter.GaussianBlur(2))
    saida = cor.convert("RGBA")
    luz = Image.new("RGBA", (w, h), (255, 205, 190, 0))
    luz.putalpha(ImageChops.multiply(borda, a).point(lambda v: int(v * 0.9)))
    saida.alpha_composite(luz)
    saida.putalpha(a)
    return saida


def despedida_stw(herois, data_fim, hora_fim, cenario_arte, arraste=False):
    """"Ja pegou seus herois?": os herois em grupo dentro de uma arte oficial do Salve o Mundo."""
    if not herois:
        raise Reprovada("sem arte de heroi para o banner")
    fundo = cenario_arte.convert("RGB")
    k = H / fundo.height
    fundo = fundo.resize((round(fundo.width * k), H), Image.LANCZOS)
    x = min(max(int(fundo.width * 0.57 - W / 2), 0), fundo.width - W)
    im = fundo.crop((x, 0, x + W, H)).filter(ImageFilter.GaussianBlur(2)).convert("RGBA")
    luz_atras(im, 540, 760, 320, 280, 70)

    trio = herois[:3]                                      # (centro, altura, topo): cortados nas coxas
    lugares = {1: [(540, 1100, 500)], 2: [(390, 1040, 510), (690, 1040, 510)],
               3: [(540, 1080, 505), (285, 950, 575), (795, 950, 575)]}[len(trio)]
    ordem = [1, 2, 0] if len(trio) == 3 else list(range(len(trio)))     # os de tras primeiro
    for i in ordem:
        cx, alto, topo = lugares[i]
        a = ImageOps.contain(recortar_heroi(trio[i]), (760, alto), Image.LANCZOS)
        a = na_cena(a, {1: "d", 2: "e"}.get(i, "") if len(trio) == 3 else "")
        sombra_da_figura(im, a, cx - a.width // 2, topo, 0.6 if i == 0 else 0.4, 30, 8)
        im.alpha_composite(a, (cx - a.width // 2, topo))

    for alto, y, forca, virar in ((620, 0, 235, True), (400, H - 400, 250, False)):   # escurece atras dos textos
        g = Image.linear_gradient("L").resize((W, alto))
        g = g.transpose(Image.FLIP_TOP_BOTTOM) if virar else g
        faixa = Image.new("RGBA", (W, alto), (24, 8, 40, 0))
        faixa.putalpha(g.point(lambda v: min(forca, int(v * 1.6))))
        im.alpha_composite(faixa, (0, y))
    im = granulado(im, 6)

    lg = logo(300, 156)
    marca.sombra_de(im, lg, (W - lg.width) // 2, 22)
    im.alpha_composite(lg, ((W - lg.width) // 2, 22))
    d = ImageDraw.Draw(im)
    for texto, y, maximo, cor in (("JÁ PEGOU SEUS", 236, 100, BRANCO), ("HERÓIS?", 402, 180, marca.DESTAQUE)):
        tam = maximo
        while titulo(tam).getlength(texto) > W - 90:
            tam -= 4
        escrever(d, (W / 2, y), texto, titulo(tam), cor, "mm", 8)
    escrever(d, (W / 2, 1168), f"A LOJA SAI DIA {data_fim}", titulo(92), BRANCO, "mm", 6)
    escrever(d, (W / 2, 1243), f"às {hora_fim}  •  horário de Brasília  •  Salve o Mundo",
             letra(36, "BarlowSemiCondensed-SemiBold"), BRANCO, "mm")
    if arraste:                                            # capa do carrossel: ha mais imagens
        escrever(d, (W / 2, H - 40), "ARRASTE ›", titulo(36), BRANCO, "mm")
    assinatura(im, H - 40, 40)
    return jpg(im)


# ---------- banner do codigo (ultimo slide dos carrosseis) ----------
# recado por tipo de post; a ultima linha sai em amarelo
RECADOS = {
    "alertas": ("SALVA ESSE POST PRA", "NÃO PERDER OS ALERTAS.", "VALEU DEMAIS!"),
    "herois": ("SEU APOIO ME AJUDA A AVISAR", "SOBRE CADA LOJA DE HERÓIS.", "VALEU DEMAIS!"),   # heroi se compra com ouro: codigo nao vale
    "loja": ("SALVA ESSE POST E", "USE O CÓDIGO ANTES.", "VALEU DEMAIS!"),
}


def banner_codigo(fundo, tela, tipo="alertas", foco=0.5, rodape=None, stories=False):
    """Arte oficial em cima, titulo de capa por cima dela e a tela do codigo embaixo.
    stories=True: 1080x1920 tela cheia; a arte cresce e tudo desce, longe das bordas que o Instagram cobre."""
    H = 1920 if stories else 1350                                     # (vale so aqui dentro)
    dy = 370 if stories else 0                                        # quanto o conteudo desce no Story
    alto = 1080 + dy                                                  # altura da arte
    esc = max(W / fundo.width, alto / fundo.height)
    a = fundo.convert("RGB").resize((round(fundo.width * esc), round(fundo.height * esc)), Image.LANCZOS)
    x = min(max(round(a.width * foco - W / 2), 0), a.width - W)
    a = a.crop((x, 0, x + W, alto)).filter(ImageFilter.UnsharpMask(1.6, 60, 2))
    r, g, b = a.crop((0, alto - 320, W, alto)).resize((1, 1), Image.BOX).getpixel((0, 0))
    matiz, luz_, sat = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)     # tom escuro tirado da propria arte
    tom = lambda l, s_: tuple(round(c * 255) for c in colorsys.hls_to_rgb(matiz, l, s_))
    base = tom(0.085, min(0.75, sat + 0.2))

    im = Image.new("RGBA", (W, H), base + (255,))
    im.paste(a, (0, 0))
    some = Image.new("L", (1, alto - 560))
    some.putdata([round(255 * min(1.0, (i / (alto - 640)) ** 1.5)) for i in range(alto - 560)])
    veu = Image.new("RGBA", (W, alto - 560), base + (0,))
    veu.putalpha(some.resize((W, alto - 560)))
    im.alpha_composite(veu, (0, 560))
    topo = vertical(W, 230, (0, 0, 0), (0, 0, 0))                     # sombra leve para a logo
    topo.putalpha(Image.linear_gradient("L").rotate(180).resize((W, 230)).point(lambda v: v // 2))
    im.alpha_composite(topo)

    def gigante(texto, tam, y, de, ate):                              # titulo em degrade, com sombra
        while titulo(tam).getlength(texto) > W - 70:
            tam -= 4
        m = Image.new("L", (W, H))
        ImageDraw.Draw(m).text((W / 2, y), texto, font=titulo(tam), fill=255, anchor="mm")
        sombra = Image.new("RGBA", (W, H))
        sombra.paste((0, 0, 0, 215), (0, 10), m)
        im.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(14)))
        x0, y0, x1, y1 = m.getbbox()
        cores = Image.new("RGBA", (W, H), de + (255,))
        cores.paste(vertical(x1 - x0, y1 - y0, de, ate), (x0, y0))
        cores.putalpha(m)
        im.alpha_composite(cores)

    gigante("USE O CÓDIGO", 120, 800 + dy, BRANCO, (230, 232, 244))
    gigante("LORIVAS", 270, 970 + dy, marca.DESTAQUE, (255, 164, 24))

    t = tela.convert("RGB")                                           # tela do jogo, no tom da arte
    t = ImageOps.colorize(t.convert("L"), black=(0, 0, 0), white=BRANCO, mid=tom(0.42, 0.6), midpoint=90).convert("RGBA")
    t = t.resize((360, round(t.height * 360 / t.width)), Image.LANCZOS)
    m = Image.new("L", t.size)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, t.width - 1, t.height - 1], 16, fill=255)
    t.putalpha(m)
    ImageDraw.Draw(t).rounded_rectangle([0, 0, t.width - 1, t.height - 1], 16, outline=(235, 235, 245), width=2)
    y = 1094 + dy
    marca.sombra_de(im, t, 40, y, forca=0.7, desfoque=22, desce=12)
    im.alpha_composite(t, (40, y))

    d = ImageDraw.Draw(im)
    linhas = RECADOS.get(tipo, RECADOS["alertas"])
    esquerda = 40 + 360 + 36
    tam = 52
    while max(titulo(tam).getlength(l) for l in linhas) > W - esquerda - 34:
        tam -= 2
    meio = y + t.height / 2
    for i, texto in enumerate(linhas):
        escrever(d, (esquerda, meio + (i - 1) * (tam + 16)), texto, titulo(tam),
                 marca.DESTAQUE if i == 2 else BRANCO, "lm", 4)

    ly = 150 if stories else 30                                        # no Story a logo fica abaixo da barra do app
    lg = logo(200, 105)
    marca.sombra_de(im, lg, 34, ly)
    im.alpha_composite(lg, (34, ly))
    escrever(d, (W / 2, H - (230 if stories else 20)), rodape or "Usou o código? Manda o print no grupo no Telegram (link na bio)   •   #EpicPartner",
             letra(27, "BarlowSemiCondensed-SemiBold"), BRANCO, "mm", 2)
    return jpg(im)
