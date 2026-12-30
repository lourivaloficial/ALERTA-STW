import aviso
import urllib.error, html, io, json, os, re, sys, time, uuid, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
TOPICO = "loja"                  # sala do grupo (numero em topicos.json)
URL_LOJA = "https://fortnite-api.com/v2/shop?language=pt-BR"
ESTADO = "estado/ultima_loja.txt"
UA = {"User-Agent": "Mozilla/5.0 (alertas-lorivas)"}

W = 1280                 # largura das imagens
COLS = 5                 # cartoes por linha
MARGEM = 24
GAP = 14
CARD_W = (W - 2 * MARGEM - (COLS - 1) * GAP) // COLS
IMG_H = CARD_W
TXT_H = 66
CARD_H = IMG_H + TXT_H
ALTURA_MAX = 4200        # altura maxima de cada imagem (menos paginas)
HDR_SECAO = 58

RARIDADE = {
    "common": (150, 150, 150), "uncommon": (96, 170, 58), "rare": (73, 172, 242), "epic": (177, 91, 226),
    "legendary": (233, 141, 74), "mythic": (235, 200, 70), "icon": (53, 197, 196), "gaminglegends": (157, 77, 187),
    "frozen": (106, 176, 232), "marvel": (197, 51, 52), "dc": (84, 117, 199), "lava": (234, 141, 35),
    "shadow": (113, 113, 113), "slurp": (0, 233, 255), "dark": (190, 55, 189), "starwars": (231, 196, 19),
}


def fonte(negrito, tam):
    nome = "DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf"
    for pasta in ("/usr/share/fonts/truetype/dejavu/", "/usr/share/fonts/dejavu/"):
        try:
            return ImageFont.truetype(pasta + nome, tam)
        except Exception:
            pass
    return ImageFont.load_default()


import marca
from marca import sombra_de, sombra_quadros

PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "arte")   # imagens e fontes
MESES = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]


def fonte_titulo(tam):
    """Fonte condensada estilo Fortnite (Anton). Se o arquivo Anton-Regular.ttf nao estiver no repositorio, usa a padrao."""
    for p in (os.path.join(PASTA, "Anton-Regular.ttf"), "Anton-Regular.ttf"):
        try:
            return ImageFont.truetype(p, tam)
        except Exception:
            pass
    return fonte(True, int(tam * 0.78))


def dia_mes(data):
    """'12/12/26' -> ('DEZ', '12')"""
    try:
        dd, mm = data.split("/")[:2]
        return MESES[int(mm) - 1], str(int(dd))
    except Exception:
        return "", data


def texto_inclinado(im, xy, texto, f, fill, inclina=0.22, sombra=True):
    """Desenha texto inclinado (italico) com sombra, ancorado pelo canto superior esquerdo."""
    x, y = xy
    cam = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dc = ImageDraw.Draw(cam)
    if sombra:
        dc.text((x + 4, y + 5), texto, font=f, fill=(0, 0, 0, 140))
    dc.text((x, y), texto, font=f, fill=fill)
    base = y + f.size * 0.95
    cam = cam.transform(cam.size, Image.AFFINE, (1, inclina, -inclina * base, 0, 1, 0), Image.BICUBIC)
    im.alpha_composite(cam)


def abrir(req, timeout=120, tentativas=4):
    """urlopen com novas tentativas quando a rede cai (erro de conexao ou 429/5xx)."""
    erro = None
    for k in range(tentativas):
        try:
            return urllib.request.urlopen(req, timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise
            erro = e
        except Exception as e:
            erro = e
        print(f"falha de rede ({erro}); tentativa {k + 1}/{tentativas}")
        time.sleep(3 * (k + 1))
    raise erro


def baixar(url, tentativas=3):
    if os.environ.get("SEM_IMAGENS") or not url:
        return None
    for _ in range(tentativas):
        try:
            req = urllib.request.Request(url, headers=UA)
            return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGBA")
        except Exception:
            pass
    return None


def preco(n):
    return f"{n:,}".replace(",", ".")


def montar_cartoes(entradas):
    """Transforma as entradas da API em cartoes simples."""
    cartoes = []
    for e in entradas:
        br = e.get("brItems") or []
        carros = e.get("cars") or []
        bundle = e.get("bundle")
        if not br and not carros:
            continue  # faixas do Festival (so musica) ficam de fora
        if br:
            it = br[0]
            raridade = (it.get("series") or {}).get("backendValue") if False else None
            rar = it["rarity"]["value"] if it.get("rarity") else "common"
            nome = it.get("name") or "Item"
            img = (it.get("images") or {}).get("icon") or (it.get("images") or {}).get("featured")
        else:
            it = carros[0]
            rar = it["rarity"]["value"] if it.get("rarity") else "common"
            nome = it.get("name") or "Carro"
            img = (it.get("images") or {}).get("large") or (it.get("images") or {}).get("small")
        extra = len(br) + len(carros) - 1
        eh_pacote = bool(bundle)
        if bundle:
            nome = bundle.get("name") or nome
            img = bundle.get("image") or img
        elif extra > 0:
            nome = f"{nome} +{extra}"
            nd = (e.get("newDisplayAsset") or {}).get("renderImages") or []
            if nd:
                img = nd[0].get("image") or img
        layout = e.get("layout") or {}
        cartoes.append({
            "nome": nome, "rar": rar, "img": img, "pacote": eh_pacote, "carro": (not br),
            "final": e.get("finalPrice", 0), "regular": e.get("regularPrice", 0),
            "secao": layout.get("name") or "Itens avulsos", "ordem": layout.get("index") if layout else None,
            "prioridade": e.get("sortPriority", 0),
        })
    # ordena secoes pelo indice da propria loja; avulsos por ultimo
    def chave(c):
        return (c["ordem"] is None, c["ordem"] if c["ordem"] is not None else 0, c["secao"], -c["prioridade"])
    cartoes.sort(key=chave)
    return cartoes


def cor_escura(c, f=0.45):
    return tuple(int(x * f) for x in c)


def cabecalho(im, d, titulo, data, pagina, total, primeira, logo):
    y = 0
    if primeira:
        if logo:
            im.alpha_composite(logo, (MARGEM, 22))
            tx = MARGEM + logo.width + 28
        else:
            tx = MARGEM
        d.text((tx, 34), "LOJA DE ITENS", font=fonte(True, 48), fill="white")
        d.text((tx, 100), f"{data}  •  {titulo}", font=fonte(False, 22), fill=marca.GELO)
        d.text((tx, 138), "USE O CÓDIGO LORIVAS", font=fonte(True, 26), fill=marca.DESTAQUE)
        return 210
    d.text((MARGEM, 30), "LOJA DE ITENS", font=fonte(True, 30), fill="white")
    d.text((MARGEM + 270, 38), f"{data}  •  página {pagina}/{total}", font=fonte(False, 20), fill=marca.GELO)
    d.text((W - MARGEM, 36), "USE O CÓDIGO LORIVAS", font=fonte(True, 22), fill=marca.DESTAQUE, anchor="ra")
    return 90


def moeda(d, x, y, t, icone):
    if icone:
        return icone
    d.ellipse([x, y, x + t, y + t], fill=(70, 150, 255), outline=(215, 238, 255), width=2)
    d.text((x + t / 2, y + t / 2), "V", font=fonte(True, int(t * 0.65)), fill="white", anchor="mm")
    return None


def cartao(im, d, c, x, y, img, vb):
    cor = RARIDADE.get(c["rar"], (150, 150, 150))
    d.rounded_rectangle([x, y, x + CARD_W, y + CARD_H], 14, fill=marca.CARTAO, outline=cor, width=3)
    # area da imagem
    base = Image.new("RGBA", (CARD_W - 6, IMG_H - 3), cor_escura(cor, 0.5) + (255,))
    if img is not None:
        im2 = ImageOps.fit(img, (CARD_W - 6, IMG_H - 3), Image.LANCZOS)
        base.alpha_composite(im2)
    mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, base.width - 1, base.height + 20], 11, fill=255)
    im.paste(base, (x + 3, y + 3), mask)
    d = ImageDraw.Draw(im)
    if c["pacote"]:
        d.rounded_rectangle([x + 8, y + 8, x + 84, y + 30], 8, fill=marca.DESTAQUE)
        d.text((x + 46, y + 19), "PACOTE", font=fonte(True, 12), fill=marca.MARINHO, anchor="mm")
    # nome (reduz a fonte se nao couber)
    tam = 17
    f = fonte(True, tam)
    nome = c["nome"]
    while d.textlength(nome, font=f) > CARD_W - 16 and tam > 11:
        tam -= 1
        f = fonte(True, tam)
    while d.textlength(nome, font=f) > CARD_W - 16 and len(nome) > 3:
        nome = nome[:-2]
    if nome != c["nome"]:
        nome = nome.rstrip() + "…"
    d.text((x + CARD_W / 2, y + IMG_H + 17), nome, font=f, fill="white", anchor="mm")
    # preco
    p = preco(c["final"])
    fp = fonte(True, 22)
    wp = d.textlength(p, font=fp)
    total = 24 + 6 + wp
    if c["regular"] and c["regular"] > c["final"]:
        fr = fonte(False, 15)
        r = preco(c["regular"])
        total += 8 + d.textlength(r, font=fr)
    x0 = x + (CARD_W - total) / 2
    yc = y + IMG_H + 46
    if vb is not None:
        im.alpha_composite(vb.resize((24, 24), Image.LANCZOS), (int(x0), int(yc - 12)))
    else:
        moeda(d, x0, yc - 12, 24, None)
    d.text((x0 + 30, yc), p, font=fp, fill=marca.DESTAQUE, anchor="lm")
    if c["regular"] and c["regular"] > c["final"]:
        xr = x0 + 30 + wp + 8
        d.text((xr, yc), r, font=fr, fill=marca.APAGADO, anchor="lm")
        d.line([xr, yc, xr + d.textlength(r, font=fr), yc], fill=marca.APAGADO, width=2)


