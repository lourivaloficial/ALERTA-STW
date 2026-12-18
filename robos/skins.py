import urllib.error, time, io, json, os, sys, uuid, urllib.request
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps
import estudio
import marca

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
TOPICO = "noticias"                  # sala do grupo (numero em topicos.json)
URL_NOVOS = "https://fortnite-api.com/v2/cosmetics/new?language=pt-BR"
URL_LOJA = "https://fortnite-api.com/v2/shop?language=pt-BR"
ESTADO = "estado/skins_estado.json"
UA = {"User-Agent": "Mozilla/5.0 (alertas-lorivas)"}
IDADE_MAX_DIAS = 3       # so avisa skins descobertas nos ultimos 3 dias
POR_IMAGEM = 12          # 3 colunas x 4 linhas
LIMITE_DESTAQUE = 3      # ate 3 skins: uma imagem grande para cada; mais que isso: grade
W = 1280
COLS = 3
PAD = 24
GAP = 18
CARD_W = (W - 2 * PAD - (COLS - 1) * GAP) // COLS
IMG_H = CARD_W
CARD_H = IMG_H + 92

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


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    return json.loads(abrir(req, 60).decode())["data"]


def baixar(url):
    if os.environ.get("SEM_IMAGENS") or not url:
        return None
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=60).read())).convert("RGBA")
        except Exception:
            pass
    return None


def recente(iso):
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return datetime.now(timezone.utc) - dt <= timedelta(days=IDADE_MAX_DIAS)
    except Exception:
        return False


def selecionar(novos, ids_loja, vistos):
    saida = []
    for x in (novos.get("items") or {}).get("br") or []:
        if (x.get("type") or {}).get("value") != "outfit":
            continue
        if x["id"] in vistos or x["id"] in ids_loja or not recente(x.get("added", "")):
            continue
        saida.append(x)
    saida.sort(key=lambda x: (x["added"], x["name"]))
    return saida


def fundo(h):
    return marca.fundo(W, h)


def logo_pequena():
    return marca.logo(300, 156)


