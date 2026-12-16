"""Um quadro deitado (1600x900) por colecao que chega: skin principal no meio, as outras dos lados;
sem skin, os itens abertos em leque. Vira um album no Telegram; no Instagram vao 3 colecoes por imagem.

Teste sem enviar (trata a loja atual como a de amanha):  python robos/cartoes.py <pasta>
"""
import os, sys
from datetime import date

import loja, marca, loja_nova as arte, proxima_loja as px, faixas
from PIL import Image, ImageDraw, ImageFont

W, H = 1600, 900
ORDEM = ("Outfit", "Pickaxe", "Back Bling", "Glider", "Wrap", "Emote", "Sidekick")


def poppins(t):
    """A letra dos alertas e da tabela (escolhida para os quadros em 16/12/2026)."""
    return ImageFont.truetype(os.path.join(loja.PASTA, "Poppins-SemiBold.ttf"), t)


def itens_da_secao(secao, catalogo):
    """{tipo: [imagens]} de tudo o que a secao do itemshop.gg vende (soltos e dentro dos pacotes)."""
    br = {c["id"].lower(): c for c in catalogo.get("br") or []}
    out, vistos = {}, set()
    for o in secao.get("items") or []:
        lista = [(o.get("type"), o.get("id") or "")]
        lista += [(c.get("type"), (c.get("itemKey") or "").split(":")[-1]) for c in o.get("contents") or []]
        for tipo, ident in lista:
            im = (br.get(ident.lower()) or {}).get("images") or {}
            u = im.get("featured") or im.get("icon")
            if u and tipo in ORDEM and u not in vistos:
                vistos.add(u)
                out.setdefault(tipo, []).append(u)
    carros = [o for o in secao.get("items") or [] if carro(o)]
    if not out.get("Outfit") and carros:               # secao de carro: sempre a arte do carro no quadro todo
        out = {}
    if not out:                                        # carro, instrumento...: a arte da propria oferta
        for o in carros or secao.get("items") or []:
            im = o.get("images") or {}
            u = im.get("render") or im.get("card")
            if u:
                out.setdefault("Outros", []).append(u)
    return out


def carro(oferta):
    ids = [oferta.get("id") or ""] + [(c.get("itemKey") or "").split(":")[-1] for c in oferta.get("contents") or []]
    return any(i.lower().startswith(("carbody_", "carskin_", "wheel_")) for i in ids)


def abre(url):
    im = arte.baixa(url)
    return None if im is None else arte.apara(im.convert("RGBA"))


def fundo(url):
    bg = arte.baixa(url) if url else None
    if bg is None or bg.width < 100:
        return faixas.fundo_liso(url).resize((W, H), Image.BICUBIC)
    k = max(W / bg.width, H / bg.height)
    bg = bg.resize((round(bg.width * k), round(bg.height * k)), Image.LANCZOS).convert("RGBA")
    x, y = (bg.width - W) // 2, (bg.height - H) // 2
    return bg.crop((x, y, x + W, y + H))


def cabe(im, w, h):
    k = min(w / im.width, h / im.height)
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)


def poe(base, im, cx, baixo, giro=0):
    if giro:
        im = im.rotate(giro, Image.BICUBIC, expand=True)
    faixas.poe(base, im, cx - im.width / 2, baixo - im.height)


def sem_mancha(im):
    """Tira o brilho meio transparente em volta do item (vira uma mancha escura com a sombra)."""
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: 0 if v < 150 else v))
    return arte.apara(im)


def quadrinho(base, im, cx, topo, lado=270):
    """Quadro escuro meio transparente, cantos redondos e contorno fino, com o item no meio."""
    q = 4                                              # desenha 4x maior: borda lisa
    m = Image.new("RGBA", (lado * q, lado * q))
    ImageDraw.Draw(m).rounded_rectangle([q, q, (lado - 1) * q, (lado - 1) * q], radius=30 * q,
                                        fill=(8, 10, 24, 110), outline=(255, 255, 255, 205), width=3 * q)
    faixas.poe(base, m.resize((lado, lado), Image.LANCZOS), cx - lado / 2, topo)
    im = cabe(im, lado - 56, lado - 56)
    faixas.poe(base, im, cx - im.width / 2, topo + (lado - im.height) / 2)


