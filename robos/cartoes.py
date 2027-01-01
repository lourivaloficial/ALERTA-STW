"""Colecoes novas no desenho das faixas (faixas.py): ate 3 por imagem de 1080x1350, com o que a previa
do itemshop.gg confirma. Uma faixa por colecao, no maximo 2 skins, sem envelopamento.
Tambem devolve cada colecao sozinha (1080x450), para o dono destacar uma colaboracao.

Teste sem enviar (trata a loja atual como a de amanha):  python robos/cartoes.py <pasta>
"""
import os, sys
from datetime import date, timedelta

import loja, marca, loja_nova as arte, proxima_loja as px, faixas
from PIL import Image, ImageChops, ImageDraw

W, H = 1080, 1350
ORDEM = ("Outfit", "Pickaxe", "Back Bling", "Glider", "Wrap", "Emote", "Sidekick")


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
    if not out.get("Outfit") and carros:               # secao de carro: a arte do carro
        out = {}
    if not out:                                        # carro, instrumento...: a arte da propria oferta
        for o in carros or [o for o in secao.get("items") or [] if not (o.get("type") or "").startswith("Jam Track")]:   # capa de musica nao e arte da colecao
            im = o.get("images") or {}
            u = im.get("render") or im.get("card")
            if u:
                out.setdefault("Outros", []).append(u)
    return out


TIPO_ORDEM = {"outfit": "Outfit", "pickaxe": "Pickaxe", "backpack": "Back Bling", "glider": "Glider",
              "sidekick": "Sidekick"}


def itens_das_ofertas(ofertas, colecao=""):
    """{tipo: [imagens]} so do que chegou hoje, lido da propria loja (sem a previa do itemshop.gg)."""
    out, vistos = {}, set()
    for e in sorted(ofertas, key=arte.ordem):
        for i in e.get("brItems") or []:
            t = TIPO_ORDEM.get(((i.get("type") or {}).get("value")))
            im = i.get("images") or {}
            u = im.get("featured") or im.get("icon")
            if t and u and u not in vistos:
                vistos.add(u)
                out.setdefault(t, []).append(u)
    if not out.get("Outfit"):
        ch = marca.chave(colecao)                         # a arte da oferta (a mesma do banner do Telegram)
        com_carro = [e for e in ofertas if e.get("cars") and arte.artes(e)]
        com_carro.sort(key=lambda e: (not (ch and ch in marca.chave(arte.nome(e))), -len(arte.itens(e))))
        if com_carro:
            out = {"Outros": [arte.artes(com_carro[0])[0]]}
        else:
            if not arte.arte_quebrada(ofertas):               # so adesivos brancos = arte quebrada: nao usa
                for i in [i for e in ofertas for i in e.get("cars") or []][:1]:
                    u = (i.get("images") or {}).get("large")
                    if u:
                        out = {"Outros": [u]}
    return out


def carro(oferta):
    ids = [oferta.get("id") or ""] + [(c.get("itemKey") or "").split(":")[-1] for c in oferta.get("contents") or []]
    return any(i.lower().startswith(("carbody_", "carskin_", "wheel_")) for i in ids)


def vazados(nome, catalogo, dia):
    """Segunda fonte da previa: o que ja vazou no catalogo (datamine da Epic) e ainda nunca foi vendido.
    Item da colecao com `added` nos ultimos 7 dias e sem loja anterior a `dia`.
    So devolve o que existe no catalogo com arte: nunca chuta."""
    alvo = marca.chave(nome)
    corte = (date.fromisoformat(dia) - timedelta(days=7)).isoformat()
    out, nomes = {}, set()
    for c in catalogo.get("br") or []:
        t = TIPO_ORDEM.get(c["type"]["value"])
        im = c.get("images") or {}
        u = im.get("featured") or im.get("icon")
        if (t and u and marca.chave((c.get("set") or {}).get("value") or "") == alvo
                and (c.get("added") or "")[:10] >= corte
                and all((h or "")[:10] >= dia for h in c.get("shopHistory") or [])
                and c["name"] not in nomes):
            nomes.add(c["name"])
            out.setdefault(t, []).append(u)
    return out        # carro nao entra: o catalogo traz imagem 'placeholder' (rosa) antes da loja; sem arte = avisa


