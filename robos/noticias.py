import html, re, hashlib, io, json, os, sys, time, uuid, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps
import marca
import assuntos

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
URL_NOTICIAS = "https://fortnite-api.com/v2/news?language=pt-BR"
URL_MAPA = "https://fortnite-api.com/v1/map?language=pt-BR"
ESTADO = "estado/noticias_estado.json"
UA = {"User-Agent": "Mozilla/5.0 (alertas-lorivas)"}
IDADE_MAX_STW = 7        # dias: aviso do Salve o Mundo mais velho que isso e ignorado
# Avisos que so divulgam itens da loja (a loja e as skins vazadas ja cobrem isso) sao ignorados.
# Edite as listas abaixo para ajustar (tudo em minusculo).
IGNORAR_TITULO_COMECA = ("traje", "trajes", "pacote", "pacotes", "gesto", "gestos", "picareta", "picaretas",
                         "mochila", "mochilas", "planador", "planadores", "envelopamento", "envelopamentos")
IGNORAR_TEXTO_CONTEM = ("vista-se", "na loja de itens", "disponível na loja", "disponíveis na loja",
                        "já na loja", "chega à loja", "chegam à loja")
W = 1280
PAD = 24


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


def util(texto):
    t = (texto or "").strip()
    return len(t) > 3 and t.strip("-–— ") != ""


def quebrar(d, texto, f, largura):
    linhas = []
    for par in texto.split("\n"):
        atual = ""
        for palavra in par.split():
            teste = (atual + " " + palavra).strip()
            if d.textlength(teste, font=f) <= largura:
                atual = teste
            else:
                if atual:
                    linhas.append(atual)
                atual = palavra
        linhas.append(atual)
    return linhas


def fundo(h):
    return marca.fundo(W, h)


def logo_pequena():
    return marca.logo(260, 136)


TOPO = 156                       # altura do cabecalho com a logo


def cartao_noticia(titulo, corpo, img, rotulo, logo):
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    ft, fc = fonte(True, 40), fonte(False, 27)
    lt = quebrar(tmp, titulo, ft, W - 2 * PAD)
    lc = quebrar(tmp, corpo, fc, W - 2 * PAD) if util(corpo) else []
    iw = W - 2 * PAD
    ih = int(iw * 9 / 16)
    H = TOPO + ih + 24 + len(lt) * 50 + (14 + len(lc) * 38 if lc else 0) + 36
    im = fundo(H)
    d = ImageDraw.Draw(im)
    x = PAD
    if logo:
        im.alpha_composite(logo, (PAD, 10))
        x = PAD + logo.width + 20
    d.text((x, 42), rotulo, font=fonte(True, 26), fill="white")
    d.text((x, 90), "USE O CÓDIGO LORIVAS", font=fonte(True, 22), fill=marca.DESTAQUE)
    base = Image.new("RGBA", (iw, ih), (0, 70, 180, 255))
    if img is not None:
        base.alpha_composite(ImageOps.fit(img, (iw, ih), Image.LANCZOS))
    m = Image.new("L", (iw, ih), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, iw - 1, ih - 1], 18, fill=255)
    im.paste(base, (PAD, TOPO), m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([PAD, TOPO, PAD + iw - 1, TOPO + ih - 1], 18, outline=marca.DESTAQUE, width=3)
    y = TOPO + ih + 24
    for l in lt:
        d.text((PAD, y), l, font=ft, fill=marca.DESTAQUE)
        y += 50
    if lc:
        y += 14
        for l in lc:
            d.text((PAD, y), l, font=fc, fill=marca.GELO)
            y += 38
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=90)
    return buf.getvalue()


def multipart(campos, arquivos):
    b = uuid.uuid4().hex
    corpo = b""
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for nome, jpg in arquivos:
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="{nome}"; filename="{nome}.jpg"\r\n'
                  f'Content-Type: image/jpeg\r\n\r\n').encode() + jpg + b"\r\n"
    corpo += f"--{b}--\r\n".encode()
    return corpo, f"multipart/form-data; boundary={b}"


def tg(metodo, campos, arquivos):
    campos = marca.nos_campos(campos, {"🚨": "noticias"})
    corpo, ct = multipart(campos, arquivos)
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{metodo}", data=corpo,
                                 headers={"Content-Type": ct})
    abrir(req, 120)


def enviar_album(jpgs, legenda):
    if len(jpgs) == 1:
        tg("sendPhoto", {"chat_id": TELEGRAM_CHAT_ID, "caption": legenda}, [("photo", jpgs[0])])
        return
    midia = []
    for i in range(len(jpgs)):
        item = {"type": "photo", "media": f"attach://f{i}"}
        if i == 0:
            item["caption"] = legenda
        midia.append(item)
    tg("sendMediaGroup", {"chat_id": TELEGRAM_CHAT_ID, "media": json.dumps(midia)},
       [(f"f{i}", j) for i, j in enumerate(jpgs)])


def recente(data_iso, dias):
    try:
        dt = datetime.fromisoformat(data_iso.replace("Z", "+00:00"))
        return datetime.now(timezone.utc) - dt <= timedelta(days=dias)
    except Exception:
        return False