def fundo(h):
    return marca.fundo(W, h)


def distribuir(cartoes, altura_max=None):
    """Divide cartoes e titulos de secao em paginas de altura limitada."""
    paginas, atual, h = [], [], 0
    prim = True
    teto = altura_max or ALTURA_MAX
    limite = lambda prim: teto - (210 if prim else 90) - MARGEM
    fila = []
    sec = None
    for c in cartoes:
        if c["secao"] != sec:
            sec = c["secao"]
            fila.append(("secao", sec))
        fila.append(("cartao", c))
    # monta linhas
    linhas = []   # ("secao", nome) ou ("linha", [cartoes])
    for t, v in fila:
        if t == "secao":
            linhas.append(("secao", v))
        else:
            if linhas and linhas[-1][0] == "linha" and len(linhas[-1][1]) < COLS:
                linhas[-1][1].append(v)
            else:
                linhas.append(("linha", [v]))
    pagina, h = [], 0
    for i, (t, v) in enumerate(linhas):
        alt = HDR_SECAO if t == "secao" else CARD_H + GAP
        # nao deixa titulo de secao sozinho no fim da pagina
        extra = (CARD_H + GAP) if t == "secao" else 0
        if pagina and h + alt + extra > limite(not paginas):
            paginas.append(pagina)
            pagina, h = [], 0
        pagina.append((t, v)); h += alt
    if pagina:
        paginas.append(pagina)
    return paginas


def distribuir_equilibrado(cartoes):
    """Mesmo numero de paginas, mas com alturas parecidas (sem pagina final quase vazia)."""
    base = distribuir(cartoes)
    n = len(base)
    melhor = base
    for teto in range(ALTURA_MAX - 150, 1500, -150):
        tentativa = distribuir(cartoes, teto)
        if len(tentativa) > n:
            break
        melhor = tentativa
    return melhor


def renderizar(paginas, data, total_itens, logo, imagens, vb):
    saidas = []
    n = len(paginas)
    for i, pag in enumerate(paginas, 1):
        primeira = (i == 1)
        hdr = 210 if primeira else 90
        corpo = sum(HDR_SECAO if t == "secao" else CARD_H + GAP for t, _ in pag)
        H = hdr + corpo + MARGEM
        im = fundo(H)
        d = ImageDraw.Draw(im)
        y = cabecalho(im, d, f"{total_itens} itens", data, i, n, primeira, logo)
        for t, v in pag:
            if t == "secao":
                d.rounded_rectangle([MARGEM, y + 4, W - MARGEM, y + HDR_SECAO - 8], 14, fill=marca.DESTAQUE)
                d.text((MARGEM + 20, y + HDR_SECAO / 2 - 2), v.upper(), font=fonte(True, 24), fill=marca.MARINHO, anchor="lm")
                y += HDR_SECAO
            else:
                for j, c in enumerate(v):
                    x = MARGEM + j * (CARD_W + GAP)
                    cartao(im, d, c, x, y, imagens.get(c["img"]), vb)
                    d = ImageDraw.Draw(im)
                y += CARD_H + GAP
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "JPEG", quality=90)
        saidas.append(buf.getvalue())
    return saidas


def carregar_logo():
    return marca.logo(300, 160)


def enviar_album(imagens_jpg, legenda):
    b = uuid.uuid4().hex
    midia = []
    for i in range(len(imagens_jpg)):
        item = {"type": "photo", "media": f"attach://f{i}"}
        if i == 0 and legenda:
            item["caption"] = marca.emojis(legenda)
            item["parse_mode"] = "HTML"
        midia.append(item)
    corpo = b""
    for k, v in (("chat_id", TELEGRAM_CHAT_ID), *marca.fio(TOPICO, TELEGRAM_CHAT_ID).items(), ("media", json.dumps(midia))):
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for i, jpg in enumerate(imagens_jpg):
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="f{i}"; filename="loja{i}.jpg"\r\n'
                  f'Content-Type: image/jpeg\r\n\r\n').encode() + jpg + b"\r\n"
    corpo += f"--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMediaGroup", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    resp = json.loads(abrir(req, 120).decode())
    return [m["message_id"] for m in resp.get("result", [])]


# ---------- capas por secao ----------
CONTATO_URL = "https://t.me/lorivasvb"
TEXTO_BOTAO = "💬 Comprar / Falar comigo"
APAGAR_ANTERIOR = True   # apaga a loja anterior do grupo quando posta a nova
ESPERA_MAX_MIN = 18      # quanto tempo espera a loja nova aparecer na API
INCLUIR_GRADE = True     # True = depois das capas manda tambem a grade com todos os itens e precos
CAPA_H = 560
MAX_CAPAS = 10           # o Telegram aceita ate 10 imagens por album


def hex_cor(h, padrao):
    try:
        h = (h or "").lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return padrao


def agrupar_secoes(entradas):
    """Agrupa as entradas por secao da loja, na ordem da propria loja (avulsos por ultimo)."""
    grupos = {}
    for e in entradas:
        if not (e.get("brItems") or e.get("cars")):
            continue                       # faixas do Festival ficam de fora
        l = e.get("layout") or {}
        chave = (l.get("index") is None, l.get("index") or 0, (l.get("name") or "Itens avulsos").strip())
        grupos.setdefault(chave, []).append(e)
    return [{"nome": k[2], "entradas": v} for k, v in sorted(grupos.items(), key=lambda kv: kv[0][:2])]


