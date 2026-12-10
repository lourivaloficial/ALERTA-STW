import io, json, os, sys, time, uuid, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
URL_LOJA = "https://fortnite-api.com/v2/shop?language=pt-BR"
ESTADO = "ultima_loja.txt"
UA = {"User-Agent": "Mozilla/5.0 (alertas-lorivas)"}

W = 1280                 # largura das imagens
COLS = 5                 # cartoes por linha
MARGEM = 24
GAP = 14
CARD_W = (W - 2 * MARGEM - (COLS - 1) * GAP) // COLS
IMG_H = CARD_W
TXT_H = 66
CARD_H = IMG_H + TXT_H
ALTURA_MAX = 3000        # altura maxima de cada imagem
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
            "nome": nome, "rar": rar, "img": img, "pacote": eh_pacote,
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
    if primeira:
        if logo:
            im.alpha_composite(logo, (MARGEM, 22))
            tx = MARGEM + logo.width + 28
        else:
            tx = MARGEM
        d.text((tx, 34), "LOJA DE ITENS", font=fonte(True, 48), fill="white")
        d.text((tx, 100), f"{data}  •  {titulo}", font=fonte(False, 22), fill=(205, 200, 238))
        d.text((tx, 138), "USE O CÓDIGO LORIVAS", font=fonte(True, 26), fill=(255, 200, 40))
        return 210
    d.text((MARGEM, 30), "LOJA DE ITENS", font=fonte(True, 30), fill="white")
    d.text((MARGEM + 270, 38), f"{data}  •  página {pagina}/{total}", font=fonte(False, 20), fill=(205, 200, 238))
    d.text((W - MARGEM, 36), "USE O CÓDIGO LORIVAS", font=fonte(True, 22), fill=(255, 200, 40), anchor="ra")
    return 90


def moeda(d, x, y, t):
    d.ellipse([x, y, x + t, y + t], fill=(70, 150, 255), outline=(215, 238, 255), width=2)
    d.text((x + t / 2, y + t / 2), "V", font=fonte(True, int(t * 0.65)), fill="white", anchor="mm")


def cartao(im, d, c, x, y, img, vb):
    cor = RARIDADE.get(c["rar"], (150, 150, 150))
    d.rounded_rectangle([x, y, x + CARD_W, y + CARD_H], 14, fill=(30, 18, 66), outline=cor, width=3)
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
        d.rounded_rectangle([x + 8, y + 8, x + 84, y + 30], 8, fill=(255, 200, 40))
        d.text((x + 46, y + 19), "PACOTE", font=fonte(True, 12), fill=(40, 22, 90), anchor="mm")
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
    desconto = c["regular"] and c["regular"] > c["final"]
    if desconto:
        fr = fonte(False, 15)
        r = preco(c["regular"])
        total += 8 + d.textlength(r, font=fr)
    x0 = x + (CARD_W - total) / 2
    yc = y + IMG_H + 46
    if vb is not None:
        im.alpha_composite(vb.resize((24, 24), Image.LANCZOS), (int(x0), int(yc - 12)))
    else:
        moeda(d, x0, yc - 12, 24)
    d.text((x0 + 30, yc), p, font=fp, fill=(255, 200, 40), anchor="lm")
    if desconto:
        xr = x0 + 30 + wp + 8
        d.text((xr, yc), r, font=fr, fill=(170, 160, 210), anchor="lm")
        d.line([xr, yc, xr + d.textlength(r, font=fr), yc], fill=(170, 160, 210), width=2)


def fundo(h):
    g = Image.radial_gradient("L").resize((W, h), Image.BICUBIC)
    return ImageOps.colorize(g, (88, 50, 165), (24, 14, 48)).convert("RGBA")