def sem_previa(nome, catalogo, ofertas, dia=None):
    """Sem a previa da colecao: skin do conjunto que volta inteiro, skin com o nome dela, o que vazou no catalogo ou,
    em ultimo caso, os itens do conjunto. Secao de carro: so o carro. {} = nada confirmado."""
    alvo = marca.chave(nome)
    if alvo in px.DE_CARRO:
        return carro_do_catalogo(alvo, catalogo)
    tipo, urls = px.figuras(nome, catalogo, ofertas)
    if tipo == "skins" and urls:
        return {"Outfit": urls}
    pelo_nome = [c for c in catalogo.get("br") or [] if c["type"]["value"] in ("outfit", "sidekick")
                 and marca.chave(faixas.curto(c.get("name"))) == marca.chave(nome) and (c.get("images") or {}).get("featured")]
    if pelo_nome:                                      # as irmas (conjunto ou nome) tambem contam: Sabrina Noel veio sem a Sabrina
        conj = (pelo_nome[-1].get("set") or {}).get("value")
        irmas = [c for c in catalogo.get("br") or [] if c["type"]["value"] in ("outfit", "sidekick")
                 and ((c.get("set") or {}).get("value") == conj if conj else alvo.split()[0] in marca.chave(c["name"]).split())]
        if px.voltam_juntas(irmas):
            return {"Outfit": [pelo_nome[-1]["images"]["featured"]]}
    return (vazados(nome, catalogo, dia) if dia else {}) or itens_do_conjunto(alvo, catalogo)


def carro_do_catalogo(alvo, catalogo):
    """O carro com o nome da secao, se ja foi vendido: antes da primeira venda o catalogo so tem um aviso rosa."""
    for c in catalogo.get("cars") or []:
        u = (c.get("images") or {}).get("large")
        if (c.get("type") or {}).get("value") == "body" and u and c.get("shopHistory") and f" {alvo} " in f" {marca.chave(c['name'])} ":
            return {"Carro": [u]}
    return {}


def itens_do_conjunto(alvo, catalogo):
    """Conjunto sem skin nenhuma (Angry Birds): os itens dele, se na ultima vez vieram todos juntos."""
    conj = [c for c in catalogo.get("br") or [] if marca.chave((c.get("set") or {}).get("value") or "") == alvo]
    pecas = [c for c in conj if c["type"]["value"] in TIPO_ORDEM]
    if not pecas or any(c["type"]["value"] == "outfit" for c in conj) or not px.voltam_juntas(pecas):
        return {}
    out = {}
    for c in sorted(pecas, key=lambda c: list(TIPO_ORDEM).index(c["type"]["value"])):
        im = c.get("images") or {}
        u = im.get("featured") or im.get("icon")
        if u:
            out.setdefault(TIPO_ORDEM[c["type"]["value"]], []).append(u)
    return out


def carro_inteiro(im):
    """A imagem do catalogo corta o carro na direita: a beirada se dissolve no fundo. Sobra embaixo: nao encosta no rodape."""
    im = arte.apara(im.convert("RGBA"))
    some = Image.new("L", (im.width, 1), 255)
    fim = round(im.width * 0.22)
    for i in range(fim):
        some.putpixel((im.width - 1 - i, 0), 255 * i // fim)
    im.putalpha(ImageChops.multiply(im.getchannel("A"), some.resize(im.size)))
    tela = Image.new("RGBA", (im.width, round(im.height * 1.45)))
    tela.paste(im, (0, 0))
    return tela


def tem_arte(faixa_pronta, url_fundo):
    """Confere a faixa pronta: o meio (onde fica o personagem) tem que ser diferente do fundo puro."""
    alto = faixa_pronta.height
    faixas.FAIXA = alto
    meio = (440, 10, 640, alto - 10)
    a, b = (i.convert("RGB").crop(meio) for i in (faixa_pronta, faixas.fundo_oficial(url_fundo)))
    dif = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 24 else 0)
    parte = dif.histogram()[255] / (dif.width * dif.height)
    print(f"arte no meio da faixa: {parte:.0%}")
    return parte >= ARTE_MIN


