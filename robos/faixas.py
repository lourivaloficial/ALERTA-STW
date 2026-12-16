"""Loja em faixas (modelo oficial, 15/12/2026): 1080x1350, ate 3 colecoes por imagem, so as skins.
Usado pelo "Chegando na loja" das 19h (proxima_loja.py) e pelas artes do Instagram depois das 21h.

Teste sem enviar:  python robos/faixas.py <pasta>
"""
import colorsys, os, sys
from datetime import date

import loja, marca, loja_nova as arte, proxima_loja as px
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FAIXA = 1080, 1350, 450
CX_FIG, CX_DATA = 535, 898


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


def faixa(linhas, fundo, figs, rotulo, parceria, colab, primeira, ultima):
    base = fundo_oficial(fundo)
    n = len(figs)
    cortadas = []
    for f in figs:
        f = arte.busto(f, 0.7)
        k = min((FAIXA - 22) / f.height, {1: 430, 2: 300, 3: 235}.get(n, 300) * (1.25 if FAIXA > 500 else 1) / f.width)
        cortadas.append(f.resize((round(f.width * k), round(f.height * k)), Image.LANCZOS))
    # esquerda: nome (no maximo duas linhas), logo da parceria e etiquetas
    ims = [letras(t, 80, 300, fonte=barlow) for t in linhas] if n or parceria is None else []
    logo = arte.cabe(parceria, 150, 62) if parceria is not None and n else None
    if parceria is not None and not n:          # skins ainda nao divulgadas: a logo grande no meio
        grande = arte.cabe(parceria, 500, 250)
        poe(base, grande, 370 - grande.width / 2, (FAIXA - grande.height) / 2)
    passo = {0: 0, 1: 0, 2: 190, 3: 122}[n]
    meio = CX_FIG + (35 if n == 3 else 0)            # tres: um pouco para a direita, longe do nome
    for i in sorted(range(n), key=lambda i: n == 3 and i == 1):
        f = cortadas[i]
        arte.personagem(base, f, meio + (i - (n - 1) / 2) * passo, FAIXA - f.height / 2 + 4)
    alt = sum(i.height for i in ims) + (logo.height + 18 if logo else 0)
    y = (FAIXA - alt) // 2 - 18
    for im in ims:
        poe(base, im, 46, y)
        y += im.height
    if logo:
        poe(base, logo, 50, y + 18)

    d = ImageDraw.Draw(base)
    x, f = 50, anton(19)
    for texto, fundo_t, cor in (("COLAB" if colab else "NOVO", (240, 226, 120), (15, 20, 30)), ("LOJA", (10, 14, 26), (255, 255, 255))):
        w = int(f.getlength(texto)) + 16
        d.rectangle([x, FAIXA - 62, x + w, FAIXA - 34], fill=fundo_t, outline=(235, 235, 235), width=1)
        d.text((x + w / 2, FAIXA - 48), texto, font=f, fill=cor, anchor="mm")
        x += w + 6

    # direita: FORTNITE, data
    fn = arte.pinta(arte.cabe(arte.abre("fn_logo.png"), 200, 60).getchannel("A"), (255, 255, 255))
    dt = letras(rotulo, 112, 270)
    y = (FAIXA - (fn.height + 14 + dt.height)) // 2
    poe(base, fn, CX_DATA - fn.width / 2, y)
    poe(base, dt, CX_DATA - dt.width / 2, y + fn.height + 14)
    d = ImageDraw.Draw(base)
    if primeira:
        lv = arte.cabe(arte.abre("logo.png"), 130, 70)
        poe(base, lv, W - lv.width - 22, FAIXA - lv.height - (52 if ultima else 16))
    if ultima:
        d.text((W - 22, FAIXA - 24), "CÓDIGO: LORIVAS  |  #EPICPARTNER", font=anton(21), fill="white", anchor="rm")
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
    """Ate 2 por faixa, juntando por conjunto; 3 quando sobraria uma sozinha."""
    ordem = []
    for s in skins:
        c = (s.get("set") or {}).get("value") or ""
        if c not in ordem:
            ordem.append(c)
    skins = sorted(skins, key=lambda s: ordem.index((s.get("set") or {}).get("value") or ""))
    out = [skins[i:i + 2] for i in range(0, len(skins), 2)]
    if len(out) > 1 and len(out[-1]) == 1:
        sozinha = out.pop()
        out[-1] = out[-1] + sozinha
    return out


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


def escolher(nome, parc, ofertas, catalogo, cedo, certas=None):
    """Lista de grupos de skins (um por faixa) da colecao; [[]] = so a logo; [] = fica fora das imagens."""
    ids = (certas or {}).get(marca.chave(nome)) if cedo else None
    if ids:                                            # previa de amanha: as skins desta colecao
        por_id = {c["id"].lower(): c for c in catalogo.get("br") or []}
        achadas = [por_id[x] for x in ids if x in por_id and (por_id[x].get("images") or {}).get("featured")]
        achadas.sort(key=lambda c: marca.chave(curto(c.get("name"))) not in marca.chave(nome))
        urls = list(dict.fromkeys(c["images"]["featured"] for c in achadas))[:6]
        if urls:
            return [urls[i:i + 3] for i in range(0, len(urls), 3)]
    principal, outras = figuras_da_loja(nome, ofertas)
    if (principal or outras) and not cedo:            # as 19h, o que sobrou na loja nao confirma o que vem
        grupos_ = ([principal] if principal else []) + (grupos(outras) if outras else [])
        return grupos_
    tipo, urls = px.figuras(nome, catalogo, ofertas)
    if tipo == "skins" and urls:
        return [urls[i:i + 3] for i in range(0, min(len(urls), 6), 3)]
    pelo_nome = [c for c in catalogo.get("br") or [] if c["type"]["value"] in ("outfit", "sidekick")
                 and marca.chave(curto(c.get("name"))) == marca.chave(nome) and (c.get("images") or {}).get("featured")]
    if pelo_nome:
        return [[pelo_nome[-1]["images"]["featured"]]]
    return [[]] if parc is not None and not cedo else []   # sem certeza as 19h: so na lista, sem faixa vazia


def montar(dia, secoes, ofertas, catalogo, cedo=False, nomes=None, certas=None):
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
        faixas += [(nome, fundo, g, parc) for g in escolher(nome, parc, ofertas, catalogo, cedo, certas)]
    faixas = faixas[:30]                              # 10 imagens: limite do carrossel e do album
    while len(faixas) % 3:                            # fecha multiplo de 3 separando uma faixa em duas
        k = max(range(len(faixas)), key=lambda i: len(faixas[i][2]))
        col, fundo, figs, parc = faixas[k]
        if len(figs) < 2 or len(faixas) >= 30:
            break
        m = (len(figs) + 1) // 2
        faixas[k:k + 1] = [(col, fundo, figs[:m], parc), (col, fundo, figs[m:], parc)]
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