def distribuir(cartoes):
    """Divide cartoes e titulos de secao em paginas de altura limitada."""
    limite = lambda prim: ALTURA_MAX - (210 if prim else 90) - MARGEM
    fila = []
    sec = None
    for c in cartoes:
        if c["secao"] != sec:
            sec = c["secao"]
            fila.append(("secao", sec))
        fila.append(("cartao", c))
    linhas = []   # ("secao", nome) ou ("linha", [cartoes])
    for t, v in fila:
        if t == "secao":
            linhas.append(("secao", v))
        else:
            if linhas and linhas[-1][0] == "linha" and len(linhas[-1][1]) < COLS:
                linhas[-1][1].append(v)
            else:
                linhas.append(("linha", [v]))
    paginas, pagina, h = [], [], 0
    for t, v in linhas:
        alt = HDR_SECAO if t == "secao" else CARD_H + GAP
        # nao deixa titulo de secao sozinho no fim da pagina
        extra = (CARD_H + GAP) if t == "secao" else 0
        if pagina and h + alt + extra > limite(not paginas):
            paginas.append(pagina)
            pagina, h = [], 0
        pagina.append((t, v))
        h += alt
    if pagina:
        paginas.append(pagina)
    return paginas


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
                d.rounded_rectangle([MARGEM, y + 4, W - MARGEM, y + HDR_SECAO - 8], 14, fill=(255, 200, 40))
                d.text((MARGEM + 20, y + HDR_SECAO / 2 - 2), v.upper(), font=fonte(True, 24), fill=(40, 22, 90), anchor="lm")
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
    try:
        lg = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")).convert("RGBA")
        return lg.resize((int(lg.width * 150 / lg.height), 150), Image.LANCZOS)
    except Exception:
        return None


def enviar_album(imagens_jpg, legenda):
    b = uuid.uuid4().hex
    midia = []
    for i in range(len(imagens_jpg)):
        item = {"type": "photo", "media": f"attach://f{i}"}
        if i == 0 and legenda:
            item["caption"] = legenda
        midia.append(item)
    corpo = b""
    for k, v in (("chat_id", TELEGRAM_CHAT_ID), ("media", json.dumps(midia))):
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for i, jpg in enumerate(imagens_jpg):
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="f{i}"; filename="loja{i}.jpg"\r\n'
                  f'Content-Type: image/jpeg\r\n\r\n').encode() + jpg + b"\r\n"
    corpo += f"--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMediaGroup", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    urllib.request.urlopen(req, timeout=120).read()


def gerar(dados):
    entradas = dados["entries"]
    cartoes = montar_cartoes(entradas)
    urls = list({c["img"] for c in cartoes if c["img"]})
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(baixar, urls))
    imagens = dict(zip(urls, res))
    vb = baixar(dados.get("vbuckIcon") or "https://fortnite-api.com/images/vbuck.png")
    paginas = distribuir(cartoes)
    data = datetime.fromisoformat(dados["date"].replace("Z", "+00:00")).strftime("%d/%m/%y")
    jpgs = renderizar(paginas, data, len(cartoes), carregar_logo(), imagens, vb)
    return jpgs, data, len(cartoes), len(entradas)


def main():
    forcar = bool(os.environ.get("FORCAR"))
    alvo = (datetime.now(timezone.utc) + timedelta(minutes=30)).strftime("%Y-%m-%d")  # data da loja nova
    limite = time.time() + 18 * 60   # espera no maximo 18 minutos pela loja nova
    while True:
        req = urllib.request.Request(URL_LOJA, headers=UA)
        try:
            dados = json.loads(urllib.request.urlopen(req, timeout=60).read().decode())["data"]
            data_loja = dados["date"][:10]
        except Exception as e:
            print("erro ao consultar a API:", e)
            dados, data_loja = None, ""
        if dados and (data_loja == alvo or forcar):
            break
        if time.time() > limite:
            print(f"a loja nova ({alvo}) nao apareceu a tempo; a API mostra {data_loja or 'nada'}")
            return
        time.sleep(15)
    if os.path.exists(ESTADO) and open(ESTADO).read().strip() == data_loja and not forcar:
        print("loja de hoje ja enviada")
        return
    jpgs, data, n_itens, _ = gerar(dados)
    legenda = (f"🛒 Loja do Fortnite | {data}\n"
               f"🛍️ {n_itens} itens na loja hoje\n\n"
               f"Considere usar o código lorivas ao comprar. Vai ajudar muito! #fortnite")
    for i in range(0, len(jpgs), 10):   # o Telegram aceita ate 10 imagens por album
        enviar_album(jpgs[i:i + 10], legenda if i == 0 else "")
    open(ESTADO, "w").write(data_loja)
    print("loja enviada:", len(jpgs), "imagens,", n_itens, "itens")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "teste":
        os.environ["SEM_IMAGENS"] = "1"
        dados = json.load(open(sys.argv[2]))["data"]
        jpgs, data, n, total = gerar(dados)
        for i, j in enumerate(jpgs, 1):
            open(f"loja_{i}.jpg", "wb").write(j)
        print(len(jpgs), "paginas |", n, "cartoes de", total, "entradas |", data)
    else:
        main()
