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
    todas = (e.get("newDisplayAsset") or {}).get("renderImages") or []
    achadas = [r["image"] for r in todas if r.get("productTag") == marca_produto]
    if not achadas and marca_produto == "Product.BR" and e.get("cars"):
        # pacote de veiculo (ex.: Onibus de Batalha, 19/12) so tem a cena oficial com outro productTag (DelMar);
        # sem ela os itens sao so adesivos brancos e a arte sai quebrada
        achadas = [r["image"] for r in todas if r.get("image")]
    return achadas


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



SEM_BANNER_TIPOS = {"emote", "wrap", "shoe", "spray", "loadingscreen"}      # so entram na loja completa


def elegivel(e):
    """Oferta que pode ter banner: skin, item de skin, carro ou LEGO. Musica, sapato, envelopamento,
    gesto e danca ficam so na loja completa (regra do dono, 17/12)."""
    its = [i for k in ("brItems", "cars", "legoKits") for i in (e.get(k) or [])]
    return bool(its) and not all(tipo(i) in SEM_BANNER_TIPOS for i in its)


def arte_quebrada(ofertas):
    """True se a colecao so tem adesivos de veiculo (icones brancos) e nenhuma cena oficial, skin ou carro:
    o banner sairia so com uma figura solta, sem os itens (caso do Onibus de Batalha, 19/12)."""
    for e in ofertas:
        its = itens(e)
        if any(skin(i) for i in its) or any(tipo(i) not in ("skin", "wheel", None) for i in (e.get("cars") or [])):
            return False
        if not e.get("cars") or cena(e) is not None:
            return False
    return bool(ofertas)


MAX_LINHAS = 10          # itens escritos na legenda de cada banner


def o_que_entrou(ofertas):
    """[(nome, preco em V-Bucks)] do banner, sem repetir: pacote primeiro, depois do mais caro para o mais barato."""
    vistos, out = set(), []
    for e in sorted(ofertas, key=lambda e: (not e.get("bundle"), -(e.get("finalPrice") or 0))):
        par = (nome(e).strip(), e.get("finalPrice"))
        if par[0] and par[1] is not None and par not in vistos:
            vistos.add(par)
            out.append(par)
    return out


def chegadas(secoes, dia):
    """{colecao: [ofertas novas]} na ordem da loja. Colecao que ja existia entra se tiver item novo; so as
    ofertas novas vao no banner. Colecoes de musica, sapato, envelopamento e gesto/danca ficam de fora."""
    import cartoes                                       # import aqui: cartoes importa este arquivo
    out = {}
    for n, v in secoes.items():
        if cartoes.SEM_BANNER & set(marca.chave(n).split()) or "envelopamento" in marca.chave(n):
            continue
        novas = [e for e in v if (e.get("inDate") or "")[:10] >= dia and elegivel(e)]
        if novas:
            out[n] = novas
    return out


def montar(dados):
    """Devolve {"data": "DEZ 15", "fotos": [jpg, jpg], "arquivo": jpg, "banners": [(nome, jpg)]}."""
    global _ROTULO
    _ROTULO = rotulo_do_dia(dados)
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

    secoes = {}
    for e in sorted(_dados, key=lambda e: (e["layout"].get("index") or 999)):
        secoes.setdefault(secao(e), []).append(e)
    chegaram = chegadas(secoes, dia)
    fundos = fundos_da_epic()
    banners, com_banner, falhas, entrou = [], set(), [], []          # entrou = itens e precos de cada banner
    for n, novas in chegaram.items():                  # toda colecao com item novo, so com o que chegou
        grupos = grupos_da_colecao(novas)
        if len(banners) + len(grupos) > MAX_BANNERS:
            continue
        if arte_quebrada(novas):                       # nao posta arte sem os itens: avisa e segue com o resto
            print("ARTE QUEBRADA (sem os itens), banner nao feito:", n)
            falhas.append(f"{n} (arte sem os itens)")
            continue
        try:
            feitos = [(n, banner(g, n, fundos.get(n))) for g in grupos]
        except Exception as err:
            print("FALHOU o banner de", n, ":", repr(err))
            falhas.append(n)
            continue
        banners += feitos
        entrou += [o_que_entrou(g) for g in grupos]
        com_banner.add(n)
    soltos = [e for n, v in chegaram.items() if n not in com_banner and n not in falhas
              and not arte_quebrada(v) for e in v]
    soltos.sort(key=lambda e: (secao(e), ordem(e)))
    for i in range(0, len(soltos), MAX_SOLTOS):
        try:
            banners.append(("Também chegou", tambem_chegou(soltos[i:i + MAX_SOLTOS])))
            entrou.append(o_que_entrou(soltos[i:i + MAX_SOLTOS]))
        except Exception as err:
            print("FALHOU o Tambem chegou:", repr(err))
            falhas.append("Também chegou")
    rotulo = rotulo_do_dia(dados)
    fotos, arquivo = loja_completa(rotulo)
    _cache.clear()
    print(f"loja nova: {len(_dados)} ofertas, {len(com_banner)} colecoes com banner, "
          f"{len(soltos)} em 'Tambem chegou', {len(banners)} banners")
    return {"data": rotulo, "fotos": fotos, "arquivo": arquivo, "banners": banners, "falhas": falhas,
            "entrou": entrou, "colecoes": list(chegaram)}