def artes_da_secao(entradas, maximo=3):
    """Ate 3 imagens para a capa: personagens de corpo inteiro primeiro, depois icones."""
    por_preco = sorted(entradas, key=lambda e: -(e.get("finalPrice") or 0))
    corpo, icones, vistos = [], [], set()
    for e in por_preco:
        for it in (e.get("brItems") or [])[:1]:
            im = it.get("images") or {}
            tipo = (it.get("type") or {}).get("value")
            if tipo == "outfit" and im.get("featured") and im["featured"] not in vistos:
                vistos.add(im["featured"]); corpo.append(im["featured"])
            elif im.get("icon") and im["icon"] not in vistos:
                vistos.add(im["icon"]); icones.append(im["icon"])
        for c in (e.get("cars") or [])[:1]:
            im = c.get("images") or {}
            u = im.get("large") or im.get("small")
            if u and u not in vistos:
                vistos.add(u); icones.append(u)
    if corpo:
        return [("corpo", u) for u in corpo[:maximo]]
    return [("icone", u) for u in icones[:maximo]]


def marcar_secoes(secoes, data_loja):
    """Marca secoes novas (entraram hoje) e secoes que saem hoje da loja."""
    for sec in secoes:
        ents = sec["entradas"]
        n = len(ents)
        entra = sum(1 for e in ents if (e.get("inDate") or "")[:10] >= data_loja)
        sai = sum(1 for e in ents if (e.get("outDate") or "9999")[:10] <= data_loja)
        avulso = sec["nome"] == "Itens avulsos"
        sec["nova"] = (not avulso) and n > 0 and entra / n >= 0.75
        sec["ultimo"] = (not avulso) and n > 0 and sai / n >= 0.75
    return secoes


def nota_secao(sec):
    ents = sec["entradas"]
    n_outfits = sum(1 for e in ents for it in (e.get("brItems") or [])[:1] if (it.get("type") or {}).get("value") == "outfit")
    return (1 if sec.get("nova") else 0, n_outfits, len(ents))


def encaixar(d, texto, largura, tam_max, tam_min, linhas_max, fn=None):
    """Maior fonte em que o texto cabe em ate `linhas_max` linhas; devolve (fonte, linhas)."""
    fn = fn or (lambda t: fonte(True, t))
    for tam in range(tam_max, tam_min - 1, -4):
        f = fn(tam)
        linhas, atual = [], ""
        for p in texto.split():
            t = (atual + " " + p).strip()
            if d.textlength(t, font=f) <= largura:
                atual = t
            else:
                linhas.append(atual); atual = p
        linhas.append(atual)
        if len(linhas) <= linhas_max and all(d.textlength(l, font=f) <= largura for l in linhas):
            return f, linhas
    f = fn(tam_min)
    return f, texto.split()[:linhas_max]


def carregar_logo_capa(altura=104):
    return marca.logo(LP - 40, altura)      # nunca passa da largura do painel esquerdo