# ---------- avisos que a Epic ainda nao traduziu (vem em ingles) ----------
NOMES_PROPRIOS = ("Infinite Stampede", "Fortnite", "V-Bucks")
PALAVRAS_EN = {"the", "and", "this", "with", "for", "your", "you", "are", "will", "from", "that", "in", "of", "to"}
PALAVRAS_PT = {"de", "que", "para", "com", "uma", "um", "os", "as", "do", "da", "no", "na", "em", "se"}


def parece_ingles(texto):
    pal = re.findall(r"[a-zA-ZÀ-ÿ]+", (texto or "").lower())
    if len(pal) < 4:
        return False
    en = sum(p in PALAVRAS_EN for p in pal)
    pt = sum(p in PALAVRAS_PT for p in pal)
    return en >= 3 and en > pt


def _hora24(h, ampm, soma):
    h = int(h) % 12 + (12 if ampm.upper() == "PM" else 0)
    return (h + soma) % 24


def horario_et_para_brt(texto):
    """'2-4 PM ET' -> '16h às 18h (horário de Brasília)'  (ET = UTC-5 no inverno; Brasilia = UTC-3)."""
    def faixa(m):
        a, b, ap = m.group(1), m.group(2), m.group(3)
        return f"{_hora24(a, ap, 2)}h às {_hora24(b, ap, 2)}h (horário de Brasília)"

    def unico(m):
        return f"{_hora24(m.group(1), m.group(2), 2)}h (horário de Brasília)"
    texto = re.sub(r"\b(\d{1,2})\s*[-–]\s*(\d{1,2})\s*(AM|PM)\s*ET\b", faixa, texto)
    return re.sub(r"\b(\d{1,2})\s*(AM|PM)\s*ET\b", unico, texto)


def _google(texto):
    url = ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=pt&dt=t&q="
           + urllib.parse.quote(texto))
    req = urllib.request.Request(url, headers=UA)
    dados = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
    return "".join(seg[0] for seg in dados[0] if seg and seg[0])


def _traduz_frase(frase, protegidos):
    """Traduz uma frase protegendo so os trechos de `protegidos` (horarios e nomes proprios)."""
    mapa, t = {}, frase
    for m in protegidos:
        if m in t:
            chave = f"XQ{len(mapa)}QX"
            mapa[chave] = m
            t = t.replace(m, chave)
    saida = _google(t)
    if not all(k in saida for k in mapa):
        return _google(frase)                         # marcadores se perderam: traduz sem proteger
    for k, v in mapa.items():
        saida = saida.replace(k, v)
    return saida


def traduzir(texto):
    """Devolve (texto_em_portugues, deu_certo). Traduz frase por frase e confere se o resultado ainda parece ingles."""
    texto = horario_et_para_brt((texto or "").strip())
    if not texto:
        return texto, False
    protegidos = re.findall(r"\d{1,2}h(?: às \d{1,2}h)? \(horário de Brasília\)", texto)
    protegidos += [n for n in NOMES_PROPRIOS if n in texto]
    saida = []
    for frase in re.split(r"(?<=[.!?])\s+", texto):
        try:
            tr = _traduz_frase(frase, protegidos)
            if parece_ingles(tr):                              # ainda em ingles: tenta sem protecao
                tr = _google(frase)
        except Exception as e:
            print("traducao falhou:", e)
            return texto, False
        saida.append(tr.strip())
    final = " ".join(saida).strip()
    if parece_ingles(final):
        return texto, False
    return final, True


def promocao_de_loja(titulo, corpo):
    t = (titulo or "").strip().lower()
    c = (corpo or "").lower()
    return t.startswith(IGNORAR_TITULO_COMECA) or any(p in c for p in IGNORAR_TEXTO_CONTEM)


def coletar_avisos(noticias, estado):
    """Lista de (id, titulo, corpo, url_imagem, rotulo) ainda nao enviados."""
    novos = []
    ignorados = estado.setdefault("ids_ignorados", [])
    vistos = set(estado.get("ids", [])) | set(ignorados)
    br = (noticias.get("br") or {}).get("motds") or []
    for m in sorted(br, key=lambda x: -x.get("sortingPriority", 0)):
        if m.get("hidden") or not util(m.get("title")) or not util(m.get("body")):
            continue
        if m["id"] in vistos:
            continue
        if promocao_de_loja(m["title"], m["body"]):
            vistos.add(m["id"])
            ignorados.append(m["id"])
            continue
        titulo, corpo = m["title"].strip(), m["body"].strip()
        if parece_ingles(titulo + " " + corpo):          # a Epic ainda nao traduziu: traduz aqui
            t2, ok1 = traduzir(titulo)
            c2, ok2 = traduzir(corpo)
            if not (ok1 and ok2):
                print("aviso em ingles e a traducao falhou; tento de novo na proxima vez:", titulo)
                continue
            titulo, corpo = t2, c2
        novos.append((m["id"], titulo, corpo, m.get("image") or m.get("tileImage"), "NOTÍCIAS FORTNITE"))
    stw = noticias.get("stw") or {}
    if stw.get("messages") and recente(stw.get("date", ""), IDADE_MAX_STW):
        for k, m in enumerate(stw["messages"]):
            ident = "stw-" + hashlib.md5((stw.get("hash", "") + str(k)).encode()).hexdigest()[:12]
            if ident in vistos or not util(m.get("title")) or not util(m.get("body")):
                continue
            novos.append((ident, m["title"].strip(), m["body"].strip(), m.get("image"), "SALVE O MUNDO"))
    return novos