def fundo_carro(url, alto):
    """Fundo da faixa feito da arte do carro: sem os icones da esquerda, carro no meio e as bordas esticadas."""
    im = arte.baixa(url)
    if im is None or im.width < 100:
        return None
    k = alto / 450
    lado = round(700 * k)
    im = im.convert("RGBA").resize((lado, round(im.height * lado / im.width)), Image.LANCZOS)
    x, y = round(lado * 0.25), max(0, min(im.height - alto, round(im.height * 0.54 - alto / 2)))
    corte = im.crop((x, y, lado, y + alto))
    base = Image.new("RGBA", (W, alto))
    px_ = round(558 - lado * 0.355)                    # poe o meio do carro no meio da faixa
    borda = lambda x0: corte.crop((x0, 0, x0 + 8, alto)).resize((1, 9), Image.BOX).resize((1, alto), Image.BICUBIC)
    base.paste(borda(0).resize((px_ + 90, alto)), (0, 0))              # cor lisa da beirada, sem riscos
    resto = W - px_ - corte.width
    if resto > 0:
        base.paste(borda(corte.width - 8).resize((resto + 90, alto)), (W - resto - 90, 0))
    some = Image.new("L", (corte.width, 1), 255)       # as duas beiradas da arte se dissolvem na cor
    for i in range(90):
        v = int(255 * i / 90)
        some.putpixel((i, 0), v)
        if resto > 0:
            some.putpixel((corte.width - 1 - i, 0), v)
    base.paste(corte, (px_, 0), some.resize(corte.size))
    base.putalpha(255)
    return base