def capa_secao(sec, data, imagens, vb):
    ents = sec["entradas"]
    c0 = (ents[0].get("colors") or {})
    cor_a, cor_b = marca.AZUL_CLARO, marca.AZUL
    im = Image.new("RGBA", (W, CAPA_H))
    px = im.load()
    for x in range(W):                       # degrade horizontal: escuro a esquerda (texto), cor da secao a direita
        t = x / (W - 1)
        c = tuple(int(cor_escura(cor_a, 0.35)[k] * (1 - t) + cor_b[k] * t) for k in range(3))
        for y in range(CAPA_H):
            px[x, y] = c + (255,)
    d = ImageDraw.Draw(im)
    # artes
    artes = artes_da_secao(ents)
    figs = []
    for tipo, u in artes:
        a = imagens.get(u)
        if a is None:
            continue
        if tipo == "corpo":
            a = ImageOps.contain(a, (520, CAPA_H + 40))
        else:
            a = ImageOps.contain(a, (400, 400))
        figs.append((tipo, a))
    if figs:
        n = len(figs)
        centro_x = 650 if n > 1 else 700
        ordem = list(range(n))
        # o do meio fica na frente: desenha os das pontas primeiro
        ordem.sort(key=lambda k: abs(k - (n - 1) / 2), reverse=True)
        passo = 190 if figs[0][0] == "corpo" else 280
        for k in ordem:
            tipo, a = figs[k]
            cx = centro_x + int((k - (n - 1) / 2) * passo)
            if tipo == "corpo":
                y = CAPA_H - a.height + 30 if a.height > CAPA_H else CAPA_H - a.height
                im.alpha_composite(a, (cx - a.width // 2, y))
            else:
                m = Image.new("L", a.size, 0)
                ImageDraw.Draw(m).rounded_rectangle([0, 0, a.width - 1, a.height - 1], 28, fill=255)
                sombra = Image.new("RGBA", a.size, (0, 0, 0, 90))
                y = (CAPA_H - a.height) // 2
                im.paste(sombra, (cx - a.width // 2 + 8, y + 10), m)
                im.paste(a, (cx - a.width // 2, y), m)
    # sombra para o texto da esquerda ficar legivel
    sh = Image.new("RGBA", (W, CAPA_H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    for x in range(0, 760):
        sd.line([(x, 0), (x, CAPA_H)], fill=(0, 0, 0, int(150 * (1 - x / 760))))
    im.alpha_composite(sh)
    sh2 = Image.new("RGBA", (W, CAPA_H), (0, 0, 0, 0))     # sombra a direita para o dia aparecer bem
    sd2 = ImageDraw.Draw(sh2)
    for x in range(W - 420, W):
        sd2.line([(x, 0), (x, CAPA_H)], fill=(0, 0, 0, int(120 * (x - (W - 420)) / 420)))
    im.alpha_composite(sh2)
    d = ImageDraw.Draw(im)
    # textos
    logo = carregar_logo_capa()
    if logo is not None:
        im.alpha_composite(logo, (40, 20))
        d.text((40 + logo.width + 20, 20 + logo.height // 2), "LOJA DE ITENS",
               font=fonte_titulo(34), fill=marca.GELO, anchor="lm")
    else:
        d.text((48, 40), "LOJA DE ITENS", font=fonte_titulo(34), fill=marca.GELO)
    for tam_max in range(110, 51, -6):          # maior letra que cabe na altura disponivel
        f, linhas = encaixar(d, sec["nome"].upper(), 540, tam_max, tam_max, 3, fonte_titulo)
        if len(linhas) * f.size * 1.08 <= 235 and all(d.textlength(l, font=f) <= 540 for l in linhas):
            break
    y = 140
    for l in linhas:
        texto_inclinado(im, (48, y), l, f, (255, 255, 255, 255))
        y += int(f.size * 1.08)
    d = ImageDraw.Draw(im)
    # bloco da direita: FORTNITE + dia grande + "Data da loja" (estilo dos banners)
    mes, dia = dia_mes(data)
    xr = W - 48
    d.text((xr + 3, 120 + 4), "FORTNITE", font=fonte_titulo(60), fill=(0, 0, 0, 150), anchor="ra")
    d.text((xr, 120), "FORTNITE", font=fonte_titulo(60), fill="white", anchor="ra")
    d.text((xr + 4, 178 + 5), f"{mes} {dia}", font=fonte_titulo(150), fill=(0, 0, 0, 150), anchor="ra")
    d.text((xr, 178), f"{mes} {dia}", font=fonte_titulo(150), fill="white", anchor="ra")
    d.text((xr, 376), "DATA DA LOJA", font=fonte(False, 22), fill=marca.GELO, anchor="ra")
    n_it = len(ents)
    y = max(y + 24, 380)
    fw = fonte(True, 30)
    xc = 48
    etiquetas = [(f"{n_it} ITEM" if n_it == 1 else f"{n_it} ITENS", marca.DESTAQUE, marca.CARTAO)]
    if sec.get("nova"):
        etiquetas.append(("NOVO", (60, 200, 120), (10, 40, 25)))
    if sec.get("ultimo"):
        etiquetas.append(("ÚLTIMO DIA", (230, 60, 60), (255, 255, 255)))
    for texto_chip, fundo_chip, cor_txt in etiquetas:
        tw = d.textlength(texto_chip, font=fw)
        d.rounded_rectangle([xc, y, xc + tw + 44, y + 58], 29, fill=fundo_chip)
        d.text((xc + 22, y + 29), texto_chip, font=fw, fill=cor_txt, anchor="lm")
        xc += tw + 44 + 14
    d.text((W - 36, CAPA_H - 26), "USE O CÓDIGO LORIVAS", font=fonte(True, 22), fill=marca.DESTAQUE, anchor="rm")
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=90)
    return buf.getvalue()


# ---------- um quadro por secao (estilo dos canais profissionais) ----------
SELO_NO_QUADRO = False     # True = poe o selo 'USE O CODIGO LORIVAS' em cada banner (repetitivo)
FORMATO_NOVO = True         # True = loja completa + banners so do que chegou (loja_nova.py)
QUADROS_POR_SECAO = True    # True = cada secao da loja vira uma imagem propria com legenda
MAX_QUADROS = 40            # seguranca: no maximo tantas secoes
LP = 340                    # largura do painel esquerdo do quadro
ALTURA_PARTE = 3400         # secao muito grande e dividida em partes (altura maxima de cada imagem)
PAUSA_ENVIO = 2             # segundos entre uma publicacao e outra (evita limite do Telegram)
MESES_EXT = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
             "setembro", "outubro", "novembro", "dezembro"]


def ate_quando(sec):
    datas = [(e.get("outDate") or "")[:10] for e in sec["entradas"] if e.get("outDate")]
    if not datas:
        return ""
    try:
        _, m, dd = min(datas).split("-")
        return f"{int(dd)} de {MESES_EXT[int(m) - 1]}"
    except Exception:
        return ""


def misturar(c1, c2, t):
    return tuple(int(c1[k] * (1 - t) + c2[k] * t) for k in range(3))


def tile_quadro(im, c, x, y, w, h, base_cor, img, vb, largo, degrade=(0, 14, 58), selo_cor=marca.MARINHO, riscado=marca.APAGADO, escala=1.0):
    px = lambda v: int(round(v * escala))     # textos crescem junto com o quadro
    ov = Image.new("RGBA", (w, h), base_cor + (255,))
    if img is not None:
        ov.alpha_composite(ImageOps.fit(img, (w, h), Image.LANCZOS, centering=(0.5, 0.0 if largo else 0.1)))   # corta por baixo: rosto sempre visivel
    sombra = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sombra)
    faixa = px(104 if largo else 86)
    for i in range(faixa):
        sd.line([(0, h - faixa + i), (w, h - faixa + i)], fill=degrade + (int(235 * (i / faixa) ** 1.1),))
    ov.alpha_composite(sombra)
    d = ImageDraw.Draw(ov)
    desc = (c["regular"] or 0) - (c["final"] or 0)
    if c["pacote"] and desc > 0:
        txt = f"{preco(desc)} V-BUCKS DE DESCONTO"
        f = fonte(True, px(12))
        tw = d.textlength(txt, font=f)
        d.rounded_rectangle([px(10), px(10), px(10) + tw + px(18), px(32)], px(11), fill=(255, 255, 255))
        d.text((px(19), px(21)), txt, font=f, fill=selo_cor, anchor="lm")
    # nome
    tam = px(22 if largo else 17)
    f = fonte(True, tam)
    nome = c["nome"]
    while d.textlength(nome, font=f) > w - px(24) and tam > 11:
        tam -= 1
        f = fonte(True, tam)
    while d.textlength(nome, font=f) > w - px(24) and len(nome) > 3:
        nome = nome[:-2]
    if nome != c["nome"]:
        nome = nome.rstrip() + "…"
    yn = h - px(50 if largo else 44)
    d.text((px(12), yn), nome, font=f, fill="white", anchor="lm")
    # preco
    ic = px(22 if largo else 19)
    yp = h - px(24 if largo else 21)
    xp = px(12)
    if vb is not None:
        ov.alpha_composite(vb.resize((ic, ic), Image.LANCZOS), (xp, yp - ic // 2))
    else:
        d.ellipse([xp, yp - ic // 2, xp + ic, yp + ic // 2], fill=(70, 150, 255), outline=(215, 238, 255), width=2)
        d.text((xp + ic / 2, yp), "V", font=fonte(True, int(ic * 0.65)), fill="white", anchor="mm")
    fp = fonte(True, px(20 if largo else 17))
    p = preco(c["final"])
    d.text((xp + ic + px(6), yp), p, font=fp, fill="white", anchor="lm")
    if c["regular"] and c["regular"] > c["final"]:
        fr = fonte(False, px(14 if largo else 12))
        r = preco(c["regular"])
        xr = xp + ic + px(6) + d.textlength(p, font=fp) + px(8)
        d.text((xr, yp), r, font=fr, fill=riscado, anchor="lm")
        d.line([xr, yp, xr + d.textlength(r, font=fr), yp], fill=riscado, width=2)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], 16, fill=255)
    im.paste(ov, (x, y), mask)


def eh_largo(c):
    """So pacotes com desconto e carros usam faixa larga; item avulso fica quadrado (arte nao corta)."""
    return bool(c.get("carro")) or (c["pacote"] and (c["regular"] or 0) > (c["final"] or 0))


def linhas_do_quadro(cartoes, rw, gap=12, imagens=None):
    """Devolve lista de linhas: cada linha = (altura, [(cartao, x_relativo, largura, largo)])."""
    largos = [c for c in cartoes if eh_largo(c)]
    itens = [c for c in cartoes if not eh_largo(c)]
    imagens = imagens or {}

    def alt_largo(cs, larg):
        """Altura da faixa: acompanha a proporcao da arte (ate um limite), para nao cortar o rosto."""
        hs = []
        for c in cs:
            a = imagens.get(c["img"])
            if a is not None and a.height:
                hs.append(larg / (a.width / a.height))
        return int(max(190, min(340, max(hs)))) if hs else 190

    linhas = []
    i = 0
    while i < len(largos):
        if len(largos) - i == 1:
            linhas.append((alt_largo([largos[i]], rw), [(largos[i], 0, rw, True)])); i += 1
        else:
            w2 = (rw - gap) // 2
            linhas.append((alt_largo(largos[i:i + 2], w2), [(largos[i], 0, w2, True), (largos[i + 1], w2 + gap, w2, True)])); i += 2
    n = len(itens)
    cols = 3 if n <= 6 else (4 if n <= 16 else 5)
    w = (rw - (cols - 1) * gap) // cols
    for j in range(0, n, cols):
        grupo = itens[j:j + cols]
        linhas.append((w, [(c, k * (w + gap), w, False) for k, c in enumerate(grupo)]))
    return linhas


def linhas_poucos(cartoes, rw, util, gap=12):
    """Ate 4 itens: cartoes grandes e centralizados (mesmo formato de linhas_do_quadro)."""
    n = len(cartoes)
    if n == 1:
        w = min(rw, 560)                                    # grande, sem exagero
        return [(min(util, int(w * 1.3)), [(cartoes[0], (rw - w) // 2, w, False)])]
    w = (rw - gap) // 2
    if n == 2:
        return [(min(util, int(w * 1.5)), [(c, k * (w + gap), w, False) for k, c in enumerate(cartoes)])]
    lado = min(w, (util - gap) // 2)
    linhas = []
    for j in range(0, n, 2):
        par = cartoes[j:j + 2]
        x0 = (rw - len(par) * lado - (len(par) - 1) * gap) // 2
        linhas.append((lado, [(c, x0 + k * (lado + gap), lado, False) for k, c in enumerate(par)]))
    return linhas


def sirene(d, x, y, t):
    """Desenha uma sirene de alerta (estilo do emoji) com t pixels de altura."""
    cx = x + t / 2
    d.rounded_rectangle([x + t * 0.08, y + t * 0.74, x + t * 0.92, y + t * 0.98], int(t * 0.08), fill=(40, 90, 200), outline="white", width=2)
    d.pieslice([x + t * 0.14, y + t * 0.18, x + t * 0.86, y + t * 1.0], 180, 360, fill=(255, 60, 60), outline="white", width=2)
    d.rectangle([x + t * 0.14 + 2, y + t * 0.59, x + t * 0.86 - 2, y + t * 0.74], fill=(255, 60, 60))
    d.line([(cx - t * 0.14, y + t * 0.5), (cx - t * 0.14, y + t * 0.34)], fill=(255, 200, 200), width=3)
    for dx, dy in ((-0.5, -0.02), (0.0, -0.12), (0.5, -0.02)):       # raios de luz
        d.line([(cx + dx * t * 0.8, y + t * 0.18 + dy * t), (cx + dx * t * 1.0, y + t * 0.02 + dy * t)], fill=(255, 235, 120), width=3)


ALTURA_ALTA = 1400          # a partir desta altura o lado esquerdo desce para o meio


def quadros_secao(sec, data, imagens, vb, logo, alerta=False):
    ents = sec["entradas"]
    cartoes = montar_cartoes(ents)
    c0 = (ents[0].get("colors") or {})
    topo, fundo_b = marca.AZUL_CLARO, marca.AZUL          # cores da marca em todas as secoes
    FAIXA_ALERTA = False                        # True = faixa vermelha no topo
    EX = 52 if (alerta and FAIXA_ALERTA) else 0
    base_res = 150 if alerta else 70
    tile_cor = (24, 92, 200)
    GAP_Q = 12
    PAD = 24
    X0 = LP + 8
    RW = W - PAD - X0
    artes = [u for t, u in artes_da_secao(ents, 1) if t == "corpo"]
    arte = imagens.get(artes[0]) if (artes and sec["nome"] != "Itens avulsos") else None
    H_MIN = 1040 if arte is not None else 760
    poucos = 0 < len(cartoes) <= 4 and not any(eh_largo(c) for c in cartoes)
    escala = {1: 1.6, 2: 1.6}.get(len(cartoes), 1.4) if poucos else 1.0
    linhas = (linhas_poucos(cartoes, RW, H_MIN - 2 * PAD, GAP_Q) if poucos
              else linhas_do_quadro(cartoes, RW, GAP_Q, imagens))
    base = sum(l[0] for l in linhas)
    total = 2 * PAD + base + GAP_Q * (len(linhas) - 1)
    if base and total < H_MIN and not poucos:                    # poucos itens: estica os cartoes para preencher o quadro
        f_alt = min(1.7, (H_MIN - 2 * PAD - GAP_Q * (len(linhas) - 1)) / base)
        linhas = [(int(l[0] * f_alt), l[1]) for l in linhas]
    # divide em partes se for muito alta
    partes, atual, h = [], [], 0
    for ln in linhas:
        if atual and h + ln[0] + GAP_Q > ALTURA_PARTE - 2 * PAD:
            partes.append(atual); atual, h = [], 0
        atual.append(ln); h += ln[0] + GAP_Q
    if atual:
        partes.append(atual)
    mes, dia = dia_mes(data)
    saidas = []
    for pi, parte in enumerate(partes, 1):
        corpo_h = sum(l[0] + GAP_Q for l in parte)
        H = max(H_MIN, 2 * PAD + corpo_h - GAP_Q) + EX
        g = Image.linear_gradient("L").resize((W, H), Image.BICUBIC)
        im = ImageOps.colorize(g, topo, fundo_b).convert("RGBA")
        d = ImageDraw.Draw(im)
        # --- painel esquerdo ---
        mes_dia = f"{mes} {dia}"
        larg_nome = LP - 56
        for tam_max in range(92, 35, -4):
            f, ls = encaixar(d, sec["nome"].upper(), larg_nome, tam_max, tam_max, 4, fonte_titulo)
            if all(d.textlength(l, font=f) <= larg_nome for l in ls) and len(ls) * f.size * 1.08 <= 330:
                break
        chips = [(f"{len(cartoes)} ITEM" if len(cartoes) == 1 else f"{len(cartoes)} ITENS", marca.DESTAQUE, marca.CARTAO)]
        if sec.get("nova"):
            chips.append(("NOVO", (60, 200, 120), (10, 40, 25)))
        if sec.get("ultimo"):
            chips.append(("ÚLTIMO DIA", (230, 60, 60), (255, 255, 255)))
        if len(partes) > 1:
            chips.append((f"PARTE {pi}/{len(partes)}", (255, 255, 255), marca.CARTAO))
        y = 28 + EX
        alt_logo = logo.height + 14 if logo is not None else 0
        parceria = marca.logo_parceria(sec["nome"], LP - 44, 260)     # a logo da colaboracao no lugar do nome
        alt_nome = parceria.height if parceria is not None else int(len(ls) * f.size * 1.08)
        y_nome_fim = y + alt_logo + 48 + 74 + alt_nome + 20
        # arte do personagem (se houver) e quanto descer o bloco nas imagens altas
        a, desce = None, 0
        if arte is not None and H >= 760:
            a = arte
            bb = a.getbbox()                       # tira a margem transparente para o personagem ficar grande
            if bb:
                a = a.crop(bb)
            alt_max = H - base_res - (y_nome_fim + 50)
            a = ImageOps.contain(a, (LP + 50, min(1000, alt_max))) if alt_max >= 220 else None
        if H >= ALTURA_ALTA:                       # imagem alta: logo, nome e arte descem juntos para o meio
            fim = y_nome_fim + (50 + a.height if a is not None else 64)
            desce = max(0, (H - base_res - fim) // 2)
        y += desce
        y_nome_fim += desce
        if logo is not None:                       # logo grande, na largura do painel
            sombra_de(im, logo, (LP - logo.width) // 2, y)
            im.alpha_composite(logo, ((LP - logo.width) // 2, y))
            y += alt_logo
        tx, anc = (LP // 2, "ma") if parceria is not None else (28, "la")
        d.text((tx, y), "LOJA DE ITENS", font=fonte_titulo(30), fill=marca.GELO, anchor=anc)
        y += 48
        d.text((tx, y), mes_dia, font=fonte_titulo(52), fill=marca.DESTAQUE, anchor=anc)
        y += 74
        # arte do personagem fica atras do texto
        if a is not None:
            topo_min = y_nome_fim + 50
            alt_livre = H - base_res - topo_min
            y_art = topo_min + max(0, alt_livre - a.height) // 2 if H < ALTURA_ALTA else topo_min
            sombra_de(im, a, max(-6, (LP - a.width) // 2 + 4), y_art, 0.45, 16, 14)
            im.alpha_composite(a, (max(-6, (LP - a.width) // 2 + 4), y_art))
        if parceria is not None:
            sombra_de(im, parceria, (LP - parceria.width) // 2, y)
            im.alpha_composite(parceria, ((LP - parceria.width) // 2, y))
            y += parceria.height
        else:
            for l in ls:
                texto_inclinado(im, (28, y), l, f, (255, 255, 255, 255))
                y += int(f.size * 1.08)
        d = ImageDraw.Draw(im)
        y += 30
        fw = fonte(True, 20)
        fileiras, xc = [[]], 28
        for tc, fc, cc in chips:
            tw = d.textlength(tc, font=fw) + 30
            if xc + tw > LP - 8 and xc > 28:
                fileiras.append([]); xc = 28
            fileiras[-1].append((tc, fc, cc, tw))
            xc += tw + 10
        for k, fileira in enumerate(fileiras):
            xc = 28 if parceria is None else (LP - sum(c[3] for c in fileira) - 10 * (len(fileira) - 1)) / 2
            y += 46 if k else 0
            for tc, fc, cc, tw in fileira:
                d.rounded_rectangle([xc, y, xc + tw, y + 38], 19, fill=fc)
                d.text((xc + 15, y + 19), tc, font=fw, fill=cc, anchor="lm")
                xc += tw + 10
        # selo do codigo no rodape
        if alerta:
            fa = fonte_titulo(52)
            d.rounded_rectangle([28, H - 132, LP - 12, H - 36], 18, fill=(215, 35, 45), outline=(255, 255, 255), width=3)
            d.text((LP // 2 + 8, H - 88), "SAI ÀS 21H", font=fa, fill="white", anchor="mm")
            d.text((LP // 2 + 8, H - 52), "HORÁRIO DE BRASÍLIA", font=fonte(True, 13), fill=(255, 225, 225), anchor="mm")
        if SELO_NO_QUADRO:
            txt = "USE O CÓDIGO LORIVAS"
            fb = fonte(True, 19)
            tw = d.textlength(txt, font=fb)
            d.rounded_rectangle([28, H - 66, 28 + tw + 28, H - 26], 20, fill=marca.DESTAQUE)
            d.text((42, H - 46), txt, font=fb, fill=marca.MARINHO, anchor="lm")
        # --- itens ---
        yy = PAD + EX + max(0, (H - EX - 2 * PAD - (corpo_h - GAP_Q)) // 2)
        caixas, topo_q = [], yy
        for alt, tiles in parte:
            caixas += [(X0 + xr, topo_q, wt, alt) for _, xr, wt, _ in tiles]
            topo_q += alt + GAP_Q
        sombra_quadros(im, caixas)
        for alt, tiles in parte:
            for c, xr, wt, largo in tiles:
                tile_quadro(im, c, X0 + xr, yy, wt, alt, tile_cor, imagens.get(c["img"]), vb, largo, escala=escala)
            yy += alt + GAP_Q
        d = ImageDraw.Draw(im)
        if alerta and FAIXA_ALERTA:                 # faixa vermelha de alerta no topo
            d.rectangle([0, 0, W, EX], fill=(205, 30, 40))
            d.rectangle([0, EX - 5, W, EX], fill=marca.DESTAQUE)
            ft = fonte_titulo(32)
            texto_f = "ÚLTIMA CHANCE   •   SAI DA LOJA ÀS 21H"
            tw = d.textlength(texto_f, font=ft)
            xc = (W - tw) / 2
            d.text((xc, (EX - 5) / 2), texto_f, font=ft, fill="white", anchor="lm")
            sirene(d, xc - 56, 9, 36)
            sirene(d, xc + tw + 18, 9, 36)
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "JPEG", quality=88)
        saidas.append(buf.getvalue())
    return saidas


MAX_NOMES = 6               # no maximo tantos nomes de skins na legenda de cada banner


def nomes_legenda(sec, limite=MAX_NOMES):
    nomes = []
    for e in sec["entradas"]:
        for it in (e.get("brItems") or [])[:1]:
            if (it.get("type") or {}).get("value") == "outfit" and it.get("name") and it["name"] not in nomes:
                nomes.append(it["name"])
    sn = sec["nome"].lower()
    nomes = [n for n in nomes if n.lower() not in sn and sn not in n.lower()]
    if sec["nome"] == "Itens avulsos":
        return [], 0
    return nomes[:limite], max(0, len(nomes) - limite)


def frase_principal(sec):
    """(nome, frase curta oficial em portugues) da skin mais cara da secao, se existir."""
    melhor = None
    for e in sec["entradas"]:
        for it in (e.get("brItems") or [])[:1]:
            if (it.get("type") or {}).get("value") != "outfit":
                continue
            desc = (it.get("description") or "").strip()
            if len(desc) < 10 or desc.lower() == (it.get("name") or "").lower():
                continue
            if melhor is None or (e.get("finalPrice") or 0) > melhor[0]:
                melhor = (e.get("finalPrice") or 0, it.get("name") or "", desc)
    return (melhor[1], melhor[2]) if melhor else None


def legendas_personalizadas():
    """Arquivo legendas.json (opcional): {"TMNT": "seu texto aqui"}. Se existir a secao, o texto dele substitui o automatico."""
    try:
        d = json.load(open(os.path.join(PASTA, "legendas.json"), encoding="utf-8"))
        return {k.strip().lower(): v for k, v in d.items() if isinstance(v, str) and v.strip()}
    except Exception:
        return {}


def legenda_quadro(sec, data):
    n = len(sec["entradas"])
    linhas = [f"🛍️ <b>{html.escape(sec['nome'])}</b>", ""]
    ate = ate_quando(sec)
    final = ""
    if sec.get("ultimo"):
        final = "🔴 Último dia na Loja: sai às 21h!"
    elif ate and sec["nome"] != "Itens avulsos":
        final = f"Na Loja até {ate}!"
    custom = legendas_personalizadas().get(sec["nome"].strip().lower())
    if custom:
        linhas.append(html.escape(custom))
    else:
        fr = frase_principal(sec)
        if fr:
            linhas.append(f"“{html.escape(fr[1])}” — {html.escape(fr[0])}")
        nm, resto_n = nomes_legenda(sec)
        if nm:
            nomes = ", ".join(nm[:-1]) + " e " + nm[-1] if len(nm) > 1 else nm[0]
            if resto_n:
                nomes = ", ".join(nm) + f" e mais {resto_n}"
            linhas.append(f"Com {html.escape(nomes)}.")
    linhas.append("")
    info = f"{n} item" if n == 1 else f"{n} itens"
    if sec.get("nova"):
        info = "🆕 Novo na Loja • " + info
    linhas.append(info + (" • " + final if final else ""))
    texto = "\n".join(linhas)
    return texto[:1000]


def gerar_quadros(dados):
    secoes = marcar_secoes(agrupar_secoes(dados["entries"]), dados["date"][:10])[:MAX_QUADROS]
    urls = set()
    for sec in secoes:
        for c in montar_cartoes(sec["entradas"]):
            if c["img"]:
                urls.add(c["img"])
        urls |= {u for _, u in artes_da_secao(sec["entradas"], 1)}
    urls = list(urls)
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(baixar, urls))
    imagens = dict(zip(urls, res))
    vb = baixar(dados.get("vbuckIcon") or "https://fortnite-api.com/images/vbuck.png")
    data = data_brasilia(dados)
    logo = carregar_logo_capa(160)
    out = []
    for sec in secoes:
        try:
            out.append((sec, quadros_secao(sec, data, imagens, vb, logo), legenda_quadro(sec, data)))
        except Exception as e:
            print("falha ao montar quadro de", sec.get("nome"), ":", e)
    return out


def enviar_foto(jpg, legenda, botao=None, mudo=False):
    b = uuid.uuid4().hex
    corpo = b""
    campos = [("chat_id", TELEGRAM_CHAT_ID), *marca.fio(TOPICO, TELEGRAM_CHAT_ID).items(),
              ("caption", marca.emojis(legenda)), ("parse_mode", "HTML")]
    if botao:
        campos.append(("reply_markup", json.dumps({"inline_keyboard": [[{"text": botao[0], "url": botao[1]}]]})))
    if mudo:
        campos.append(("disable_notification", "true"))
    for k, v in campos:
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    corpo += (f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="secao.jpg"\r\n'
              f'Content-Type: image/jpeg\r\n\r\n').encode() + jpg + b"\r\n"
    corpo += f"--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return json.loads(abrir(req, 120).decode())["result"]["message_id"]


def enviar_quadros(quadros):
    ids = []
    for sec, jpgs, leg in quadros:
        try:
            if len(jpgs) == 1:
                ids.append(enviar_foto(jpgs[0], leg))
            else:
                ids += enviar_album(jpgs, leg)
        except Exception as e:
            print("falha ao enviar", sec.get("nome"), ":", e)
        time.sleep(PAUSA_ENVIO)
    return ids


def nomes_destaque(sec, limite=4):
    """Nomes das skins da secao (so quando sao poucas), como o canal concorrente faz."""
    nomes = []
    for e in sec["entradas"]:
        for it in (e.get("brItems") or [])[:1]:
            if (it.get("type") or {}).get("value") == "outfit" and it.get("name") and it["name"] not in nomes:
                nomes.append(it["name"])
    sn = sec["nome"].lower()
    nomes = [n for n in nomes if n.lower() not in sn and sn not in n.lower()]
    if 1 <= len(nomes) <= limite and len(sec["entradas"]) > 1:
        return nomes
    return []


def montar_lista(secoes, com_nomes, rodape):
    linhas = ["🛍️ <b>#Fortnite: Loja | Seções de hoje</b>", ""]
    for sec in secoes:
        n = len(sec["entradas"])
        nm = nomes_destaque(sec) if com_nomes else []
        marca = ""
        if nm:
            nomes = ", ".join(nm[:-1]) + " e " + nm[-1] if len(nm) > 1 else nm[0]
            linhas.append(f"· {marca}{html.escape(sec['nome'])} ({html.escape(nomes)}) ({n}x)")
        else:
            linhas.append(f"· {marca}{html.escape(sec['nome'])} ({n}x)" if n > 1 else f"· {marca}{html.escape(sec['nome'])}")
    return "\n".join(linhas), rodape


def lista_secoes_html(secoes, data):
    legenda_marcas = ""
    rodape = legenda_marcas + "\n\n💜 Use o código <b>lorivas</b> ao comprar. Vai ajudar muito!"
    for com_nomes in (True, False):
        corpo, _ = montar_lista(secoes, com_nomes, rodape)
        vis = len(re.sub(r"<[^>]+>", "", corpo + rodape))
        if vis <= 1000:
            return corpo + rodape, ""
    corpo, _ = montar_lista(secoes, False, rodape)
    linhas = corpo.split("\n")
    legenda, resto = [], []
    for l in linhas:
        if len(re.sub(r"<[^>]+>", "", "\n".join(legenda + [l]))) <= 980:
            legenda.append(l)
        else:
            resto.append(l)
    return "\n".join(legenda), "\n".join(resto) + rodape


def data_brasilia(dados):
    """Data oficial da loja (a mesma que os outros canais usam: a data do jogo, em UTC)."""
    dt = datetime.fromisoformat(dados["date"].replace("Z", "+00:00"))
    return dt.astimezone(timezone.utc).strftime("%d/%m/%y")


def gerar_capas(dados):
    secoes = marcar_secoes(agrupar_secoes(dados["entries"]), dados["date"][:10])
    escolhidas = sorted(secoes, key=nota_secao, reverse=True)[:MAX_CAPAS]
    escolhidas.sort(key=lambda sc: secoes.index(sc))
    urls = set()
    for sec in escolhidas:
        urls |= {u for _, u in artes_da_secao(sec["entradas"])}
    urls = list(urls)
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(baixar, urls))
    imagens = dict(zip(urls, res))
    vb = baixar(dados.get("vbuckIcon") or "https://fortnite-api.com/images/vbuck.png")
    data = data_brasilia(dados)
    capas = [capa_secao(sc, data, imagens, vb) for sc in escolhidas]
    total = sum(len(sc["entradas"]) for sc in secoes)
    legenda, resto = lista_secoes_html(secoes, data)
    return capas, (legenda, resto), data, total


def enviar_texto(html_texto, botao=None, mudo=False):
    dados = {"chat_id": TELEGRAM_CHAT_ID, **marca.fio(TOPICO, TELEGRAM_CHAT_ID), "text": marca.emojis(html_texto[:4000]), "parse_mode": "HTML",
             "disable_web_page_preview": True}
    if botao:
        dados["reply_markup"] = {"inline_keyboard": [[{"text": botao[0], "url": botao[1]}]]}
    if mudo:
        dados["disable_notification"] = True
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                                 data=json.dumps(dados).encode(), headers={"Content-Type": "application/json"})
    return json.loads(abrir(req, 60).decode())["result"]["message_id"]


def enviar_arquivo(dados_arquivo, nome, legenda, mudo=False):
    """Manda como documento: o Telegram nao comprime, quem baixa ve em alta."""
    b = uuid.uuid4().hex
    corpo = b""
    campos = [("chat_id", TELEGRAM_CHAT_ID), *marca.fio(TOPICO, TELEGRAM_CHAT_ID).items(),
              ("caption", marca.emojis(legenda)), ("parse_mode", "HTML"),
              ("disable_notification", "true" if mudo else "false")]
    for k, v in campos:
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    corpo += (f'--{b}\r\nContent-Disposition: form-data; name="document"; filename="{nome}"\r\n'
              f'Content-Type: image/jpeg\r\n\r\n').encode() + dados_arquivo + b"\r\n"
    corpo += f"--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendDocument", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return json.loads(abrir(req, 180).decode())["result"]["message_id"]


def legenda_banner(nm, data, itens=()):
    """O que entrou, com nome e preco em V-Bucks. itens = [(nome, preco)]."""
    import loja_nova
    linhas = [f"• {html.escape(n)}: {preco(p)} V-Bucks" for n, p in itens[:loja_nova.MAX_LINHAS]]
    if len(itens) > loja_nova.MAX_LINHAS:
        linhas.append(f"• e mais {len(itens) - loja_nova.MAX_LINHAS} na imagem")
    lista = "\n".join(linhas)
    return f"🛍️ <b>{html.escape(nm)} | {data}</b>\n" + (f"\n{lista}\n\n" if lista else "") + "Código de criador: <b>lorivas</b>"


def enviar_loja_nova(pronto, ids):
    """Loja completa (foto e arquivo) e depois os banners; so a primeira mensagem faz barulho."""
    data = pronto["data"]
    codigo = "Código de criador: <b>lorivas</b>"
    envios = [("foto completa", lambda: enviar_album(pronto["fotos"], f"🛒 <b>Loja completa | {data}</b>\n{codigo}")),
              ("arquivo", lambda: enviar_arquivo(pronto["arquivo"], f"loja_{data.replace(' ', '_')}.jpg",
                                                 f"📥 Loja {data} em alta qualidade: baixe o arquivo para ver tudo", mudo=True))]
    entrou = pronto.get("entrou") or []
    for k, (nm, jpg) in enumerate(pronto["banners"]):
        leg = legenda_banner(nm, data, entrou[k] if k < len(entrou) else ())
        envios.append((nm, lambda leg=leg, jpg=jpg: enviar_foto(jpg, leg, mudo=True)))
    for rotulo, envio in envios:
        try:
            r = envio()
            ids.extend(r if isinstance(r, list) else [r])       # album devolve varios ids
        except Exception as e:
            print("falha ao enviar", rotulo, ":", e)
        time.sleep(PAUSA_ENVIO)


def avisar_dono(texto, chave=None):
    """Aviso no privado do dono (nunca no grupo). Falhar aqui nao atrapalha a loja."""
    if aviso.ja_foi(texto, chave):
        print("aviso ja mandado hoje:", texto); return
    try:
        def api(metodo, corpo):
            req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{metodo}",
                                         data=json.dumps(corpo).encode(), headers={"Content-Type": "application/json"})
            return json.loads(abrir(req, 30).decode())["result"]
        dono = next(a["user"]["id"] for a in api("getChatAdministrators", {"chat_id": TELEGRAM_CHAT_ID})
                    if a["status"] == "creator")
        api("sendMessage", {"chat_id": dono, "text": texto})
        aviso.anotar(texto, chave)
    except Exception as e:
        print("nao consegui avisar o dono:", e)


def apagar_mensagens(ids):
    for mid in ids:
        try:
            req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/deleteMessage",
                                         data=json.dumps({"chat_id": TELEGRAM_CHAT_ID, "message_id": mid}).encode(),
                                         headers={"Content-Type": "application/json"})
            abrir(req, 30)
        except Exception as e:
            print("nao consegui apagar", mid, "(tudo bem):", e)


def ler_estado_loja():
    """Devolve (data da ultima loja enviada, ids das mensagens dela). Aceita o formato antigo (so a data)."""
    try:
        txt = open(ESTADO).read().strip()
    except Exception:
        return "", []
    try:
        d = json.loads(txt)
        if isinstance(d, dict):
            return d.get("date", ""), d.get("ids", [])
    except Exception:
        pass
    return txt, []


def gerar(dados):
    entradas = dados["entries"]
    cartoes = montar_cartoes(entradas)
    urls = {c["img"] for c in cartoes if c["img"]}
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(baixar, urls))
    imagens = dict(zip(urls, res))
    vb = baixar(dados.get("vbuckIcon") or "https://fortnite-api.com/images/vbuck.png")
    paginas = distribuir_equilibrado(cartoes)
    data = data_brasilia(dados)
    jpgs = renderizar(paginas, data, len(cartoes), carregar_logo(), imagens, vb)
    return jpgs, data, len(cartoes), len(entradas)


def buscar_loja():
    req = urllib.request.Request(URL_LOJA, headers=UA)
    return json.loads(abrir(req, 60).decode())["data"]


def main():
    forcar = bool(os.environ.get("FORCAR"))
    ult_data, ult_ids = ler_estado_loja()
    dados = buscar_loja()
    if not forcar:
        # a loja nova nasce as 00:00 UTC (21h em Brasilia); quem roda perto disso espera ela aparecer
        esperado = (datetime.now(timezone.utc) + timedelta(minutes=30)).strftime("%Y-%m-%d")
        limite = time.time() + ESPERA_MAX_MIN * 60
        while dados["date"][:10] < esperado and time.time() < limite:
            print(f"API ainda mostra a loja de {dados['date'][:10]}; espero a de {esperado}...")
            time.sleep(15)
            try:
                dados = buscar_loja()
            except Exception as e:
                print("erro ao consultar a API (tento de novo):", e)
        if dados["date"][:10] < esperado:
            print("a loja nova nao apareceu a tempo; fica para a proxima execucao"); return
        if ult_data == dados["date"][:10]:
            print("loja de hoje ja enviada"); return
    data_loja = dados["date"][:10]
    ids = []
    if QUADROS_POR_SECAO:                        # cada secao tem seu proprio banner: sem album de capas nem lista
        capas, resto = [], ""
        data = data_brasilia(dados)
    else:
        capas, (legenda, resto), data, _ = gerar_capas(dados)
        ids += enviar_album(capas, legenda)      # capas por secao + lista de secoes
    try:
        if resto:
            ids.append(enviar_texto(resto))
        n_itens = 0
        if QUADROS_POR_SECAO:
            pronto = None
            if FORMATO_NOVO:
                try:                             # monta tudo antes de enviar; se falhar, vai o formato antigo
                    import loja_nova
                    pronto = loja_nova.montar(dados)
                except Exception as e:
                    print("formato novo falhou, uso o antigo:", repr(e))
            if pronto:
                enviar_loja_nova(pronto, ids)
                if pronto.get("falhas"):
                    avisar_dono("⚠️ Loja de " + pronto["data"] + " saiu SEM estas coleções (banner falhou): "
                                + ", ".join(pronto["falhas"]) + ". Posso reenviar só elas.")
                n_itens = len(dados["entries"])
            else:
                quadros = gerar_quadros(dados)
                ids += enviar_quadros(quadros)
                n_itens = sum(len(sc["entradas"]) for sc, _, _ in quadros)
        elif INCLUIR_GRADE:
            jpgs, _, n_itens, _ = gerar(dados)
            leg2 = (f"💎 <b>Preço de cada item | {data}</b>\n"
                    f"🛍️ {n_itens} itens na loja hoje\n\n"
                    f"Considere usar o código <b>lorivas</b> ao comprar. Vai ajudar muito! #fortnite")
            for i in range(0, len(jpgs), 10):        # o Telegram aceita ate 10 imagens por album
                ids += enviar_album(jpgs[i:i + 10], leg2 if i == 0 else "")
        if QUADROS_POR_SECAO:
            fim = ("💎 Compre seus V-Bucks comigo, é rápido e seguro.\n"
                   "Na loja do jogo, use o código <b>lorivas</b>.")
        else:
            fim = "💎 Quer V-Bucks ou ajuda com a loja? Toque no botão e fale comigo 👇"
        ids.append(enviar_texto(fim, botao=(TEXTO_BOTAO, CONTATO_URL)))
    except Exception as e:
        print("falha no meio do envio (a loja ja foi postada, nao repito):", e)
        n_itens = 0
    open(ESTADO, "w").write(json.dumps({"date": data_loja, "ids": ids}))
    print("loja enviada:", len(capas), "capas,", n_itens, "itens na grade,", len(ids), "mensagens")
    if APAGAR_ANTERIOR and ult_ids:
        apagar_mensagens(ult_ids)               # so depois de postar a nova, o grupo nunca fica sem loja
    apagar_ultima_chance()                      # a "Ultima chance" do dia anterior sai junto com a loja velha


def apagar_ultima_chance():
    """A Ultima chance (20:37) ja cumpriu o papel quando a loja nova entra: apaga do grupo e zera os ids no estado."""
    arq = "estado/ultima_chance_estado.json"
    try:
        est = json.load(open(arq))
        ids = est.get("ids") or []
        if ids:
            apagar_mensagens(ids)
            est["ids"] = []
            open(arq, "w").write(json.dumps(est))
            print("ultima chance anterior apagada:", len(ids), "mensagens")
    except Exception as e:
        print("nao consegui apagar a ultima chance (tudo bem):", repr(e))


if __name__ == "__main__":
    sys.modules.setdefault("loja", sys.modules["__main__"])     # loja_nova importa "loja"
    if len(sys.argv) > 1 and sys.argv[1] == "teste":
        os.environ["SEM_IMAGENS"] = "1"
        dados = json.load(open(sys.argv[2]))["data"]
        capas, lista, data, total = gerar_capas(dados)
        for i, j in enumerate(capas, 1):
            open(f"capa_{i}.jpg", "wb").write(j)
        print(len(capas), "capas |", total, "itens |", data)
        print(lista[0]); print("--- resto:", lista[1])
        qs = gerar_quadros(dados)
        for i, (sc, js, leg) in enumerate(qs, 1):
            for k, j in enumerate(js, 1):
                open(f"quadro_{i}_{k}.jpg", "wb").write(j)
            print(i, sc["nome"], len(js), "img |", leg.replace("\n", " / "))
    else:
        main()