def imagem_limpa(img):
    """Arte do aviso sem moldura nem logo."""
    if img is None:
        return None
    img = ImageOps.contain(img.convert("RGB"), (1280, 1280))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def legenda_aviso(titulo, corpo, rotulo):
    emoji = "⛈️" if rotulo == "SALVE O MUNDO" else "🚨"
    texto = " ".join(corpo.split())
    if len(texto) > 480:
        frases = re.split(r"(?<=[.!?])\s+", texto)
        texto = ""
        for f in frases:
            if len(texto) + len(f) > 480:
                break
            texto += (" " if texto else "") + f
        texto = texto or " ".join(corpo.split())[:479].rsplit(" ", 1)[0] + "…"
    return (f"{emoji} <b>{html.escape(marca.sem_caixa_alta(titulo))}</b>\n\n{html.escape(texto)}"
            f"\n\n💜 Use o código <b>lorivas</b> ao comprar. Vai ajudar muito!")


def enviar_aviso(jpg, legenda):
    campos = {"chat_id": TELEGRAM_CHAT_ID, "caption": legenda[:1024], "parse_mode": "HTML"}
    if jpg is None:
        tg("sendMessage", {"chat_id": TELEGRAM_CHAT_ID, "text": legenda[:4000], "parse_mode": "HTML"}, [])
    else:
        tg("sendPhoto", campos, [("photo", jpg)])


def assinatura_mapa(mapa):
    nomes = sorted({p["name"] for p in mapa.get("pois", []) if p.get("name")})
    return hashlib.md5("|".join(nomes).encode()).hexdigest(), nomes


def ler_estado():
    try:
        return json.load(open(ESTADO))
    except Exception:
        return {}


def main():
    forcar = bool(os.environ.get("FORCAR"))
    estado = ler_estado()
    primeira_vez = not estado
    hoje = datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=-3))).strftime("%d/%m/%y")
    logo = logo_pequena()

    # 1) avisos do jogo
    try:
        noticias = get_json(URL_NOTICIAS)
        avisos = coletar_avisos(noticias, estado)
    except Exception as e:
        print("erro nas noticias:", e)
        avisos = []
    if avisos:
        enviados = 0
        for ident, t, c, u, rot in avisos[:5]:
            if rot != "SALVE O MUNDO" and assuntos.ja_saiu(t):      # outro robo ja postou esse assunto
                estado["ids"] = (estado.get("ids", []) + [ident])[-200:]
                print("assunto ja saiu:", t)
                continue
            try:
                enviar_aviso(imagem_limpa(baixar(u)), legenda_aviso(t, c, rot))
            except Exception as e:
                print("nao consegui enviar este aviso, tento na proxima vez:", t, "|", e)
                continue
            estado["ids"] = (estado.get("ids", []) + [ident])[-200:]
            assuntos.anotar(estado, t)
            json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)   # salva a cada envio
            enviados += 1
        print("avisos enviados:", enviados)
    else:
        print("sem avisos novos")

    # 2) mapa (so avisa quando a lista de lugares muda)
    try:
        mapa = get_json(URL_MAPA)
        sig, nomes = assinatura_mapa(mapa)
        antes = estado.get("mapa_nomes")
        if estado.get("mapa_sig") != sig:
            if antes is not None or forcar:
                novos = [n for n in nomes if n not in (antes or [])]
                img = baixar((mapa.get("images") or {}).get("pois"))
                if img is not None:
                    img = ImageOps.contain(img.convert("RGB"), (1280, 1280))
                    buf = io.BytesIO()
                    img.save(buf, "JPEG", quality=90)
                    leg = "🗺️ <b>O mapa do Fortnite mudou!</b>\n"
                    if novos:
                        leg += "\n📍 Lugares novos: " + html.escape(", ".join(novos[:10])) + "\n"
                    leg += "\n💜 Use o código <b>lorivas</b> ao comprar. Vai ajudar muito!"
                    tg("sendPhoto", {"chat_id": TELEGRAM_CHAT_ID, "caption": leg[:1024], "parse_mode": "HTML"},
                       [("photo", buf.getvalue())])
                    print("mapa enviado")
            else:
                print("mapa registrado (primeira vez, sem enviar)")
            estado["mapa_sig"], estado["mapa_nomes"] = sig, nomes
    except Exception as e:
        print("erro no mapa:", e)

    json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "teste":
        os.environ["SEM_IMAGENS"] = "1"
        n = json.load(open(sys.argv[2]))["data"]
        av = coletar_avisos(n, {})
        for i, (_, t, c, u, rot) in enumerate(av, 1):
            print(legenda_aviso(t, c, rot)); print("-----")
        print(len(av), "avisos")
    else:
        main()