# =====================================================================================================
# Acabamento novo (16/12/2026): cartao com area de arte e placa de texto separadas, grade escolhida por
# nota (formato dos quadros) e coluna da direita com data da loja. Os auxiliares acima nao mudam.
# =====================================================================================================
import itertools, math
from PIL import ImageOps

CX = 1665                       # meio da coluna da direita
MG, GAP = 34, 18                # margem e vao da grade
AREA = 1282                     # largura da grade (x de 34 a 1316)
ALTO = H - 2 * MG               # altura da grade
BRANCO = (255, 255, 255)
_ROTULO = ""                    # "DEZ 16", preenchido em montar()


def P(tam, peso="SemiBold"):
    return ImageFont.truetype(os.path.join(loja.PASTA, f"Poppins-{peso}.ttf"), tam)


def anton(tam):
    return ImageFont.truetype(os.path.join(loja.PASTA, "Anton-Regular.ttf"), tam)


def mistura(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def redonda(w, h, r):
    m = Image.new("L", (w * 3, h * 3))
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * 3 - 1, h * 3 - 1], r * 3, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def fundo_radial(w, h, c1, c3):
    """Luz suave no alto do quadro, escurecendo para as bordas; so as cores oficiais do item."""
    centro = mistura(mistura(c1, c3, 0.3), BRANCO, 0.08)
    borda = mistura(mistura(c1, c3, 0.75), (0, 0, 0), 0.28)
    g = Image.radial_gradient("L").resize((w * 2, h * 2), Image.BICUBIC)
    g = g.crop((w // 2, h - int(h * 0.42), w // 2 + w, 2 * h - int(h * 0.42)))
    return ImageOps.colorize(g.point(lambda v: min(255, int(v * 1.2))), centro, borda).convert("RGBA")


def sombra_suave(c, p, x, y, forca=105, desfoque=11, desce=8):
    cam = Image.new("RGBA", c.size)
    cam.paste(p, (x, y))
    c.alpha_composite(pinta(cam.getchannel("A").point(lambda v: v * forca // 255), (0, 0, 0))
                      .filter(ImageFilter.GaussianBlur(desfoque)), (0, desce))
    c.alpha_composite(cam)


def luz(c, cx, cy, rx, ry, alfa=38):
    m = Image.new("L", c.size)
    ImageDraw.Draw(m).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=alfa)
    cam = Image.new("RGBA", c.size, BRANCO + (0,))
    cam.putalpha(m.filter(ImageFilter.GaussianBlur(40)))
    c.alpha_composite(cam)


def toca_fundo(im):
    caixa = im.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox()
    return bool(caixa) and caixa[3] >= im.height - 3


def encaixa(c, im, x0, y0, w, h, base="b", sangra=0, forca=105):
    """Poe a arte dentro da caixa, centrada; base="b" encosta no pe da caixa (pode sangrar por baixo da placa)."""
    im = apara(im)
    k = min(w / im.width, (h + sangra) / im.height)
    p = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    x = round(x0 + (w - p.width) / 2)
    y = round(y0 + h + sangra - p.height) if base == "b" else round(y0 + (h - p.height) / 2)
    sombra_suave(c, p, x, y, forca)
    return p


def poe_skin(c, im, x0, y0, w, h):
    """Skin grande no quadro. Corpo inteiro e quadro curto: corta na cintura/coxa em vez de encolher."""
    cortada_na_arte = toca_fundo(im)
    im = apara(im)
    if im.height > 1.45 * im.width:
        f = min(1.0, max(0.58, h / (im.height * (w / im.width))))
        if f < 0.999:
            im = apara(im.crop((0, 0, im.width, int(im.height * f))))
            cortada_na_arte = True
    encaixa(c, im, x0, y0, w, h, "b", 16 if cortada_na_arte else 0)


def lista_chips(c, imagens, x0, y0, w, h, extra=0, maximo=12):
    """Itens do pacote em casinhas iguais, centradas na area (nada solto, nada cortado)."""
    imagens = list(imagens)
    if len(imagens) > maximo:
        extra += len(imagens) - (maximo - 1)
        imagens = imagens[:maximo - 1]
    total = len(imagens) + (1 if extra else 0)
    if not total:
        return
    g = 10
    cel, cols = max(((min((w - g * (n - 1)) / n, (h - g * (-(-total // n) - 1)) / -(-total // n)), n)
                     for n in range(1, total + 1)), key=lambda t: (round(t[0]), -t[1]))
    cel = int(max(24, min(cel, 200)))
    rows = -(-total // cols)
    oy = y0 + (h - rows * cel - (rows - 1) * g) / 2
    cam = Image.new("RGBA", c.size)
    d = ImageDraw.Draw(cam)
    pos = []
    for i in range(total):
        r, k = divmod(i, cols)
        na_linha = min(cols, total - r * cols)
        x = x0 + (w - na_linha * cel - (na_linha - 1) * g) / 2 + k * (cel + g)
        y = oy + r * (cel + g)
        d.rounded_rectangle([x, y, x + cel, y + cel], int(cel * 0.18), fill=(255, 255, 255, 30))
        pos.append((x, y))
    c.alpha_composite(cam)
    for (x, y), im in zip(pos, imagens):
        p = cabe(apara(im), int(cel * 0.8), int(cel * 0.8))
        sombra_suave(c, p, round(x + (cel - p.width) / 2), round(y + (cel - p.height) / 2), 90, 6, 4)
    if extra:
        x, y = pos[-1]
        ImageDraw.Draw(c).text((x + cel / 2, y + cel / 2), f"+{extra}", font=P(max(20, cel // 3)), fill="white", anchor="mm")


def skins_em_linha(c, skins, x0, y0, w, h):
    n = len(skins)
    escala = {1: [1.0], 2: [1.0, 1.0], 3: [0.93, 1.0, 0.93]}.get(n, [1.0] * n)
    larg = w / n * (1.0 if n == 1 else 1.22)
    ordem = sorted(range(n), key=lambda i: -abs(i - (n - 1) / 2))            # as de fora primeiro, a do meio na frente
    for i in ordem:
        s = escala[i]
        cx = x0 + w * (i + 0.5) / n
        poe_skin(c, melhor(skins[i]), round(cx - larg * s / 2), round(y0 + h * (1 - s)), round(larg * s), round(h * s))


def chips_linha(c, imagens, x0, y0, w, h, extra=0, cel_max=110):
    """Icones numa unica fileira (centrada na caixa); o que nao couber vira "+N"."""
    imagens = list(imagens)
    g = 10
    cel = max(46, min(cel_max, h))
    cabem = max(1, int((w + g) // (cel + g)))
    if len(imagens) + (1 if extra else 0) > cabem:
        extra += len(imagens) - (cabem - 1)
        imagens = imagens[:cabem - 1]
    total = len(imagens) + (1 if extra else 0)
    cel = int(min(cel_max, max(46, (w - g * (total - 1)) / total), h))
    x = x0 + (w - total * cel - (total - 1) * g) / 2
    y = y0 + (h - cel) / 2
    cam = Image.new("RGBA", c.size)
    d = ImageDraw.Draw(cam)
    pos = [(x + k * (cel + g), y) for k in range(total)]
    for px, py in pos:
        d.rounded_rectangle([px, py, px + cel, py + cel], int(cel * 0.18), fill=(255, 255, 255, 34))
    c.alpha_composite(cam)
    for (px, py), im in zip(pos, imagens):
        p = cabe(apara(im), int(cel * 0.8), int(cel * 0.8))
        sombra_suave(c, p, round(px + (cel - p.width) / 2), round(py + (cel - p.height) / 2), 90, 6, 4)
    if extra:
        px, py = pos[-1]
        ImageDraw.Draw(c).text((px + cel / 2, py + cel / 2), f"+{extra}", font=P(max(20, cel // 3)), fill="white", anchor="mm")
    return cel


def chips_coluna(c, imagens, x, y0, h, cel, maximo=3, extra=0):
    """Coluna pequena de icones no canto de cima (nao cobre o pe nem o nome)."""
    imagens = list(imagens)
    if len(imagens) > maximo:
        extra += len(imagens) - (maximo - 1)
        imagens = imagens[:maximo - 1]
    cam = Image.new("RGBA", c.size)
    d = ImageDraw.Draw(cam)
    pos = [(x, y0 + k * (cel + 8)) for k in range(len(imagens) + (1 if extra else 0))]
    for px, py in pos:
        d.rounded_rectangle([px, py, px + cel, py + cel], int(cel * 0.2), fill=(255, 255, 255, 34))
    c.alpha_composite(cam)
    for (px, py), im in zip(pos, imagens):
        p = cabe(apara(im), int(cel * 0.8), int(cel * 0.8))
        sombra_suave(c, p, round(px + (cel - p.width) / 2), round(py + (cel - p.height) / 2), 90, 6, 4)
    if extra:
        px, py = pos[-1]
        ImageDraw.Draw(c).text((px + cel / 2, py + cel / 2), f"+{extra}", font=P(max(18, cel // 3)), fill="white", anchor="mm")


def arte_veiculo(c, e, w, ah):
    """Colecao de veiculo sem a cena pronta: o carro grande (~90% da largura), os outros itens pequenos no canto."""
    its = itens(e)
    carro = melhor(its[0])
    resto, vistos = [], {icone(its[0])}
    for i in its[1:]:
        if icone(i) and icone(i) not in vistos:
            vistos.add(icone(i))
            resto.append(melhor(i))
    cel = int(max(46, min(78, ah * 0.11)))
    luz(c, w * 0.5, ah * 0.5, w * 0.34, ah * 0.3, 40)
    k = cabe(apara(carro), int(w * 0.9), int(ah * 0.8))
    sombra_suave(c, k, (w - k.width) // 2, int((ah - k.height) / 2 + ah * 0.04), 110, 14, 10)
    if resto:
        cols = 2 if len(resto) > 4 else 1
        mx = 12
        per = max(1, int((ah - 24) // (cel + 8)))
        cam = Image.new("RGBA", c.size)
        d = ImageDraw.Draw(cam)
        pos = []
        for n in range(min(len(resto), per * cols, 10)):
            col, r = divmod(n, per)
            pos.append((14 + col * (cel + 8), 14 + r * (cel + 8)))
        for px, py in pos:
            d.rounded_rectangle([px, py, px + cel, py + cel], int(cel * 0.2), fill=(255, 255, 255, 34))
        c.alpha_composite(cam)
        for (px, py), im in zip(pos, resto):
            p = cabe(apara(im), int(cel * 0.8), int(cel * 0.8))
            sombra_suave(c, p, round(px + (cel - p.width) / 2), round(py + (cel - p.height) / 2), 90, 6, 4)
        if len(resto) > len(pos):
            px, py = pos[-1]
            ImageDraw.Draw(c).text((px + cel / 2, py + cel / 2), f"+{len(resto) - len(pos) + 1}", font=P(max(18, cel // 3)), fill="white", anchor="mm")


def arte_pacote(c, e, w, ah):
    its = itens(e)
    skins, ids = [], set()
    for i in its:
        if skin(i) and i["id"] not in ids:
            ids.add(i["id"])
            skins.append(i)
    outros, ic = [], set()
    for i in its:
        if not skin(i) and icone(i) and icone(i) not in ic:
            ic.add(icone(i))
            outros.append(i)
    pad = 16
    if skins:
        luz(c, w * (0.7 if outros else 0.5), ah * 0.5, w * 0.3, ah * 0.4, 34)
    if not skins and e.get("cars"):
        arte_veiculo(c, e, w, ah)
    elif not skins:
        lista_chips(c, [melhor(i) for i in outros], pad, pad, w - 2 * pad, ah - pad)
    elif not outros:
        skins_em_linha(c, skins, pad, 8, w - 2 * pad, ah - 8)
    elif w >= ah * 1.25:                                       # largo: itens a esquerda, skins a direita
        fi = 0.42 if w < 700 else 0.40                        # icones em uma fileira; as skins ficam com o resto
        chips_linha(c, [melhor(i) for i in outros], pad, pad, w * fi - 1.5 * pad, ah - 2 * pad, cel_max=int(max(56, min(96, ah * 0.28))))
        skins_em_linha(c, skins, w * fi, 8, w * (1 - fi) - pad, ah - 8)
    else:                                                      # alto: skins em cima, itens numa faixa embaixo
        cel = int(max(40, min(58, w * 0.2)))                  # icones pequenos no canto de cima, longe do pe e do nome
        skins_em_linha(c, skins, pad, 8, w - cel - 3 * pad, ah - 8)
        chips_coluna(c, [melhor(i) for i in outros], w - cel - pad, pad, ah, cel)


def arte_do_cartao(c, e, w, h, ah):
    its = itens(e)
    carro = cena(e)
    if carro is None and e.get("cars") and not any(skin(i) for i in its) and len(its) > 1:
        arte_veiculo(c, e, w, ah)
    elif carro is not None:                                      # o carro inteiro, sobre ele mesmo desfocado
        c.alpha_composite(carro.convert("RGB").resize((w, h)).filter(ImageFilter.GaussianBlur(60)).convert("RGBA"))
        k = cabe(carro, w - 24, ah - 16)
        c.alpha_composite(k, ((w - k.width) // 2, max(0, (ah - k.height) // 2)))
    elif grande(e) or (e.get("bundle") and len(its) > 1):
        arte_pacote(c, e, w, ah)
    elif skin(its[0]):
        r = renders(e) or [foto(its[0])]
        lg = lego(e)
        extras = [melhor(i) for i in its[1:2] if not skin(i)] + ([lg] if lg else [])
        if w >= max(360, ah * 1.2) and extras:
            luz(c, w * 0.34, ah * 0.5, w * 0.3, ah * 0.4, 34)
            poe_skin(c, r[0], 8, 8, int(w * 0.62), ah - 8)
            lista_chips(c, extras, int(w * 0.66), 14, int(w * 0.31), ah - 28)
        else:
            if w >= 500:
                luz(c, w / 2, ah * 0.5, w * 0.28, ah * 0.4, 36)
            poe_skin(c, r[0], 6, 8, w - 12, ah - 8)
    else:
        r = (renders(e) or [foto(its[0])])[:2]
        if len(r) == 1:
            encaixa(c, r[0], 14, 14, w - 28, ah - 24, "c")
        elif w > 260:
            for n, im in enumerate(r):
                encaixa(c, im, 12 + n * (w - 24) // 2, 14, (w - 24) // 2 - 4, ah - 24, "c")
        else:
            for n, im in enumerate(r):
                encaixa(c, im, 12, 12 + n * (ah - 16) // 2, w - 24, (ah - 16) // 2 - 4, "c")


def textos(e, w):
    """Letra, linhas do nome, preco e se vai tudo numa linha so (quadro largo)."""
    nm = nome(e).split(" (")[0]
    tam = 44 if w >= 800 else 40 if w >= 420 else 36 if w >= 330 else 32 if w >= 240 else 28
    atual, cheio = loja.preco(e["finalPrice"]), (loja.preco(e["regularPrice"]) if e["regularPrice"] > e["finalPrice"] else "")
    pct = round(100 * (1 - e["finalPrice"] / e["regularPrice"])) if cheio and e["regularPrice"] else 0
    pad = max(13, int(tam * 0.42))
    maximo = 2
    while True:
        f, pf = P(tam), max(22, round(tam * 0.9))
        linhas = quebra(nm, f, w - 2 * pad)
        cab = len(linhas) <= maximo and max(f.getlength(x) for x in linhas) <= w - 2 * pad
        if cab or tam <= 24:
            break
        tam -= 1
    larg_preco = (pf + 8) + 10 + P(pf).getlength(atual)
    if cheio:
        larg_preco += 16 + P(int(pf * 0.8), "Medium").getlength(cheio)
    if pct >= 15:
        larg_preco += 16 + P(int(pf * 0.72)).getlength(f"-{pct}%") + 22
    uma = w >= 480 and f.getlength(nm) + larg_preco + 4 * pad <= w
    return dict(nm=nm, tam=tam, pf=pf, f=f, pad=pad, linhas=[nm] if uma else linhas, uma=uma, atual=atual,
                cheio=cheio, pct=pct, larg_preco=larg_preco, lh=int(tam * 1.2))


def altura_placa(t):
    if t["uma"]:
        return 2 * t["pad"] + int(t["tam"] * 1.1)
    return 2 * t["pad"] + len(t["linhas"]) * t["lh"] + 8 + int(t["pf"] * 1.2)


def desenha_placa(c, t, w, h, corp, cor_placa):
    pl = altura_placa(t)
    fade = 46
    g = Image.new("L", (1, pl + fade))
    g.putdata([int(222 * min(1, (y / fade) ** 1.3)) if y < fade else 222 for y in range(pl + fade)])
    c.alpha_composite(pinta(g.resize((w, pl + fade)), cor_placa), (0, h - pl - fade))
    d = ImageDraw.Draw(c)
    pad, pf = t["pad"], t["pf"]
    moeda = cabe(abre("vbuck.png"), pf + 8, pf + 8)
    fp = P(pf)

    def preco(x, cy):
        c.alpha_composite(moeda, (round(x), round(cy - moeda.height / 2)))
        dd = ImageDraw.Draw(c)
        x += moeda.width + 10
        dd.text((x, cy), t["atual"], font=fp, fill="white", anchor="lm")
        x += fp.getlength(t["atual"])
        if t["cheio"]:
            fr = P(int(pf * 0.8), "Medium")
            x += 16
            dd.text((x, cy), t["cheio"], font=fr, fill=(176, 186, 205), anchor="lm")
            dd.line([x - 2, cy, x + fr.getlength(t["cheio"]) + 2, cy], fill=(176, 186, 205), width=2)
            x += fr.getlength(t["cheio"])
        if t["pct"] >= 15:
            fc = P(int(pf * 0.72))
            txt = f"-{t['pct']}%"
            x += 16
            cw = fc.getlength(txt) + 22
            dd.rounded_rectangle([x, cy - pf * 0.5, x + cw, cy + pf * 0.5], int(pf * 0.5), fill=marca.DESTAQUE)
            dd.text((x + cw / 2, cy + 1), txt, font=fc, fill=(18, 22, 40), anchor="mm")

    if t["uma"]:
        cy = h - pl / 2
        d.text((pad, cy), t["nm"], font=t["f"], fill="white", anchor="lm")
        preco(w - pad - t["larg_preco"], cy)
    else:
        y = h - pl + pad
        for linha in t["linhas"]:
            d.text((pad, y + t["lh"] / 2), linha, font=t["f"], fill="white", anchor="lm")
            y += t["lh"]
        preco(pad, y + 8 + pf * 0.6)


def cartao2(e, w, h):
    co = e["colors"]
    c1, c3 = hexa(co["color1"]), hexa(co["color3"])
    texto_fundo = hexa(co.get("textBackgroundColor") or co["color3"])
    cor_placa = mistura(texto_fundo, (4, 6, 16), 0.38)
    c = fundo_radial(w, h, c1, c3)
    padrao(c, e.get("tileBackgroundMaterial"), nome(e))
    t = textos(e, w)
    pl = altura_placa(t)
    while pl > h * 0.5 and t["tam"] > 30:                 # quadro baixo: letra menor
        t = textos_com(e, w, t["tam"] - 2)
        pl = altura_placa(t)
    arte_do_cartao(c, e, w, h, h - pl)
    desenha_placa(c, t, w, h, c1, cor_placa)
    aro = Image.new("L", (w * 3, h * 3))
    ImageDraw.Draw(aro).rounded_rectangle([1, 1, w * 3 - 2, h * 3 - 2], 66, outline=255, width=6)
    aro = ImageChops.multiply(aro.resize((w, h), Image.LANCZOS),
                              Image.linear_gradient("L").resize((w, h)).point(lambda v: 140 - v * 100 // 255))
    c.paste(BRANCO + (255,), (0, 0), aro)
    c.putalpha(redonda(w, h, 22))
    return c


def textos_com(e, w, tam_max):
    """Mesmo que textos(), com limite de tamanho (quadro baixo)."""
    antes = textos(e, w)
    if antes["tam"] <= tam_max:
        return antes
    nm = antes["nm"]
    tam = tam_max
    pad = max(13, int(tam * 0.42))
    maximo = 2
    while True:
        f, pf = P(tam), max(22, round(tam * 0.9))
        linhas = quebra(nm, f, w - 2 * pad)
        if (len(linhas) <= maximo and max(f.getlength(x) for x in linhas) <= w - 2 * pad) or tam <= 24:
            break
        tam -= 1
    larg = (pf + 8) + 10 + P(pf).getlength(antes["atual"])
    if antes["cheio"]:
        larg += 16 + P(int(pf * 0.8), "Medium").getlength(antes["cheio"])
    if antes["pct"] >= 15:
        larg += 16 + P(int(pf * 0.72)).getlength(f"-{antes['pct']}%") + 22
    uma = w >= 480 and f.getlength(nm) + larg + 4 * pad <= w
    return dict(antes, tam=tam, pf=pf, f=f, pad=pad, linhas=[nm] if uma else linhas, uma=uma,
                larg_preco=larg, lh=int(tam * 1.2))


# ---------- grade escolhida por nota ----------
def classe(e):
    its = itens(e)
    if grande(e):
        return "pacote"
    if its[0] and e.get("cars") and cena(e) is not None:
        return "carro"
    if e.get("bundle") and len(its) > 1:
        return "bundle"
    if skin(its[0]):
        return "skin"
    return "wrap" if tipo(its[0]) == "wrap" else "item"


PRIO = {"pacote": 0, "carro": 1, "bundle": 2, "skin": 3, "item": 4, "wrap": 5}
PESO_ALVO = {"pacote": (4.4, 2.6), "carro": (2.2, 1.6), "bundle": (1.8, 1.05), "skin": (1.2, 0.8),
             "wrap": (1.0, 1.0), "item": (1.0, 0.86)}


def alvo_da(e, cl):
    peso, alvo = PESO_ALVO[cl]
    if cl == "skin":
        r = renders(e)
        if r:
            alvo = min(1.1, max(0.62, r[0].width / r[0].height * 0.92))
    return peso, alvo


_FP = {}
_NL = {}


def nlinhas(nm, w):
    """Quantas linhas o nome ocupa numa letra de 30 (so para a nota da grade)."""
    ch = (nm, int(w) // 10)
    if ch not in _NL:
        f = _FP.setdefault(30, P(30))
        _NL[ch] = len(quebra(nm, f, int(w) - 26))
    return _NL[ch]


def pontua(info, cortes):
    linhas = [info[a:b] for a, b in zip((0,) + cortes, cortes + (len(info),))]
    k = len(linhas)
    if any(len(lin) > 5 for lin in linhas):                   # no maximo 5 colunas (celular)
        return 99.0, linhas, [], []
    ideais, larg = [], []
    for lin in linhas:
        disp = AREA - GAP * (len(lin) - 1)
        s = sum(p for _, p, _, _ in lin)
        ws = [disp * p / s for _, p, _, _ in lin]
        larg.append(ws)
        ideais.append(math.exp(sum(math.log(w / a) for w, (_, _, a, _) in zip(ws, lin)) / len(lin)))
    esc = (ALTO - GAP * (k - 1)) / sum(ideais)
    alt = [esc * i for i in ideais]
    desvio, pesos, ruim = 0.0, 0.0, 0.0
    for lin, ws, h in zip(linhas, larg, alt):
        for w, (e_, p, a, cl_) in zip(ws, lin):
            d = abs(math.log(w / h / a))
            if cl_ == "pacote" and h < 400:                         # o pacotao e o destaque: fileira baixa demais encolhe as skins
                desvio += p * 1.6 * (400 - h) / 400
            desvio += p * d
            pesos += p
            ruim = max(ruim, d)
            if w < 330 and nlinhas(nome(e_), w) > 2:               # nome em 3 linhas: quadro mais largo
                desvio += p * 0.9
            if w < 170 or h < 260:
                desvio += p * 1.0
            elif w < 210 or h < 340:
                desvio += p * 0.45
    nota = desvio / pesos + 0.3 * ruim
    if k > 1:                                                   # nenhuma fileira pode engolir a imagem
        nota += sum(0.5 * (h - 640) / 640 for h in alt if h > 640)
    topo = [h for lin, h in zip(linhas, alt) if any(c == "pacote" for *_, c in lin)]
    if topo and len(alt) > 1:
        nota += 0.25 * max(0.0, math.log(max(h for h in alt) / max(topo)))
    return nota, linhas, larg, alt


def grade_nova(ofertas, ordenar=True):
    """[(oferta, x, y, w, h)]: testa as divisoes em fileiras e fica com a de quadros mais bem proporcionados."""
    cls = [classe(e) for e in ofertas]
    pares = list(zip(ofertas, cls))
    if ordenar:
        pares.sort(key=lambda p: (PRIO[p[1]], ordem(p[0])))
    info = [(e, *alvo_da(e, cl), cl) for e, cl in pares]
    n = len(info)
    melhor_ = None
    if n <= 22:
        opcoes = (cortes for k in range(-(-n // 5), min(6, n) + 1) for cortes in itertools.combinations(range(1, n), k - 1))
    else:                                                       # muitos: fileiras de pesos parecidos
        total = sum(p for _, p, _, _ in info)

        def parte(k):
            cortes, soma = [], 0.0
            for i, (_, p, _, _) in enumerate(info[:-1]):
                soma += p
                if soma >= total * (len(cortes) + 1) / k and len(cortes) < k - 1:
                    cortes.append(i + 1)
            return tuple(cortes)
        opcoes = (parte(k) for k in range(-(-n // 5), -(-n // 5) + 3))
    for cortes in opcoes:
        r = pontua(info, tuple(cortes))
        if r[0] < 99 and (melhor_ is None or r[0] < melhor_[0] - 1e-9):
            melhor_ = r
    _, linhas, larg, alt = melhor_
    saida, y = [], MG
    for lin, ws, h in zip(linhas, larg, alt):
        x = MG
        for (e, *_), w in zip(lin, ws):
            saida.append((e, round(x), round(y), round(w), round(h)))
            x += w + GAP
        y += h + GAP
    return saida


def desenha_grade2(base, rects):
    sombra = Image.new("RGBA", base.size)
    for e, x, y, w, h in rects:
        ImageDraw.Draw(sombra).rounded_rectangle([x, y + 10, x + w, y + h + 10], 22, fill=(0, 0, 0, 120))
    base.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(11)))
    for e, x, y, w, h in rects:
        try:
            c = cartao2(e, w, h)
        except Exception as erro:                                 # um quadro com problema nao derruba o banner
            print("quadro no desenho antigo:", nome(e), repr(erro))
            c = cartao(e, w, h)
        base.alpha_composite(c, (x, y))


# ---------- coluna da direita ----------
def escurece_coluna(base, cor):
    r, g, b = base.crop((AREA + MG, 0, W, H * 2 // 3)).convert("RGB").resize((1, 1), Image.BOX).getpixel((0, 0))
    claro = 0.3 * r + 0.6 * g + 0.1 * b
    forca = 70 if claro < 100 else min(150, 70 + int((claro - 100) * 1.1))
    x0 = AREA + MG - 50
    f = Image.new("L", (W - x0, 1))
    f.putdata([int(forca * min(1, x / 150)) for x in range(W - x0)])
    base.alpha_composite(pinta(f.resize((W - x0, H)), mistura(cor, (0, 0, 0), 0.62)), (x0, 0))


def luminancia(c):
    f = lambda v: (v / 255 / 12.92) if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def contraste(a, b):
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def fundo_da_coluna(base):
    return base.crop((AREA + MG + 120, 30, W - 120, 190)).convert("RGB").resize((1, 1), Image.BOX).getpixel((0, 0))


RODAPE = 84                     # faixa de baixo da coluna (codigo + #EpicPartner)


def cabecalho_coluna(co, logo, nm, tipo_nome, fundo_med=(0, 0, 0)):
    """Camada com FORTNITE, nome da colecao, logo Lorivas e a data. Devolve (camada, y final, cor de destaque)."""
    cam = Image.new("RGBA", (W, H))
    c2, c3 = hexa(co["color2"]), hexa(co["color3"])
    claro = 0.3 * c2[0] + 0.6 * c2[1] + 0.1 * c2[2] > 150
    frente = c2 if claro else (cor_da_logo(logo) if logo is not None else BRANCO)
    al = abre("fn_logo.png").getchannel("A")
    al = al.resize((430, round(al.height * 430 / al.width)), Image.LANCZOS)
    fx, fy = CX - 215, 40
    cam.alpha_composite(pinta(al.point(lambda v: v // 2), (0, 0, 0)).filter(ImageFilter.GaussianBlur(3)), (fx + 3, fy + 10))
    if contraste(frente, fundo_med) < 4.5:                       # rosa sobre malva etc.: branco com sombra na cor da colecao
        frente = BRANCO
        c3 = mistura(c3, (0, 0, 0), 0.35)
    cam.alpha_composite(pinta(al, c3), (fx, fy + 6))
    cam.alpha_composite(pinta(al, frente), (fx, fy))
    y = fy + al.height + 22

    def risco(y):
        ImageDraw.Draw(cam).rounded_rectangle([CX - 110, y, CX + 110, y + 4], 2, fill=frente + (210,))
        return y + 26

    y = risco(y)
    if logo is not None:
        lg = cabe(logo, 430, 175)
        poe(cam, lg, CX, y + lg.height / 2, 130)
        y += lg.height + 18
    else:
        y = nome_arte(cam, y, nm)
    y = risco(y - 4)
    lv = cabe(abre("logo.png"), 430, 195)
    poe(cam, lv, CX, y + lv.height / 2, 130)
    y += lv.height + 14
    if _ROTULO:                                              # etiqueta com a data da loja
        d = ImageDraw.Draw(cam)
        f = anton(44)
        txt = f"LOJA  {_ROTULO}"
        w = int(d.textlength(txt, font=f)) + 52
        d.rounded_rectangle([CX - w / 2, y, CX + w / 2, y + 62], 31, fill=marca.DESTAQUE)
        d.text((CX, y + 33), txt, font=f, fill=(16, 20, 36), anchor="mm")
        y += 62 + 16
    return cam, y, frente


def heroi(base, quem, y):
    if not quem:
        return
    im = perto(busto(melhor(sorted(quem, key=lambda i: tipo(i) != "outfit")[0]), 0.55), H - y - 4 - RODAPE + 40, 660)
    fade = Image.new("L", (1, im.height), 255)                 # a base do corte some aos poucos dentro da faixa do rodape
    fade.putdata([255 if k < im.height - 70 else int(255 * (im.height - k) / 70) for k in range(im.height)])
    im = im.copy()
    im.putalpha(ImageChops.multiply(im.getchannel("A"), fade.resize(im.size)))
    personagem(base, im, CX, H - RODAPE + 40 - im.height / 2)


def leque2(base, ofertas, y0):
    """Como o leque antigo (ate tres itens grandes no lugar do personagem), acima do rodape."""
    vistos, arts = set(), []
    for i in (i for e in ofertas for i in itens(e)):
        if icone(i) and icone(i) not in vistos:
            vistos.add(icone(i))
            arts.append(melhor(i))
        if len(arts) == 3:
            break
    esp, cy = H - RODAPE - y0, y0 + (H - RODAPE - y0) / 2
    lugares = [(-150, -esp * 0.17, 370, 14), (160, -esp * 0.02, 370, -14), (-20, esp * 0.17, 500, 4)]
    for im, (dx, dy, lado, giro) in zip(arts[1:] + arts[:1], lugares[-len(arts):]):
        im = apara(cabe(im, lado, int(esp * 0.62)).rotate(giro, Image.BICUBIC, expand=True))
        personagem(base, im, CX + dx, cy + dy)


def rodape_novo(base):
    """Faixa escura suave no pe da coluna com o codigo de criador e o #EpicPartner."""
    x0 = AREA + MG + 8
    g = Image.new("L", (1, RODAPE + 40))
    g.putdata([int(165 * min(1, (k / 40) ** 1.2)) if k < 40 else 165 for k in range(RODAPE + 40)])
    base.alpha_composite(pinta(g.resize((W - x0, RODAPE + 40)), (4, 8, 20)), (x0, H - RODAPE - 40))
    ImageDraw.Draw(base).text(((x0 + W) / 2, H - RODAPE / 2 + 6), "CÓDIGO: LORIVAS  |  #EPICPARTNER", font=P(34),
                              fill="white", anchor="mm")
    return jpg(base, 95)


def fundo_da_colecao(fundo):
    if fundo:
        bg = baixa(fundo)
        if bg.width >= 100:
            k = max(H / bg.height, W / bg.width)
            return bg.resize((round(bg.width * k), round(bg.height * k)), Image.LANCZOS).crop((0, 0, W, H)).convert("RGBA")
    return azul(W, H)


def montar_banner(base, g, nm, rects, logo, so_um, quem):
    escurece_coluna(base, hexa(g[0]["colors"]["color3"]))
    desenha_grade2(base, rects)
    cam, y, cor = cabecalho_coluna(g[0]["colors"], logo, nm, None, fundo_da_coluna(base))
    carro = cena(g[0]) is not None and not quem
    sem_figura = carro
    desce = (H - RODAPE - y - 20) // 2 if sem_figura else 0
    base.alpha_composite(cam.crop((0, 0, W, H - desce)), (0, desce))
    if sem_figura:
        pass
    elif quem:
        heroi(base, quem, y)
    else:
        leque2(base, g, y)
    return rodape_novo(base)


def banner(g, nm, fundo):
    base = fundo_da_colecao(fundo)
    arq = marca.arquivo_da_parceria(nm)
    logo = apara(Image.open(arq).convert("RGBA")) if arq and os.path.exists(arq) else None
    quem = [i for i in personagens(g[:1]) if tipo(i) == "outfit"] or personagens(g[:1]) or personagens(g)
    so_um = len(g) == 1
    return montar_banner(base, g, nm, grade_nova(g), logo, so_um, quem)


def tambem_chegou(ofertas):
    base = azul(W, H)
    escurece_coluna(base, (10, 42, 102))
    desenha_grade2(base, grade_nova(ofertas, ordenar=False))
    cam, y, cor = cabecalho_coluna({"color2": "ffffffff", "color3": "0a2a66ff"}, None, "Também chegou", None, fundo_da_coluna(base))
    base.alpha_composite(cam)
    heroi(base, [i for i in personagens(ofertas) if tipo(i) == "outfit"], y)
    return rodape_novo(base)


if __name__ == "__main__":
    pasta = sys.argv[1]
    os.makedirs(pasta, exist_ok=True)
    pronto = montar(loja.buscar_loja())
    for n, parte in enumerate(pronto["fotos"], 1):
        open(os.path.join(pasta, f"01_loja_completa_{n}.jpg"), "wb").write(parte)
    open(os.path.join(pasta, "loja_completa_alta.jpg"), "wb").write(pronto["arquivo"])
    for n, (nm, b) in enumerate(pronto["banners"], 2):
        open(os.path.join(pasta, f"{n:02d}_{marca.chave(nm).replace(' ', '_')}.jpg"), "wb").write(b)