def skins(base, urls):
    """Principal no meio e na frente; as outras dos lados, um pouco menores, atras."""
    figs = [faixas.so_o_corpo(f) for f in (abre(u) for u in urls[:5]) if f is not None]
    figs = [arte.busto(f, 0.75) for f in figs]
    n = len(figs)
    lugares = [(0, 1.0), (-1, 0.88), (1, 0.88), (-2, 0.78), (2, 0.78)][:n]
    if n == 2:
        lugares = [(-0.55, 0.96), (0.55, 0.96)]
    if n == 4:
        lugares = [(-0.5, 1.0), (0.5, 1.0), (-1.5, 0.86), (1.5, 0.86)]
    passo = {0: 0, 1: 0, 2: 420, 3: 390, 4: 340, 5: 290}[n]
    for i in sorted(range(n), key=lambda i: lugares[i][1]):
        pos, k = lugares[i]
        f = cabe(figs[i], (760 if n == 1 else 520) * k, (H - 150) * k)
        poe(base, f, W / 2 + pos * passo, H + 4)


def leque(base, urls):
    ims = [x for x in (abre(u) for u in urls[:4]) if x is not None]
    n = len(ims)
    for i, im in enumerate(ims):
        d = i - (n - 1) / 2
        im = cabe(im, 1100 if n == 1 else 520, min(640 if n == 1 else 520, H - 260))
        poe(base, im, W / 2 + d * 340, H - 110 + abs(d) * 25 - (0 if n > 1 else 20), giro=-d * 8)


def inteira(base, url):
    """Arte que ja vem com fundo (carro): cobre o quadro todo. O corte guarda o meio, um pouco para cima."""
    im = arte.baixa(url)
    if im is None:
        return
    k = max(W / im.width, H / im.height)
    im = im.convert("RGBA").resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - W) // 2, round((im.height - H) * (0.39 if H >= 900 else 0.5))
    base.alpha_composite(im.crop((x, y, x + W, y + H)))