def cartao(im, x, y, s, img):
    d = ImageDraw.Draw(im)
    cor = RARIDADE.get((s.get("rarity") or {}).get("value"), (150, 150, 150))
    d.rounded_rectangle([x, y, x + CARD_W, y + CARD_H], 18, fill=marca.CARTAO, outline=cor, width=4)
    base = Image.new("RGBA", (CARD_W - 8, IMG_H - 4), tuple(int(c * 0.5) for c in cor) + (255,))
    if img is not None:
        base.alpha_composite(ImageOps.fit(img, base.size, Image.LANCZOS))
    m = Image.new("L", base.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, base.width - 1, base.height + 30], 14, fill=255)
    im.paste(base, (x + 4, y + 4), m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([x + 12, y + 12, x + 100, y + 42], 10, fill=marca.DESTAQUE)
    d.text((x + 56, y + 27), "VAZOU", font=fonte(True, 16), fill=marca.MARINHO, anchor="mm")
    nome = s["name"]
    tam = 28
    f = fonte(True, tam)
    while d.textlength(nome, font=f) > CARD_W - 24 and tam > 15:
        tam -= 1
        f = fonte(True, tam)
    while d.textlength(nome, font=f) > CARD_W - 24 and len(nome) > 3:
        nome = nome[:-2]
    if nome != s["name"]:
        nome = nome.rstrip() + "…"
    d.text((x + CARD_W / 2, y + IMG_H + 28), nome, font=f, fill="white", anchor="mm")
    rar = (s.get("rarity") or {}).get("displayValue") or ""
    colecao = (s.get("set") or {}).get("value")
    sub = rar if not colecao or colecao.startswith("Set_") or colecao == s["name"] else f"{colecao} • {rar}"
    f2 = fonte(False, 20)
    while d.textlength(sub, font=f2) > CARD_W - 24 and len(sub) > 4:
        sub = sub[:-2]
    d.text((x + CARD_W / 2, y + IMG_H + 62), sub, font=f2, fill=marca.GELO, anchor="mm")


def pagina(skins, imagens, logo, titulo):
    linhas = (len(skins) + COLS - 1) // COLS
    H = 180 + linhas * (CARD_H + GAP) + PAD
    im = fundo(H)
    d = ImageDraw.Draw(im)
    x = PAD
    if logo:
        marca.sombra_de(im, logo, PAD, 12)
        im.alpha_composite(logo, (PAD, 12))
        x = PAD + logo.width + 24
    d.text((x, 50), titulo, font=fonte(True, 30), fill="white")
    d.text((x, 108), "USE O CÓDIGO LORIVAS", font=fonte(True, 22), fill=marca.DESTAQUE)
    marca.sombra_quadros(im, [(PAD + (i % COLS) * (CARD_W + GAP), 180 + (i // COLS) * (CARD_H + GAP), CARD_W, CARD_H)
                              for i in range(len(skins))], 18)
    for i, s in enumerate(skins):
        cx = PAD + (i % COLS) * (CARD_W + GAP)
        cy = 180 + (i // COLS) * (CARD_H + GAP)
        cartao(im, cx, cy, s, imagens.get(s["id"]))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=90)
    return buf.getvalue()


def destaque(s, img, logo, titulo="VAZOU! SKIN NOVA"):
    """Imagem grande para quando vazam poucas skins: personagem de corpo inteiro."""
    H = 1500
    im = fundo(H)
    cor = RARIDADE.get((s.get("rarity") or {}).get("value"), (150, 150, 150))
    # brilho atras do personagem, na cor da raridade
    brilho = Image.radial_gradient("L").resize((1100, 1100), Image.BICUBIC)
    brilho = ImageOps.invert(brilho).point(lambda v: int(((v / 255) ** 3) * 150))
    camada = Image.new("RGBA", (1100, 1100), cor + (255,))
    camada.putalpha(brilho)
    im.alpha_composite(camada, ((W - 1100) // 2, 190))
    d = ImageDraw.Draw(im)
    x = PAD
    if logo:
        marca.sombra_de(im, logo, PAD, 12)
        im.alpha_composite(logo, (PAD, 12))
        x = PAD + logo.width + 24
    d.text((x, 50), titulo, font=fonte(True, 30), fill="white")
    d.text((x, 108), "USE O CÓDIGO LORIVAS", font=fonte(True, 22), fill=marca.DESTAQUE)
    if img is not None:
        if img.getbbox():                     # tira a sobra transparente para a skin ficar maior
            img = img.crop(img.getchannel("A").getbbox())
        p = ImageOps.contain(img, (W - 2 * PAD, 1160), Image.LANCZOS)
        sobra = 1160 - p.height
        if p.width > p.height * 1.3:          # arte deitada (tela de carregamento): no meio
            sobra //= 2
        marca.sombra_de(im, p, (W - p.width) // 2, 180 + sobra, 0.45, 18, 14)
        im.alpha_composite(p, ((W - p.width) // 2, 180 + sobra))
    # faixa baixa com o nome: o destaque e a skin
    marca.sombra_quadros(im, [(PAD, 1352, W - 2 * PAD, 124)], 20)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([PAD, 1352, W - PAD, 1476], 20, fill=marca.CARTAO, outline=cor, width=4)
    nome = s["name"]
    tam = 48
    f = fonte(True, tam)
    while d.textlength(nome, font=f) > W - 2 * PAD - 60 and tam > 24:
        tam -= 2
        f = fonte(True, tam)
    d.text((W / 2, 1394), nome, font=f, fill=marca.DESTAQUE, anchor="mm")
    rar = (s.get("rarity") or {}).get("displayValue") or ""
    colecao = (s.get("set") or {}).get("value")
    sub = rar if not colecao or colecao.startswith("Set_") or colecao == s["name"] else f"{colecao}  •  {rar}"
    d.text((W / 2, 1444), sub, font=fonte(False, 24), fill=marca.GELO, anchor="mm")
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=90)
    return buf.getvalue()


def apoio(s):
    """Colecao e raridade, numa linha."""
    rar = (s.get("rarity") or {}).get("displayValue") or ""
    colecao = (s.get("set") or {}).get("value")
    return rar if not colecao or colecao.startswith("Set_") or colecao == s["name"] else f"{colecao}  •  {rar}"


def raridade(s):
    return (s.get("rarity") or {}).get("value") or "common"


def arte_nova(skins):
    """Ate 3 skins: um poster para cada; mais que isso, grade. So skin ganha imagem de "VAZOU"."""
    if len(skins) <= LIMITE_DESTAQUE:
        saidas = []
        for x in skins:
            im = x.get("images") or {}
            saidas.append(estudio.poster(x["name"], apoio(x), raridade(x),
                                         baixar(im.get("featured") or im.get("icon") or im.get("smallIcon")),
                                         "VAZOU!", "SKIN NOVA"))
        return saidas
    itens = [{"id": s["id"], "nome": s["name"], "raridade": raridade(s), "apoio": apoio(s)} for s in skins]
    imagens = {}
    for s in skins:
        im = s.get("images") or {}
        imagens[s["id"]] = baixar(im.get("icon") or im.get("featured") or im.get("smallIcon"))
    return estudio.grade_skins(itens, imagens, "VAZOU!", "SKINS NOVAS")


def renderizar(skins):
    """Arte nova (robos/estudio.py); se falhar, a antiga. ARTE_ANTIGA=1 forca a antiga."""
    if not os.environ.get("ARTE_ANTIGA"):
        try:
            return arte_nova(skins)
        except Exception as e:
            print("arte nova das skins falhou (uso a antiga):", repr(e))
    return renderizar_antiga(skins)


def renderizar_antiga(skins):
    logo = logo_pequena()
    if len(skins) <= LIMITE_DESTAQUE:
        jpgs = []
        for s in skins:
            im = s.get("images") or {}
            jpgs.append(destaque(s, baixar(im.get("featured") or im.get("icon")), logo))
        return jpgs
    imagens = {}
    for s in skins:
        im = s.get("images") or {}
        imagens[s["id"]] = baixar(im.get("icon") or im.get("featured") or im.get("smallIcon"))
    jpgs = []
    n = (len(skins) + POR_IMAGEM - 1) // POR_IMAGEM
    for i in range(n):
        titulo = "VAZOU! SKINS NOVAS" + (f"  ({i + 1}/{n})" if n > 1 else "")
        jpgs.append(pagina(skins[i * POR_IMAGEM:(i + 1) * POR_IMAGEM], imagens, logo, titulo))
    return jpgs


def legenda(skins, data):
    nomes = "\n".join("🔹 " + s["name"] for s in skins[:15])
    txt = (f"👀 Vazou! Skins novas nos arquivos do jogo | {data}\n\n{nomes}\n\n"
           f"⏳ Vazou, pode chegar em breve! Ainda não há data confirmada, "
           f"quem decide é a Epic. Quando chegarem, aparecem na loja!\n\n"
           f"Considere usar o código lorivas ao comprar. Vai ajudar muito! #fortnite")
    return txt[:1024]


def legenda_instagram(skins):
    """Texto pronto para postar fora do Telegram: so conteudo e codigo de criador."""
    nomes = "\n".join("• " + s["name"] for s in skins[:30])
    return (f"Vazou! Skins novas nos arquivos do Fortnite\n\n{nomes}\n\n"
            "Ainda não há data confirmada: quem decide é a Epic.\n\n"
            "Use o código de criador: lorivas\n\n#fortnite #fortnitebr #skinsfortnite #EpicPartner\n")


def secoes_txt(skins, imagens):
    """Mesmo formato do secoes.txt da loja: uma linha por imagem, com o que ha nela."""
    por = 1 if len(skins) <= LIMITE_DESTAQUE else 9          # poster: uma skin; grade: nove por imagem
    return "".join(f"{n + 1:02d}: " + ", ".join(s["name"] for s in skins[n * por:(n + 1) * por]) + "\n"
                   for n in range(imagens))


def para_o_drive(skins, jpgs, agora):
    """Imagens e textos em Lorivas/Skins Vazadas/DD-MM-AAAA, para o dono (e o Muse) usarem fora do Telegram."""
    login = os.environ.get("GDRIVE_LOGIN")
    if not login:
        print("sem o Secret GDRIVE_LOGIN: nada a enviar para o Drive"); return
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
    import drive_nuvem
    nuvem = drive_nuvem.Drive(login)
    nome = f"{agora:%d-%m-%Y}"
    destino = nuvem.pasta("Lorivas", "Skins Vazadas", nome)
    if nuvem.achar("legenda.txt", destino):                      # segundo vazamento no mesmo dia
        destino = nuvem.pasta("Lorivas", "Skins Vazadas", f"{nome} {agora:%Hh%M}")
    for n, jpg in enumerate(jpgs, 1):
        nuvem.enviar(destino, f"{n:02d}.jpg", jpg)
    dados = {"data": f"{agora:%Y-%m-%d}", "tipo": "skins_vazadas", "imagens": len(jpgs),
             "skins": [{"nome": s["name"], "detalhe": apoio(s), "raridade": raridade(s)} for s in skins]}
    nuvem.enviar(destino, "dados.json", json.dumps(dados, ensure_ascii=False, indent=2).encode("utf-8"))
    nuvem.enviar(destino, "secoes.txt", secoes_txt(skins, len(jpgs)).encode("utf-8-sig"))
    nuvem.enviar(destino, "legenda.txt", legenda_instagram(skins).encode("utf-8-sig"))   # por ultimo: marca que terminou
    print("no Google Drive:", len(jpgs), "imagens das skins")


def tg(metodo, campos, arquivos):
    campos = marca.nos_campos(campos)
    b = uuid.uuid4().hex
    corpo = b""
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for nome, jpg in arquivos:
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="{nome}"; filename="{nome}.jpg"\r\n'
                  f'Content-Type: image/jpeg\r\n\r\n').encode() + jpg + b"\r\n"
    corpo += f"--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{metodo}", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    abrir(req, 120)


def enviar(jpgs, leg):
    if marca.sem_post_direto(leg):
        return
    if len(jpgs) == 1:
        tg("sendPhoto", {"chat_id": TELEGRAM_CHAT_ID, **marca.fio(TOPICO, TELEGRAM_CHAT_ID), "caption": leg}, [("photo", jpgs[0])])
        return
    midia = []
    for i in range(len(jpgs)):
        item = {"type": "photo", "media": f"attach://f{i}"}
        if i == 0:
            item["caption"] = leg
        midia.append(item)
    tg("sendMediaGroup", {"chat_id": TELEGRAM_CHAT_ID, **marca.fio(TOPICO, TELEGRAM_CHAT_ID), "media": json.dumps(midia)},
       [(f"f{i}", j) for i, j in enumerate(jpgs)])


def ler_estado():
    try:
        return json.load(open(ESTADO))
    except Exception:
        return {}


def main():
    estado = ler_estado()
    vistos = set(estado.get("ids", []))
    novos = get_json(URL_NOVOS)
    try:
        ids_loja = {i["id"] for e in get_json(URL_LOJA).get("entries", []) for i in (e.get("brItems") or [])}
    except Exception as e:
        print("nao consegui ler a loja:", e)
        ids_loja = set()
    skins = selecionar(novos, ids_loja, vistos)
    if not skins:
        print("sem skins novas para avisar")
        return
    agora = datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=-3)))
    hoje = agora.strftime("%d/%m/%y")
    jpgs = renderizar(skins)[:10]
    enviar(jpgs, legenda(skins, hoje))
    estado["ids"] = (estado.get("ids", []) + [s["id"] for s in skins])[-500:]
    json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)
    print("skins avisadas:", len(skins))
    try:                                        # o Drive nunca atrapalha o Telegram
        para_o_drive(skins, jpgs, agora)
    except Exception as e:
        print("nao consegui gravar no Drive:", repr(e))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "teste_destaque":
        fake = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fake)
        fd.ellipse([380, 60, 644, 324], fill=(235, 190, 150, 255))
        fd.rounded_rectangle([320, 330, 704, 780], 60, fill=(230, 120, 40, 255))
        fd.rectangle([360, 780, 660, 1000], fill=(50, 50, 120, 255))
        demo = {"name": "Mestra Tigresa", "rarity": {"value": "epic", "displayValue": "Épico"}, "set": {"value": "Set_10"}}
        open("destaque_teste.jpg", "wb").write(destaque(demo, fake, logo_pequena()))
        print("ok")
    elif len(sys.argv) > 2 and sys.argv[1] == "teste":
        os.environ["SEM_IMAGENS"] = "1"
        IDADE_MAX_DIAS = 30
        novos = json.load(open(sys.argv[2]))["data"]
        loja = json.load(open(sys.argv[3]))["data"]["entries"] if len(sys.argv) > 3 else []
        ids_loja = {i["id"] for e in loja for i in (e.get("brItems") or [])}
        sk = selecionar(novos, ids_loja, set())
        for i, j in enumerate(renderizar(sk), 1):
            open(f"skins_{i}.jpg", "wb").write(j)
        print(len(sk), "skins |", [s["name"] for s in sk])
        print(legenda(sk, "10/12/26"))
    else:
        main()