def quadrado(im):
    """Alarga a tela de item fino: assim nao leva o corte de meio corpo das skins."""
    larg = max(im.width, round(im.height / 1.25))
    tela = Image.new("RGBA", (larg, im.height))
    tela.paste(im, ((larg - im.width) // 2, 0))
    return tela


def tira(nome, url_fundo, itens, rotulo, alto, primeira, ultima):
    """Uma faixa no desenho original: nome a esquerda, skins no meio, FORTNITE e data a direita.
    Colecao sozinha na imagem inteira (alto == H) usa o cartaz em pe: a faixa esticada deixava a skin pequena."""
    faixas.FAIXA = alto
    cheia = alto >= H
    figs, pronto = [], None
    if itens.get("Outfit"):
        figs = [faixas.so_o_corpo(arte.apara(f)) for f in (arte.baixa(u) for u in itens["Outfit"][:2]) if f is not None]
    elif itens.get("Outros"):
        pronto = faixas.fundo_carro_cartaz(itens["Outros"][0]) if cheia else fundo_carro(itens["Outros"][0], alto)
    elif itens.get("Carro"):
        figs = [carro_inteiro(f) for f in [arte.baixa(itens["Carro"][0])] if f is not None]
    else:                                              # sem skin nem carro: ate dois itens (gestos...)
        figs = [quadrado(arte.apara(f.convert("RGBA"))) for f in (arte.baixa(u) for t in itens for u in itens[t][:2])
                if f is not None][:2]
    arq = marca.arquivo_da_parceria(nome)
    parceria = arte.apara(Image.open(arq).convert("RGBA")) if arq and os.path.exists(arq) else None
    ja_e_o_nome = parceria is not None and marca.chave(os.path.basename(arq)[:-4]) == marca.chave(nome)
    if not itens and ja_e_o_nome:                      # nada confirmado: a logo oficial grande, no fundo da colecao
        linhas, parceria_ = [], parceria
    elif not figs:                                     # sem boneco a logo iria para o meio: fica so o nome
        linhas, parceria_ = faixas.titulo([], nome, None, True), None
    else:
        linhas, parceria_ = faixas.titulo([], nome, parceria, True), parceria
        if ja_e_o_nome:
            linhas = []                                # a logo ja e o nome: nao escreve de novo
    if cheia:
        im, medida = faixas.cartaz(linhas, url_fundo, faixas.sem_falhas(figs), rotulo, parceria_, parceria is not None,
                                   primeira, ultima, pronto)
        if medida is not None and not 0.70 <= medida <= 0.87:
            print(f"ESCALA fora da regra em {nome}: {medida:.0%} da altura")
            ESCALA_RUIM.append(f"{nome} ({medida:.0%})")
        return im
    return faixas.faixa(linhas, url_fundo, faixas.sem_falhas(figs), rotulo, parceria_, parceria is not None,
                        primeira, ultima, pronto)


ARTE_MIN = 0.12    # parte do meio da faixa que o personagem (ou item) cobre; abaixo disso a faixa esta vazia
ESCALA_RUIM = []   # cartazes com a skin fora de 70 a 85% da altura (a conferencia do Drive avisa)
FALHAS = []        # colecoes que ficaram sem arte neste ciclo (o Drive marca no secoes.txt)
SEM_BANNER = {"musica", "musicas", "calcados", "sapatos", "tenis", "nike", "gesto", "gestos", "danca", "dancas", "emote", "emotes"}


def preco_da_colecao(itens):
    """Preco em V-Bucks do que aparece na arte (as skins; sem skin, os itens). Precos diferentes: "A PARTIR DE"."""
    urls = itens.get("Outfit", [])[:2] or [u for t in itens if t != "Outros" for u in itens[t][:2]][:2]
    precos = []
    for u in urls:
        cand = [e for e in arte._dados if u in ((arte.itens(e)[0].get("images") or {}).values())]
        if cand:
            precos.append(min(cand, key=lambda e: len(arte.itens(e)))["finalPrice"])
    if not precos:
        return ""
    return ("A PARTIR DE " if len(set(precos)) > 1 else "") + loja.preco(min(precos))


def story(trio, rotulo, n, total):
    """A mesma imagem do feed em 1080x1920 (Stories): as faixas no meio, logo e data em cima, codigo embaixo.
    Fica tudo fora das areas que o Instagram cobre (uns 250 px em cima e embaixo)."""
    import estudio
    SW, SH, Y = 1080, 1920, 300
    im = marca.fundo(SW, SH)
    alt = H // len(trio)
    tela = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    for j, (nome, url, itens) in enumerate(trio):          # sem logo e sem codigo dentro: vao nas pontas
        tela.alpha_composite(tira(nome, url, itens, rotulo, alt, False, False), (0, j * alt))
    marca.sombra_de(im, tela, 0, Y, forca=0.55, desfoque=18, desce=0)
    im.alpha_composite(tela, (0, Y))
    lg = marca.logo(240, 118)
    if lg is not None:
        marca.sombra_de(im, lg, (SW - lg.width) // 2, 92)
        im.alpha_composite(lg, ((SW - lg.width) // 2, 92))
    d = ImageDraw.Draw(im)
    topo = f"LOJA DE {rotulo}" + (f"   •   {n}/{total}" if total > 1 else "")
    estudio.escrever(d, (SW / 2, 256), topo, estudio.titulo(44), estudio.BRANCO, "mm", 3)
    f = estudio.titulo(52)
    larg = d.textlength("CÓDIGO LORIVAS", font=f)
    x = (SW - larg) / 2
    estudio.escrever(d, (x, Y + H + 62), "CÓDIGO ", f, estudio.BRANCO, "lm", 3)
    estudio.escrever(d, (x + d.textlength("CÓDIGO ", font=f), Y + H + 62), "LORIVAS", f, marca.DESTAQUE, "lm", 3)
    estudio.escrever(d, (SW / 2, Y + H + 112), "#EpicPartner", estudio.letra(28, "BarlowSemiCondensed-SemiBold"),
                     estudio.BRANCO, "mm", 2)
    return arte.jpg(im, 95)


def montar(dia, novas, previa, catalogo, ofertas, instagram=False, stories=None, da_loja=None, cartazes=None, conferir=False):
    """novas = [(nome, abas, fundo)]; previa = {chave do nome: secao do itemshop.gg}.
    Devolve ([jpg com ate 3 colecoes], [(nome, jpg da colecao sozinha)]).
    cartazes=[] recebe [(nome, jpg 1080x1350)]: cada colecao sozinha, em pe (pasta Separadas 4x5).
    conferir=True (previa): desenha cada faixa antes e tira as que sairam sem personagem ou item (ficam em FALHAS).
    Com stories=[] tambem enche essa lista com as versoes 1080x1920 (uma por imagem do feed)."""
    FALHAS.clear()
    ESCALA_RUIM.clear()
    arte._dados.clear()
    arte._dados.extend(e for e in ofertas if arte.itens(e))
    d = date.fromisoformat(dia)
    rotulo = f"{loja.MESES[d.month - 1]} {d.day}"
    tiras = []
    for nome, _, url in novas:
        if "envelopamento" in marca.chave(nome):       # regra do dono: envelopamento so vai na lista da legenda
            continue
        if SEM_BANNER & set(marca.chave(nome).split()):   # regra do dono: musica, sapatos e gestos/dancas nao ganham banner
            continue
        if da_loja is not None:                        # mesmas colecoes e itens do Telegram: a loja real
            itens = itens_das_ofertas(da_loja.get(nome) or [], nome)
        else:
            secao = previa.get(marca.chave(nome))
            itens = (itens_da_secao(secao, catalogo) if secao else {}) or sem_previa(nome, catalogo, ofertas, dia)
        if itens and conferir:
            try:
                boa = tem_arte(tira(nome, url, itens, rotulo, 450, True, True), url)
            except Exception as e:
                print("faixa nao saiu:", nome, repr(e))
                boa = False
            if not boa:
                print("faixa vazia, fora das imagens:", nome)
                FALHAS.append(nome)
                continue
        if itens:
            tiras.append((nome, url, itens))
        else:
            print("sem imagem:", nome)
            FALHAS.append(nome)
    # 10 imagens e o limite; no Instagram a 10a e o slide do codigo, entao ate 4 colecoes por imagem
    tiras = tiras[:36 if instagram else 30]
    juntas, inicio, total = [], 0, -(-len(tiras) // 3)
    if instagram:
        total = min(total, 9)
    for p in range(total):
        quantas = -(-(len(tiras) - inicio) // (total - p))
        trio, inicio = tiras[inicio:inicio + quantas], inicio + quantas
        alt = H // len(trio)
        tela = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        for j, (nome, url, itens) in enumerate(trio):
            tela.alpha_composite(tira(nome, url, itens, rotulo, alt, j == 0, j == len(trio) - 1), (0, j * alt))
        juntas.append(arte.jpg(tela, 95))
        if stories is not None:
            try:
                stories.append(story(trio, rotulo, p + 1, total))
            except Exception as e:                      # Stories sao extra: nunca seguram o feed
                print("sem a versao Stories:", repr(e))
    soltas = []
    for nome, url, itens in tiras:
        try:
            faixas.PRECO = preco_da_colecao(itens)
        except Exception as e:
            print("sem preco na separada:", nome, repr(e))
        try:
            soltas.append((nome, arte.jpg(tira(nome, url, itens, rotulo, 450, True, True), 95)))
            if cartazes is not None:
                cartazes.append((nome, arte.jpg(tira(nome, url, itens, rotulo, H, True, True), 95)))
        finally:
            faixas.PRECO = ""
    arte._cache.clear()
    return juntas, soltas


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
    juntas, soltas = montar(dia, novas, px.amanha(), real(px.URL_ITENS)["data"], [])
    for n, b in enumerate(juntas, 1):
        open(os.path.join(pasta, f"{n:02d}.jpg"), "wb").write(b)
    print([n for n, _ in soltas])
    folha = Image.new("RGB", (550 * len(juntas), 675), "white")
    for i in range(len(juntas)):
        folha.paste(Image.open(os.path.join(pasta, f"{i + 1:02d}.jpg")).resize((540, 675)), (550 * i, 0))
    folha.save(os.path.join(pasta, "folha.jpg"), quality=92)