def cartao(nome, url_fundo, itens, rotulo, alto=900, logo=True, codigo=True):
    global H
    H = alto
    base = fundo(url_fundo)
    roupas = itens.get("Outfit") or []
    if len(roupas) == 1:                               # uma skin: os itens dela em volta
        outros = [x for x in (abre(u) for t in ORDEM[1:4] for u in (itens.get(t) or [])[:1]) if x is not None]
        # cada item no seu quadrinho, alinhados dos dois lados da skin
        meio, cima, baixo, lado_q = round(H * 0.355), round(H * 0.19), round(H * 0.52), round(H * 0.3)
        lugares = {1: [(1, meio)], 2: [(-1, meio), (1, meio)], 3: [(-1, meio), (1, cima), (1, baixo)]}
        for im, (lado, topo) in zip(outros, lugares.get(len(outros), [])):
            quadrinho(base, sem_mancha(im), W // 2 + lado * 540, topo, lado_q)
    if roupas:
        skins(base, roupas)
    elif itens.get("Outros"):
        inteira(base, itens["Outros"][0])
    else:
        leque(base, itens.get("Wrap") or [u for t in itens for u in itens[t]])
    # nossas escritas: nome em cima a esquerda, data em cima a direita, logo e codigo embaixo
    y = 34
    x = 470 if H < 900 and not roupas and itens.get("Outros") else 44   # carro na faixa: os icones ficam a esquerda
    # o nome numa linha so: tem espaco ate a data (nome enorme diminui um pouco)
    faixas.poe(base, faixas.letras(nome.upper(), 86, 1200 - (x - 44), fonte=poppins), x, y)
    dt = faixas.letras(rotulo, 72, 300, fonte=poppins)
    faixas.poe(base, dt, W - dt.width - 44, 40)
    if logo:
        lv = arte.cabe(arte.abre("logo.png"), 190, 100)
        faixas.poe(base, lv, W - lv.width - 34, H - lv.height - 30)
    if codigo:
        cod = faixas.letras("CÓDIGO: LORIVAS", 31, 360, fonte=poppins)
        faixas.poe(base, cod, 40, H - cod.height - 30)
    return base


def sem_previa(nome, catalogo, ofertas):
    """Sem a previa da colecao: so skin confirmada (conjunto pequeno ou skin com o nome dela)."""
    tipo, urls = px.figuras(nome, catalogo, ofertas)
    if tipo == "skins" and urls:
        return {"Outfit": urls}
    pelo_nome = [c for c in catalogo.get("br") or [] if c["type"]["value"] in ("outfit", "sidekick")
                 and marca.chave(faixas.curto(c.get("name"))) == marca.chave(nome) and (c.get("images") or {}).get("featured")]
    return {"Outfit": [pelo_nome[-1]["images"]["featured"]]} if pelo_nome else {}


def montar(dia, novas, previa, catalogo, ofertas):
    """novas = [(nome, abas, fundo)]; previa = {chave do nome: secao do itemshop.gg}. Devolve ([jpg], [nomes])."""
    arte._dados.clear()
    arte._dados.extend(e for e in ofertas if arte.itens(e))
    d = date.fromisoformat(dia)
    rotulo = f"{loja.MESES[d.month - 1]} {d.day}"
    imagens, nomes = [], []
    for nome, _, url in novas:
        secao = previa.get(marca.chave(nome))
        itens = (itens_da_secao(secao, catalogo) if secao else {}) or sem_previa(nome, catalogo, ofertas)
        if not itens:
            print("sem imagem:", nome)
            continue
        imagens.append(arte.jpg(cartao(nome, url, itens, rotulo).convert("RGB"), 94))
        nomes.append(nome)
        if len(imagens) == 10:                         # limite do album
            break
    arte._cache.clear()
    return imagens, nomes


def tres_em_uma(dia, novas, previa, catalogo, ofertas):
    """Instagram: imagens em pe (1080x1350) com 3 colecoes cada. No maximo 2 skins por faixa; colecao grande
    ganha uma segunda faixa quando isso ajuda a fechar de 3 em 3."""
    arte._dados.clear()
    arte._dados.extend(e for e in ofertas if arte.itens(e))
    d = date.fromisoformat(dia)
    rotulo = f"{loja.MESES[d.month - 1]} {d.day}"
    tiras = []
    for nome, _, url in novas:
        secao = previa.get(marca.chave(nome))
        itens = (itens_da_secao(secao, catalogo) if secao else {}) or sem_previa(nome, catalogo, ofertas)
        if itens:
            tiras.append((nome, url, itens))
    k = 0
    while len(tiras) % 3 and k < len(tiras):            # segunda faixa: as duas skins seguintes
        nome, url, itens = tiras[k]
        roupas = itens.get("Outfit") or []
        if len(roupas) >= 4:
            tiras[k:k + 1] = [(nome, url, {**itens, "Outfit": roupas[:2]}), (nome, url, {**itens, "Outfit": roupas[2:4]})]
            k += 1
        k += 1
    tiras = tiras[:30]
    saidas, inicio, total = [], 0, -(-len(tiras) // 3)
    for p in range(total):
        quantas = -(-(len(tiras) - inicio) // (total - p))
        trio, inicio = tiras[inicio:inicio + quantas], inicio + quantas
        alt = 1350 // len(trio)
        tela = Image.new("RGB", (1080, 1350), "black")
        for j, (nome, url, itens) in enumerate(trio):
            if itens.get("Outfit"):
                itens = {**itens, "Outfit": itens["Outfit"][:2]}
            tira = cartao(nome, url, itens, rotulo, round(alt * W / 1080), j == 0, j == len(trio) - 1)
            tela.paste(tira.convert("RGB").resize((1080, alt), Image.LANCZOS), (0, j * alt))
        saidas.append(arte.jpg(tela, 95))
    arte._cache.clear()
    return saidas


if __name__ == "__main__":
    pasta = sys.argv[1]
    os.makedirs(pasta, exist_ok=True)
    real = px.ler_json

    def como_previa(u):                                # trata a loja que esta no ar como a de amanha
        d = real(u)
        if u == px.URL_AMANHA:
            for s in d["data"]["sections"]:
                s["upcoming"] = True
        return d

    px.ler_json = como_previa
    atual = real(loja.URL_LOJA)["data"]
    dia = atual["date"][:10]
    novas = px.secoes_novas(real(px.URL_SECOES)["shopData"]["sections"], dia)
    imagens, nomes = montar(dia, novas, px.amanha(), real(px.URL_ITENS)["data"], [])
    for n, b in enumerate(imagens, 1):
        open(os.path.join(pasta, f"{n:02d}.jpg"), "wb").write(b)
    print(nomes)
    folha = Image.new("RGB", (1596, -(-len(imagens) // 3) * 302), "black")
    for i in range(len(imagens)):
        folha.paste(Image.open(os.path.join(pasta, f"{i + 1:02d}.jpg")).resize((530, 298)), (i % 3 * 533, i // 3 * 302))
    folha.save(os.path.join(pasta, "folha.jpg"), quality=92)
