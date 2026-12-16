"""Loja no formato novo (15/12/2026), desenhada com as cores, fundos e artes da propria Epic.

Ordem no grupo: loja completa (foto e arquivo em alta), um banner por colecao que CHEGOU no dia
(um por pacotao grande) e "Tambem chegou" com os itens novos das colecoes que ja estavam.
A mensagem final com botao continua em loja.py.

Teste sem enviar:  python robos/loja_nova.py <pasta>
"""
import io, json, os, sys, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import loja, marca
from padroes import padrao

URL_SECOES = "https://fortnitecontent-website-prod07.ol.epicgames.com/content/api/pages/fortnite-game/mp-item-shop?lang=pt-BR"
TIPOS = ("brItems", "tracks", "instruments", "cars", "legoKits")
W, H, M, G, AREA = 2000, 1350, 30, 19, 1257      # banner deitado: quadros a esquerda, coluna a direita
CX = 1645                                        # meio da coluna da direita
MAX_BANNERS = 14                                 # o que passar disso vai para o "Tambem chegou"
MAX_QUADRO = 22                                  # ofertas por banner de colecao
MAX_SOLTOS = 42                                  # ofertas por imagem do "Tambem chegou"
AZUL_ESCURO = (10, 42, 102)
CREME = (255, 221, 125)

_cache = {}
_dados = []          # ofertas com secao
_so = {}             # id do item -> oferta que vende so ele


# ---------- imagens ----------
def baixa(u):
    if u not in _cache:
        im = loja.baixar(u)
        if im is None:
            print("imagem indisponivel:", u)
            im = Image.new("RGBA", (8, 8))
        elif max(im.size) > 1600:
            im.thumbnail((1600, 1600), Image.LANCZOS)
        _cache[u] = im
    return _cache[u]


def apara(im):
    alfa = im.getchannel("A")
    caixa = alfa.point(lambda v: 255 if v > 12 else 0).getbbox()
    if caixa == (0, 0) + im.size:          # nevoa quase invisivel na tela toda: senao o boneco encolhe
        im = im.copy()
        im.putalpha(alfa.point(lambda v: v if v > 48 else 0))      # apaga a nevoa
        caixa = im.getchannel("A").getbbox()
    return im.crop(caixa)


def abre(nome):
    return apara(Image.open(os.path.join(loja.PASTA, nome)).convert("RGBA"))


def cabe(im, w, h):
    k = min(w / im.width, h / im.height)
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)


def F(tam):
    f = ImageFont.truetype(os.path.join(loja.PASTA, "Figtree.ttf"), tam)
    f.set_variation_by_name("Bold")
    return f


def pinta(alfa, cor):
    im = Image.new("RGBA", alfa.size, cor + (0,))
    im.putalpha(alfa)
    return im


def poe(tela, im, cx, cy, forca=100):
    """Cola a imagem centrada em (cx, cy) com uma sombra curta."""
    cam = Image.new("RGBA", tela.size)
    cam.paste(im, (round(cx - im.width / 2), round(cy - im.height / 2)))      # sem mascara: a borda nao serrilha
    tela.alpha_composite(pinta(cam.getchannel("A").point(lambda v: v * forca // 255), (0, 0, 0))
                         .filter(ImageFilter.GaussianBlur(7)), (0, 6))
    tela.alpha_composite(cam)


def personagem(base, im, cx, cy):
    """Personagem da coluna: sombra projetada (larga e deslocada) + sombra curta junto ao corpo."""
    cam = Image.new("RGBA", base.size)
    cam.paste(im, (round(cx - im.width / 2), round(cy - im.height / 2)))      # sem mascara: a borda nao serrilha
    al = cam.getchannel("A")
    longe = pinta(al.point(lambda v: v * 100 // 255), (45, 6, 35)).filter(ImageFilter.GaussianBlur(20))
    base.alpha_composite(longe.crop((34, 0, longe.width, longe.height - 18)), (0, 18))
    base.alpha_composite(pinta(al.point(lambda v: v * 85 // 255), (30, 4, 25)).filter(ImageFilter.GaussianBlur(6)), (0, 3))
    base.alpha_composite(cam)


def cor_da_logo(im):
    """Cor viva e clara que mais aparece na logo da colecao, em tom suave; branco se nao houver."""
    n = Counter()
    for r, g, b, a in im.resize((200, 200)).getdata():
        if a > 220 and 0.3 * r + 0.6 * g + 0.1 * b > 180 and max(r, g, b) - min(r, g, b) > 90:
            n[(r // 24, g // 24, b // 24)] += 1
    if sum(n.values()) < 300:
        return (255, 255, 255)
    return tuple(int(min(255, v * 24 + 12) * 0.6 + 255 * 0.4) for v in n.most_common(1)[0][0])


def azul(w, h):
    m = Image.new("L", (200, 135))
    for y in range(135):
        for x in range(200):
            m.putpixel((x, y), int(min(1, ((x - 100) ** 2 / 100 ** 2 + (y - 67) ** 2 / 67 ** 2) ** 0.5 / 1.25) * 255))
    return Image.composite(Image.new("RGBA", (w, h), (0, 62, 216, 255)), Image.new("RGBA", (w, h), (0, 178, 250, 255)),
                           m.resize((w, h), Image.BICUBIC))


def jpg(im, qualidade=93):
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=qualidade, subsampling=0)
    return buf.getvalue()


# ---------- ofertas ----------
def itens(e):
    return [i for k in TIPOS for i in (e.get(k) or [])]


def grande(e):
    return bool(e.get("bundle")) and len(itens(e)) > 3


def nome(e):
    return (e.get("bundle") or {}).get("name") or itens(e)[0].get("name") or itens(e)[0].get("title") or ""


def secao(e):
    return ((e.get("layout") or {}).get("name") or "Itens avulsos").strip()


def tipo(i):
    return (i.get("type") or {}).get("value")


def skin(i):
    return tipo(i) in ("outfit", "sidekick")


def icone(i):
    im = i.get("images") or {}
    return i.get("albumArt") or im.get("icon") or im.get("smallIcon") or im.get("large") or im.get("small")


def foto(i):
    im = i.get("images") or {}
    u = i.get("albumArt") or im.get("featured") or im.get("large") or im.get("icon") or im.get("small")
    return apara(esfuma(baixa(u)) if "/cars/" in (u or "") else baixa(u))      # arte de carro vem cortada do lado


def artes(e, marca_produto="Product.BR"):
    return [r["image"] for r in ((e.get("newDisplayAsset") or {}).get("renderImages") or [])
            if r.get("productTag") == marca_produto]


def esfuma(im):
    """Arte da Epic cortada no topo ou nos lados: a borda reta some aos poucos (embaixo o quadro ja cobre)."""
    alfa = im.getchannel("A")
    caixa = alfa.point(lambda v: 255 if v > 48 else 0).getbbox()
    if not caixa:
        return im
    w, h, n = im.width, im.height, max(2, im.width // 9)
    cortes = (caixa[1] <= 8, caixa[0] <= 8, caixa[2] >= w - 8)          # topo, esquerda, direita
    if not any(cortes):
        return im
    subida = [int(255 * min(1, k / n) ** 1.4) for k in range(max(w, h))]
    passo = Image.new("L", (1, h))
    passo.putdata(subida[:h])
    lado = Image.new("L", (w, 1))
    lado.putdata(subida[:w])
    mascaras = (passo.resize((w, h)), lado.resize((w, h)), lado.transpose(Image.FLIP_LEFT_RIGHT).resize((w, h)))
    for cortou, m in zip(cortes, mascaras):
        if cortou:
            alfa = ImageChops.multiply(alfa, m)
    im = im.copy()
    im.putalpha(alfa)
    return im


def renders(e, marca_produto="Product.BR"):
    return [apara(esfuma(baixa(u))) for u in artes(e, marca_produto)]


def cena(e):
    """Carro: a arte oficial e uma cena com o carro (os itens da lista sao so os adesivos). Bordas esfumadas."""
    u = artes(e) if e.get("cars") else []
    if not u:
        return None
    im = baixa(u[0])
    caixa = im.getchannel("A").point(lambda v: 255 if v > 48 else 0).getbbox()
    if not caixa:
        return None
    im = im.crop(caixa)
    alfa = im.getchannel("A")
    if sum(alfa.histogram()[200:]) < 0.9 * im.width * im.height:     # recortada: segue a regra normal
        return None
    n = im.height // 7
    some = Image.new("L", (1, im.height))
    some.putdata([int(255 * min(1, min(y, im.height - 1 - y) / n)) for y in range(im.height)])
    lado = Image.new("L", (im.width, 1))
    lado.putdata([int(255 * min(1, min(x, im.width - 1 - x) / n)) for x in range(im.width)])
    im = im.copy()
    im.putalpha(ImageChops.multiply(ImageChops.multiply(alfa, some.resize(im.size)), lado.resize(im.size)))
    return im


def cortada(e):
    """A arte da loja que termina na borda de baixo (pernas cortadas) precisa encostar no fim do quadro."""
    u = artes(e) if e else []
    if not u:
        return False
    im = baixa(u[0])
    caixa = im.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox()
    return bool(caixa) and caixa[3] >= im.height - 3


def sozinha(i):
    """A oferta que vende o item fora do pacotao (a arte dela e a que melhor() usa)."""
    cand = sorted([e for e in _dados if itens(e)[0]["id"] == i["id"] and not grande(e)], key=lambda e: len(itens(e)))
    return next((e for e in cand if artes(e)), None)


def melhor(i):
    """A melhor arte do item: a da loja (oferta individual) ou a do catalogo."""
    cand = sorted([e for e in _dados if itens(e)[0]["id"] == i["id"] and not grande(e)], key=lambda e: len(itens(e)))
    for e in cand:
        r = renders(e)
        if r:
            return r[0]
    return foto(i)


def lego(e):
    r = renders(e, "Product.Juno")
    if r:
        return r[0]
    im = itens(e)[0].get("images") or {}
    return apara(baixa(im["lego"]["large"])) if (im.get("lego") or {}).get("large") else None


def ordem(e):
    """Mesma ordem da loja do jogo."""
    try:
        linha = int(e["layoutId"].split(".")[1])
    except (KeyError, IndexError, ValueError):
        linha = 0
    return (-linha, -(e.get("sortPriority") or 0))


def largura(e):
    """Quantas colunas o quadro ocupa (de 6)."""
    if grande(e):
        return 6
    i = itens(e)[0]
    if e.get("bundle"):
        return 2
    if skin(i) and ((tipo(i) == "sidekick" and e["finalPrice"] >= 1000) or artes(e, "Product.Juno")):
        return 2
    if e.get("tileSize") == "Size_3_x_1":
        return 3
    return 1


def hexa(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def quebra(texto, f, maximo):
    linhas, atual = [], ""
    for p in texto.split():
        if atual and f.getlength(atual + " " + p) > maximo:
            linhas.append(atual)
            atual = p
        else:
            atual = (atual + " " + p).strip()
    linhas.append(atual)
    return linhas


# ---------- quadro ----------
def cartao(e, w, h):
    co = e["colors"]
    c1, c3 = hexa(co["color1"]), hexa(co["color3"])
    fundo_texto = hexa(co.get("textBackgroundColor") or co["color3"])
    cor = tuple(int(c1[i] * 0.55 + c3[i] * 0.45) for i in range(3))
    c = Image.new("RGBA", (w, h), cor + (255,))
    padrao(c, e.get("tileBackgroundMaterial"), nome(e))
    its = itens(e)
    f = F(26)
    nm = nome(e).split(" (")[0]
    ls = quebra(nm, f, w - 20)
    while (len(ls) > 3 or max(f.getlength(x) for x in ls) > w - 18) and f.size > 16:
        f = F(f.size - 1)
        ls = quebra(nm, f, w - 20)
    topo = h - 44 - len(ls) * int(f.size * 1.12)

    carro = cena(e)
    if carro is not None:                                       # o carro inteiro, na largura do quadro
        k = cabe(carro, w, topo - 8)
        fundo = carro.convert("RGB").resize((w, h)).filter(ImageFilter.GaussianBlur(60))      # sem caixa em volta
        c.alpha_composite(fundo.convert("RGBA"))
        c.alpha_composite(k, ((w - k.width) // 2, max(0, (topo - k.height) // 2)))
    elif e.get("bundle") and w < h * 1.1 and (w < 600 or any(skin(x) for x in its)):             # pacotao: skin grande e o que vem junto ao lado (senao parece a skin avulsa)
        i = next((x for x in its if skin(x)), its[0])
        vistos, junto = {icone(i)}, []
        for x in its:
            if icone(x) and icone(x) not in vistos and len(junto) < 3:
                vistos.add(icone(x))
                junto.append(x)
        largo = bool(junto) and w >= 300
        cx = w * 0.36 if largo else w / 2
        im = melhor(i)
        if skin(i) and cortada(sozinha(i)):
            p = cabe(im, int(w * (1.1 if largo else 1.6)), int(h * 0.95))
            poe(c, p, cx, h - p.height / 2)
        elif skin(i):
            poe(c, cabe(im, int(w * 0.68) if largo else w - 12, h - 16), cx, h / 2 + 4)
        else:
            poe(c, cabe(im, int(w * 0.64) if largo else w - 24, topo - 16), cx, topo / 2 + 4)
        if largo:
            alto = (topo - 24) / 3
            for n, x in enumerate(junto):
                poe(c, cabe(melhor(x), int(w * 0.32), int(alto * 0.9)), w * 0.81, 16 + alto * n + alto / 2)
    elif grande(e):                                 # pacotao: itens em 2 linhas a esquerda, personagens grandes a direita
        sk = [i for i in its if skin(i)]
        outros = [i for i in its if not skin(i)]
        lw = int(w * {1: 0.44, 2: 0.27}.get(len(sk), 0.54 / max(1, len(sk))))
        x0 = w - len(sk) * lw - 12
        for n, i in enumerate(sk):
            p = cabe(melhor(i), int(lw * 1.1), h - 16)
            poe(c, p, x0 + n * lw + lw / 2, h - p.height / 2 if cortada(sozinha(i)) else h / 2 + 4)
        lin = 2 if len(outros) > 2 else 1
        porl = -(-len(outros) // lin)
        cw = (x0 - 24) / max(1, porl)
        ch = (h - 100) / lin
        for n, i in enumerate(outros):
            poe(c, cabe(melhor(i), int(cw * 0.92), int(ch * 0.94)),
                14 + (n % porl) * cw + cw / 2, 8 + (n // porl) * ch + ch / 2)
    elif skin(its[0]):                              # so a skin, grande (sem LEGO nem acessorios por cima)
        r = renders(e) or [foto(its[0])]
        lg = lego(e)
        extras = [melhor(i) for i in its[1:2] if not skin(i)] + ([lg] if lg else [])
        if w > h * 1.1 and extras:
            if cortada(e):
                p = cabe(r[0], int(w * 0.70), int(h * 0.95))
                poe(c, p, w * 0.34, h - p.height / 2)
            else:
                poe(c, cabe(r[0], int(w * 0.62), h - 16), w * 0.34, h / 2 + 4)
            for n, im in enumerate(extras):
                alto = h * (0.72 / len(extras))
                poe(c, cabe(im, int(w * 0.30), int(alto * 0.94)), w * 0.82, 10 + alto * n + alto / 2)
        elif cortada(e):
            p = cabe(r[0], int(w * 1.6), int(h * 0.95))
            poe(c, p, w / 2, h - p.height / 2)
        else:
            poe(c, cabe(r[0], w - 12, h - 16), w / 2, h / 2 + 4)
    else:
        r = (renders(e) or [foto(its[0])])[:2]
        if len(r) == 1:
            poe(c, cabe(r[0], w - 24, topo - 16), w / 2, topo / 2 + 4)
        elif w > 260:
            for n, im in enumerate(r):
                poe(c, cabe(im, int(w * 0.46), topo - 20), w * (0.27 + 0.46 * n), topo / 2 + 4)
        else:
            for n, im in enumerate(r):
                poe(c, cabe(im, int(w * 0.8), int((topo - 12) * 0.56)), w * (0.45 + 0.1 * n), 8 + (topo - 12) * (0.27 + 0.46 * n))

    fade = Image.new("L", (1, h), 0)
    ini = h - 135
    for y in range(h):
        fade.putpixel((0, y), 0 if y < ini else int(235 * min(1, (y - ini) / 105)))
    c.alpha_composite(pinta(fade.resize((w, h)), fundo_texto))
    brilho = Image.new("RGBA", (w, h))
    ImageDraw.Draw(brilho).rounded_rectangle([0, 0, w - 1, h - 1], 20, outline=c1 + (190,), width=10)
    c.alpha_composite(brilho.filter(ImageFilter.GaussianBlur(7)))

    d = ImageDraw.Draw(c)
    y = h - 42 - (len(ls) - 1) * int(f.size * 1.12)
    for n, x in enumerate(ls):
        d.text((11, y + n * int(f.size * 1.12)), x, font=f, fill="white", anchor="lm")
    q, raio = 4, 9                                  # bolinha branca com o V
    bola = Image.new("RGBA", (2 * raio * q, 2 * raio * q))
    bd = ImageDraw.Draw(bola)
    bd.ellipse([0, 0, 2 * raio * q - 1, 2 * raio * q - 1], fill="white")
    bd.text((raio * q, raio * q), "V", font=F(int(raio * 1.5 * q)), fill=fundo_texto, anchor="mm")
    py = h - 17
    c.alpha_composite(bola.resize((2 * raio, 2 * raio), Image.LANCZOS), (11, py - raio))
    fp, px = F(20), 35
    preco = loja.preco(e["finalPrice"])
    d.text((px, py), preco, font=fp, fill="white", anchor="lm")
    px += fp.getlength(preco) + 9
    if e["regularPrice"] > e["finalPrice"]:
        cheio = loja.preco(e["regularPrice"])
        d.text((px, py), cheio, font=fp, fill=(170, 185, 195), anchor="lm")
        d.line([(px - 3, py), (px + fp.getlength(cheio) + 3, py)], fill=(170, 185, 195), width=2)
    mascara = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, w - 1, h - 1], 20, fill=255)
    c.putalpha(mascara)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 20, outline=c1 + (255,), width=4)
    return c


# ---------- montagem do banner ----------
def empacota(seq, colunas):
    """Distribui (oferta, largura) em fileiras, sem deixar buraco."""
    linhas, atual, soma = [], [], 0
    seq = list(seq)
    while seq:
        k = next((n for n, (_, w) in enumerate(seq) if soma + w <= colunas), None)
        if k is None:
            linhas.append(atual)
            atual, soma = [], 0
            continue
        atual.append(seq.pop(k))
        soma += atual[-1][1]
    if atual:
        linhas.append(atual)
    # ultima linha quase vazia: puxa quadros da de cima, para ninguem ficar sozinho e gigante
    while (len(linhas) > 1 and len(linhas[-2]) > len(linhas[-1]) + 1
           and sum(w for _, w in linhas[-1]) + linhas[-2][-1][1] <= colunas):
        linhas[-1].insert(0, linhas[-2].pop())
    for lin in linhas:
        falta, n = colunas - sum(w for _, w in lin), 0
        while falta > 0:
            e, w = lin[n % len(lin)]
            lin[n % len(lin)] = (e, w + 1)
            falta -= 1
            n += 1
    return linhas


def grade(g):
    pac = g[0] if grande(g[0]) else None
    resto = sorted([e for e in g if e is not pac], key=ordem)
    if pac:                                   # como no jogo: as skins do pacotao ao lado dele, o resto embaixo
        dele = {i["id"] for i in itens(pac) if tipo(i) == "outfit"}
        lado = [e for e in resto if itens(e)[0]["id"] in dele]
        baixo = [e for e in resto if e not in lado]
        if len(lado) >= 2:
            env = [e for e in baixo if tipo(itens(e)[0]) == "wrap"]
            miudos = [e for e in baixo if e not in env]
            if len(env) < 2:
                miudos, env = miudos + env, []
            linhas = [[(pac, 6)]]
            for grupo, por_linha in ((lado, 3), (miudos, 6), (env, 4)):
                n = -(-len(grupo) // por_linha)
                for k in range(n):
                    lin = grupo[k * len(grupo) // n:(k + 1) * len(grupo) // n]
                    linhas.append([(e, 6 / len(lin)) for e in lin])
            return linhas, 6
        if lado and baixo:
            colunas = max(4, min(6, sum(min(largura(e), 3) for e in baixo)))
            topo = [(pac, colunas - len(lado))] + [(e, 1) for e in lado]
            return [topo] + empacota([(e, min(largura(e), 3)) for e in baixo], colunas), colunas
    seq = [(e, 3 if grande(e) else min(largura(e), 3)) for e in resto]
    seq.sort(key=lambda p: (p[1] == 3, -(p[1] == 2)))
    unid = sum(w for _, w in seq)
    colunas = 6 if pac or unid > 12 else max(3, -(-unid // 2))
    if not pac and len(resto) <= 8:
        colunas = max(1 if len(resto) == 1 else 2, -(-len(resto) // 2))
        seq = [(e, 1) for e in resto]
    linhas = empacota(seq, colunas)
    if pac:
        linhas = [[(pac, colunas)]] + linhas
    return linhas, colunas


def desenha_grade(base, linhas, colunas):
    col = (AREA - (colunas - 1) * G) / colunas
    alt = (H - 58 - (len(linhas) - 1) * G) / len(linhas)
    y = 29
    for lin in linhas:
        x = M
        for e, l in lin:
            w = round(l * col + (l - 1) * G)
            c = cartao(e, w, round(alt))
            px, py = round(x), round(y)
            sh = Image.new("RGBA", (w + 40, round(alt) + 40))
            sh.paste(pinta(c.getchannel("A").point(lambda v: v * 120 // 255), (0, 0, 0)), (20, 20))
            base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)), (max(0, px - 20), max(0, py - 14)))
            base.alpha_composite(c, (px, py))
            x += w + G
        y += alt + G


def traco(base, y, cor):
    """Risco curto que separa os blocos da coluna."""
    ImageDraw.Draw(base).rounded_rectangle([CX - 125, y, CX + 125, y + 10], 4, fill=cor)
    return y + 30


def titulo(base, co, logo):
    """A palavra FORTNITE pintada nas cores da colecao, com o traco embaixo."""
    c2, c3 = hexa(co["color2"]), hexa(co["color3"])
    claro = 0.3 * c2[0] + 0.6 * c2[1] + 0.1 * c2[2] > 150
    frente = c2 if claro else (cor_da_logo(logo) if logo is not None else (255, 255, 255))
    al = abre("fn_logo.png").getchannel("A")
    al = al.resize((560, round(al.height * 560 / al.width)), Image.LANCZOS)
    fx, fy = CX - 280, 52
    base.alpha_composite(pinta(al.point(lambda v: v // 2), (0, 0, 0)).filter(ImageFilter.GaussianBlur(2)), (fx + 4, fy + 12))
    base.alpha_composite(pinta(al, c3), (fx, fy + 8))
    base.alpha_composite(pinta(al, frente), (fx, fy))
    return traco(base, fy + al.height + 28, frente), frente


def escrito(d, xy, texto, f, cor, relevo=8, ancora="ma"):
    """Titulo com sombra e espessura (nada de letra chapada)."""
    x, y = xy
    relevo = min(relevo, max(3, f.size // 14))          # letra pequena com relevo fundo fica borrada
    d.text((x + 3, y + relevo + 4), texto, font=f, fill=(0, 0, 0), anchor=ancora)
    for k in range(relevo, 0, -1):
        d.text((x, y + k), texto, font=f, fill=AZUL_ESCURO, anchor=ancora)
    d.text((x, y), texto, font=f, fill=cor, anchor=ancora)


def nome_arte(base, y, nm):
    """Nome da colecao limpo, como no jogo: letra larga e inclinada, branca e lisa, linhas do mesmo tamanho."""
    def larga(tam):
        f = ImageFont.truetype(os.path.join(loja.PASTA, "Archivo-Italic.ttf"), tam)
        f.set_variation_by_axes([850, 118])                  # peso, largura
        return f

    base_f, largo = larga(100), 600
    linhas = quebra(nm.upper(), base_f, largo)
    while len(linhas) > 3:                    # nome comprido: no maximo tres linhas, a skin precisa de espaco
        largo += 40
        linhas = quebra(nm.upper(), base_f, largo)
    f = larga(min(78, int(100 * 510 / max(base_f.getlength(x) for x in linhas))))
    passo = int(f.size * 1.02)
    cam = Image.new("L", base.size)
    d = ImageDraw.Draw(cam)
    for n, linha in enumerate(linhas):
        d.text((CX, y + n * passo + passo / 2), linha, font=f, fill=255, anchor="mm")
    sombra = pinta(cam.point(lambda v: v * 60 // 255), (0, 0, 0)).filter(ImageFilter.GaussianBlur(6))
    base.alpha_composite(sombra, (0, 4))
    base.alpha_composite(pinta(cam, (255, 255, 255)))
    return y + passo * len(linhas) + 26


def leque(base, ofertas, y0):
    """Colecao sem skin: ate tres itens dela, grandes, no lugar do personagem."""
    vistos, arts = set(), []
    for i in (i for e in ofertas for i in itens(e)):
        if icone(i) and icone(i) not in vistos:
            vistos.add(icone(i))
            arts.append(melhor(i))
        if len(arts) == 3:
            break
    esp, cy = H - y0, y0 + (H - y0) / 2
    lugares = [(-150, -esp * 0.17, 370, 14), (160, -esp * 0.02, 370, -14), (-20, esp * 0.17, 500, 4)]
    for im, (dx, dy, lado, giro) in zip(arts[1:] + arts[:1], lugares[-len(arts):]):
        im = apara(cabe(im, lado, int(esp * 0.62)).rotate(giro, Image.BICUBIC, expand=True))
        personagem(base, im, CX + dx, cy + dy)


def busto(im, f):
    if im.height / im.width > 1.3:
        im = apara(im.crop((0, 0, im.width, int(im.height * f))))
    return im


def perto(im, alt, larg):
    k = min(alt / im.height, larg / im.width)
    return im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)


def coluna(base, chars, y0):
    """Uma skin so, grande, embaixo da logo (duas ou tres se atropelavam)."""
    if not chars:
        return
    quem = sorted(chars, key=lambda i: tipo(i) != "outfit")[0]
    im = perto(busto(melhor(quem), 0.52), H - y0 - 6, 690)
    personagem(base, im, CX, H - im.height / 2)


def fecha(base):
    ImageDraw.Draw(base).text((W - 22, H - 14), "#EpicPartner", font=F(21), fill="white", anchor="rm",
                              stroke_width=2, stroke_fill=(0, 0, 0))
    return jpg(base, 95)


def personagens(ofertas):
    vistos, out = set(), []
    for e in ofertas:
        for i in itens(e):
            if skin(i) and i["id"] not in vistos:
                vistos.add(i["id"])
                out.append(i)
    return out


def logo_lorivas(base, y):
    lv = cabe(abre("logo.png"), 400, 180)
    poe(base, lv, CX, y + lv.height / 2, 130)
    return y + lv.height + 6


def banner(g, nm, fundo):
    if fundo:
        bg = baixa(fundo)
        k = max(H / bg.height, W / bg.width)
        base = bg.resize((round(bg.width * k), round(bg.height * k)), Image.LANCZOS).crop((0, 0, W, H))
        if bg.width < 100:                                       # nao baixou: fundo da marca
            base = azul(W, H)
    else:
        base = azul(W, H)
    desenha_grade(base, *grade(g))
    arq = marca.arquivo_da_parceria(nm)
    logo = apara(Image.open(arq).convert("RGBA")) if arq and os.path.exists(arq) else None
    fundo_pronto, base = base, Image.new("RGBA", (W, H))     # a coluna e desenhada a parte, para poder centralizar
    y, cor = titulo(base, g[0]["colors"], logo)
    if logo is not None:
        lg = cabe(logo, 400, 170)
        poe(base, lg, CX, y + lg.height / 2, 130)
        y += lg.height + 16
    else:
        y = nome_arte(base, y, nm)
    y = logo_lorivas(base, traco(base, y - 4, cor))
    camada, base = base, fundo_pronto
    quem = [i for i in personagens(g[:1]) if tipo(i) == "outfit"] or personagens(g[:1]) or personagens(g)
    carro = not quem and cena(g[0]) is not None            # o carro ja esta grande no quadro: so centraliza o nome
    desce = (H - y - 52) // 2 if carro else 0
    base.alpha_composite(camada.crop((0, 0, W, H - desce)), (0, desce))
    if quem:
        coluna(base, quem, y)
    elif not carro:
        leque(base, g, y)
    return fecha(base)


def grupos_da_colecao(ofertas):
    """Um banner por pacotao grande; cada item vai com o pacote que o contem."""
    pacotes = sorted([e for e in ofertas if grande(e)], key=ordem)
    if not pacotes:
        grupos = [sorted(ofertas, key=ordem)]
    else:
        ids = lambda e: {i["id"] for i in itens(e)}
        grupos = [[p] for p in pacotes]
        for e in ofertas:
            if not grande(e):
                grupos[next((n for n, p in enumerate(pacotes) if ids(e) & ids(p)), 0)].append(e)
    return [g[i:i + MAX_QUADRO] for g in grupos for i in range(0, len(g), MAX_QUADRO)]


def tambem_chegou(ofertas):
    base = azul(W, H)
    seq = [(e, 2 if e.get("bundle") else 1) for e in ofertas]
    total = sum(w for _, w in seq)                       # colunas conforme o total, para nao sobrar um sozinho
    colunas = min(7, max(3, -(-total // max(2, -(-total // 7)))))
    desenha_grade(base, empacota(seq, colunas), colunas)
    y, cor = titulo(base, {"color2": "ffffffff", "color3": "0a2a66ff"}, None)
    y = nome_arte(base, y, "Também chegou")
    y = logo_lorivas(base, traco(base, y - 4, cor))
    coluna(base, [i for i in personagens(ofertas) if tipo(i) == "outfit"], y)
    return fecha(base)


def sem_repetir(ofertas):
    """Cada item uma vez so (a oferta avulsa vale mais que o pacote) e sem as musicas."""
    vistos, fica = set(), []
    for e in sorted(ofertas, key=lambda e: (bool(e.get("bundle")), len(itens(e)), e.get("finalPrice") or 0)):
        i = itens(e)[0]
        if all(x in (e.get("tracks") or []) for x in itens(e)):
            continue
        chaves = {i.get("id"), icone(i), ((i.get("name") or "").strip().lower(), tipo(i))}
        chaves -= {None, ("", None)}
        if chaves & vistos:
            continue
        vistos |= chaves
        fica.append(e)
    return fica


def loja_completa(rotulo):
    """A loja inteira numa imagem grande. Devolve (fotos em duas partes, arquivo em alta)."""
    todos = sorted(sem_repetir(_dados), key=lambda e: ((e.get("layout") or {}).get("index") or 999, secao(e), ordem(e)))
    cols, cel, topo = 12, 360, 360
    lw = 40 + cols * cel
    img = azul(lw, topo + -(-len(todos) // cols) * cel + 40)
    d = ImageDraw.Draw(img)
    lv = cabe(abre("logo.png"), 800, 300)
    poe(img, lv, 70 + lv.width / 2, topo / 2, 130)
    escrito(d, (lw / 2, topo / 2 - 44), "LOJA COMPLETA", F(180), (255, 255, 255), 13, "mm")
    escrito(d, (lw / 2, topo / 2 + 106), rotulo, F(92), CREME, 9, "mm")
    d.text((lw - 70, topo / 2), "#EpicPartner", font=F(64), fill="white", anchor="rm", stroke_width=3, stroke_fill=(0, 0, 0))
    s = cel - 14
    f = F(58)
    f.set_variation_by_name("Black")
    moeda = cabe(abre("vbuck.png"), 58, 58)
    sombra_texto = Image.new("L", (1, s))              # degrade no pe do quadro, sem tarja
    sombra_texto.putdata([int(225 * min(1, max(0, (y - (s - 140)) / 100))) for y in range(s)])
    sombra_texto = pinta(sombra_texto.resize((s, s)), (4, 8, 24))
    mascara = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, s - 1, s - 1], 20, fill=255)
    for k, e in enumerate(todos):
        x, y = 20 + (k % cols) * cel, topo + (k // cols) * cel
        co = e["colors"]
        g = Image.new("RGB", (1, 2))
        g.putdata([hexa(co["color1"]), hexa(co["color3"])])
        c = g.resize((s, s), Image.BICUBIC).convert("RGBA")
        u = icone(itens(e)[0])
        if u:
            ic = cabe(apara(baixa(u)), s, s - 56)
            c.alpha_composite(ic, ((s - ic.width) // 2, (s - 56 - ic.height) // 2))
        c.alpha_composite(sombra_texto)
        cd = ImageDraw.Draw(c)
        preco = loja.preco(e["finalPrice"])
        x0 = (s - moeda.width - 10 - f.getlength(preco)) / 2
        py = s - 40
        xm, xt = round(x0), x0 + moeda.width + 10
        som = Image.new("L", (s, s))                   # sombra funda atras do icone e do numero
        som.paste(moeda.getchannel("A"), (xm, py - moeda.height // 2 + 7))
        ImageDraw.Draw(som).text((xt, py + 7), preco, font=f, fill=255, anchor="lm", stroke_width=3, stroke_fill=255)
        c.alpha_composite(pinta(som.filter(ImageFilter.GaussianBlur(7)).point(lambda v: min(255, v * 13 // 10)), (0, 0, 0)))
        c.alpha_composite(moeda, (xm, py - moeda.height // 2))
        cd.text((xt, py), preco, font=f, fill="white", anchor="lm")
        img.paste(c, (x, y), mascara)
    meio = topo + -(-(-(-len(todos) // cols)) // 2) * cel - 6       # corta entre duas fileiras
    fotos = []                                                      # em duas partes: o Telegram encolhe foto comprida
    for parte in (img.crop((0, 0, lw, meio)), img.crop((0, meio, lw, img.height))):
        parte.thumbnail((2560, 2560), Image.LANCZOS)
        fotos.append(jpg(parte))
    return fotos, jpg(img, 92)


# ---------- tudo ----------
def fundos_da_epic():
    try:
        req = urllib.request.Request(URL_SECOES, headers=loja.UA)
        paginas = json.loads(loja.abrir(req, 60).decode("utf-8"))["shopData"]["sections"]
    except Exception as e:
        print("sem os fundos da Epic (uso o da marca):", e)
        return {}
    out = {}
    for s in paginas:
        u = ((s.get("metadata") or {}).get("background") or {}).get("customTexture")
        if u:
            out.setdefault((s.get("displayName") or "").strip(), u)
    return out


def rotulo_do_dia(dados):
    d = date.fromisoformat(dados["date"][:10])
    return f"{loja.MESES[d.month - 1]} {d.day}"


def montar(dados):
    """Devolve {"data": "DEZ 15", "fotos": [jpg, jpg], "arquivo": jpg, "banners": [(nome, jpg)]}."""
    dia = dados["date"][:10]
    _dados.clear()
    for e in dados["entries"]:
        if itens(e) and (e.get("layout") or {}).get("name"):
            cores = dict(e.get("colors") or {})
            cores.setdefault("color1", "2a6fd6ff")
            cores.setdefault("color3", "0a2a66ff")
            cores.setdefault("color2", cores["color1"])
            _dados.append({**e, "colors": cores})
    if not _dados:
        raise ValueError("loja sem ofertas")
    _so.clear()
    _so.update({itens(e)[0]["id"]: e for e in _dados if len(itens(e)) == 1})

    urls = {icone(itens(e)[0]) for e in _dados} - {None}
    with ThreadPoolExecutor(12) as ex:
        list(ex.map(baixa, urls))

    novo = lambda e: (e.get("inDate") or "")[:10] >= dia
    secoes = {}
    for e in sorted(_dados, key=lambda e: (e["layout"].get("index") or 999)):
        secoes.setdefault(secao(e), []).append(e)
    # banner: so a colecao que chegou inteira hoje (so faixas de musica nao ganha banner)
    chegaram = [n for n, v in secoes.items()
                if all(novo(e) for e in v) and any(e.get("brItems") or e.get("cars") or e.get("legoKits") for e in v)]
    fundos = fundos_da_epic()
    banners, com_banner = [], set()
    for n in chegaram:
        grupos = grupos_da_colecao(secoes[n])
        if len(banners) + len(grupos) > MAX_BANNERS:
            continue
        com_banner.add(n)
        for g in grupos:
            banners.append((n, banner(g, n, fundos.get(n))))
    soltos = [e for n, v in secoes.items() if n not in com_banner for e in v if novo(e)]
    soltos.sort(key=lambda e: (secao(e), ordem(e)))
    for i in range(0, len(soltos), MAX_SOLTOS):
        banners.append(("Também chegou", tambem_chegou(soltos[i:i + MAX_SOLTOS])))
    rotulo = rotulo_do_dia(dados)
    fotos, arquivo = loja_completa(rotulo)
    _cache.clear()
    print(f"loja nova: {len(_dados)} ofertas, {len(com_banner)} colecoes com banner, "
          f"{len(soltos)} em 'Tambem chegou', {len(banners)} banners")
    return {"data": rotulo, "fotos": fotos, "arquivo": arquivo, "banners": banners}


if __name__ == "__main__":
    pasta = sys.argv[1]
    os.makedirs(pasta, exist_ok=True)
    pronto = montar(loja.buscar_loja())
    for n, parte in enumerate(pronto["fotos"], 1):
        open(os.path.join(pasta, f"01_loja_completa_{n}.jpg"), "wb").write(parte)
    open(os.path.join(pasta, "loja_completa_alta.jpg"), "wb").write(pronto["arquivo"])
    for n, (nm, b) in enumerate(pronto["banners"], 2):
        open(os.path.join(pasta, f"{n:02d}_{marca.chave(nm).replace(' ', '_')}.jpg"), "wb").write(b)
