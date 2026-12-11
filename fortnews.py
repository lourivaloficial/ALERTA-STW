import html, io, json, os, re, sys, urllib.parse, urllib.request, uuid
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
URL_FEED = "https://fortnitenews.com/feed"
NOME_FONTE = "Fortnite News"
ESTADO = "fortnews_estado.json"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
IDADE_MAX_HORAS = 36     # noticias mais velhas que isso sao ignoradas
MAX_POR_EXECUCAO = 4     # no maximo 4 noticias por vez (as outras saem na proxima checagem)
# Noticias que nao interessam ao grupo (palavras no titulo, em minusculo). Edite a vontade.
IGNORAR_TITULO = ("tim sweeney", "executives", "lawsuit", "layoffs", "stock", "artificial intelligence", "ai critics")
IGNORAR_PALAVRA_AI = True    # ignora titulos com a palavra "AI"
# Termos que a traducao automatica nao deve mexer, ou que tem traducao fixa.
TERMOS = {
    "Fortnite": "Fortnite", "Palworld": "Palworld", "Hello Neighbor": "Hello Neighbor", "Stray": "Stray",
    "Reanimal": "Reanimal", "Epic Games Store": "Epic Games Store", "Epic Games": "Epic Games",
    "V-Bucks": "V-Bucks", "Save the World": "Salve o Mundo", "Item Shop": "Loja de Itens",
    "Battle Royale": "Battle Royale", "Rocket League": "Rocket League", "The Game Awards": "The Game Awards",
    "Icon Series": "Série Ícones", "Chapter": "Capítulo", "Crew": "Crew", "Fortnite Festival": "Fortnite Festival",
}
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


# ---------- traducao ----------
def _google(texto):
    url = ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=pt&dt=t&q="
           + urllib.parse.quote(texto))
    req = urllib.request.Request(url, headers=UA)
    dados = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
    return "".join(seg[0] for seg in dados[0] if seg and seg[0])


def traduzir(texto):
    """Devolve (texto, traduziu?). Se falhar, devolve o original em ingles."""
    texto = (texto or "").strip()
    if not texto or os.environ.get("SEM_TRADUCAO"):
        return texto, False
    try:
        mapa, t = {}, texto
        for i, (en, pt) in enumerate(sorted(TERMOS.items(), key=lambda kv: -len(kv[0]))):
            if re.search(re.escape(en), t):
                chave = f"XQ{i}QX"
                mapa[chave] = pt
                t = re.sub(re.escape(en), chave, t)
        saida = _google(t)
        if all(k in saida for k in mapa):
            for k, pt in mapa.items():
                saida = saida.replace(k, pt)
            return saida.strip(), True
        return _google(texto).strip(), True     # os marcadores se perderam: traduz sem proteger
    except Exception as e:
        print("traducao falhou, usando ingles:", e)
        return texto, False


# ---------- feed ----------
NS = {"content": "http://purl.org/rss/1.0/modules/content/", "media": "http://search.yahoo.com/mrss/"}


def texto_limpo(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def resumo(conteudo, limite=380):
    partes = []
    for p in re.findall(r"<p>(.*?)</p>", conteudo, flags=re.S):
        t = texto_limpo(p)
        if len(t) < 25 or re.search(r"giving away|giveaway|click here|join now|discord", t, re.I):
            continue
        partes.append(t)
        if sum(len(x) for x in partes) >= limite * 0.6:
            break
    txt = " ".join(partes)
    if len(txt) > limite:
        corte = txt[:limite]
        txt = corte[:max(corte.rfind(". "), corte.rfind("? "), corte.rfind("! "))].strip() or corte.rsplit(" ", 1)[0] + "…"
        if not txt.endswith((".", "!", "?", "…")):
            txt += "."
    return txt


def imagem_da_materia(conteudo, capa):
    m = re.search(r"<figure[^>]*>.*?<img[^>]+src=\"([^\"]+)\"", conteudo, flags=re.S)
    return m.group(1) if m else capa


def ler_feed(xml_texto):
    raiz = ET.fromstring(xml_texto)
    itens = []
    for it in raiz.iter("item"):
        titulo = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        guid = (it.findtext("guid") or link).strip()
        data = it.findtext("pubDate")
        try:
            dt = parsedate_to_datetime(data)
        except Exception:
            continue
        cont = it.findtext("{%s}encoded" % NS["content"]) or it.findtext("description") or ""
        capa_el = it.find("media:content", NS)
        capa = capa_el.get("url") if capa_el is not None else None
        itens.append({"id": guid, "titulo": titulo, "link": link, "data": dt,
                      "resumo": resumo(cont), "imagem": imagem_da_materia(cont, capa)})
    return itens


def interessa(titulo):
    t = titulo.lower()
    if any(p in t for p in IGNORAR_TITULO):
        return False
    if IGNORAR_PALAVRA_AI and re.search(r"\bai\b", t):
        return False
    return True


def selecionar(itens, estado):
    vistos = set(estado.get("ids", [])) | set(estado.get("ignorados", []))
    limite = datetime.now(timezone.utc) - timedelta(hours=IDADE_MAX_HORAS)
    novos = []
    for i in sorted(itens, key=lambda x: x["data"]):
        if i["id"] in vistos or i["data"] < limite:
            continue
        if not interessa(i["titulo"]):
            estado.setdefault("ignorados", []).append(i["id"])
            continue
        novos.append(i)
    return novos


# ---------- imagem ----------
def fundo(h):
    g = Image.radial_gradient("L").resize((W, h), Image.BICUBIC)
    return ImageOps.colorize(g, (88, 50, 165), (24, 14, 48)).convert("RGBA")


def logo_pequena():
    try:
        lg = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")).convert("RGBA")
        return lg.resize((int(lg.width * 64 / lg.height), 64), Image.LANCZOS)
    except Exception:
        return None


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


def cartao(titulo, corpo, img, rotulo, logo):
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    ft, fc, ff = fonte(True, 40), fonte(False, 27), fonte(False, 20)
    lt = quebrar(tmp, titulo, ft, W - 2 * PAD)
    lc = quebrar(tmp, corpo, fc, W - 2 * PAD) if corpo else []
    iw = W - 2 * PAD
    ih = int(iw * 9 / 16)
    H = 90 + ih + 24 + len(lt) * 50 + (14 + len(lc) * 38 if lc else 0) + 24 + 30 + 24
    im = fundo(H)
    d = ImageDraw.Draw(im)
    x = PAD
    if logo:
        im.alpha_composite(logo, (PAD, 12))
        x = PAD + logo.width + 16
    d.text((x, 26), rotulo, font=fonte(True, 26), fill="white")
    d.text((W - PAD, 30), "USE O CÓDIGO LORIVAS", font=fonte(True, 22), fill=(255, 200, 40), anchor="ra")
    base = Image.new("RGBA", (iw, ih), (60, 40, 120, 255))
    if img is not None:
        base.alpha_composite(ImageOps.fit(img, (iw, ih), Image.LANCZOS))
    m = Image.new("L", (iw, ih), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, iw - 1, ih - 1], 18, fill=255)
    im.paste(base, (PAD, 90), m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([PAD, 90, PAD + iw - 1, 90 + ih - 1], 18, outline=(255, 200, 40), width=3)
    y = 90 + ih + 24
    for l in lt:
        d.text((PAD, y), l, font=ft, fill=(255, 200, 40))
        y += 50
    if lc:
        y += 14
        for l in lc:
            d.text((PAD, y), l, font=fc, fill=(235, 230, 255))
            y += 38
    d.text((PAD, H - 40), f"Fonte: {NOME_FONTE}", font=ff, fill=(170, 160, 210))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=90)
    return buf.getvalue()


# ---------- telegram ----------
def enviar_foto(jpg, legenda):
    b = uuid.uuid4().hex
    corpo = b""
    for k, v in (("chat_id", TELEGRAM_CHAT_ID), ("caption", legenda)):
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    corpo += (f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="noticia.jpg"\r\n'
              f'Content-Type: image/jpeg\r\n\r\n').encode() + jpg + b"\r\n"
    corpo += f"--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    urllib.request.urlopen(req, timeout=120).read()


def montar(item, logo):
    titulo, ok1 = traduzir(item["titulo"])
    corpo, ok2 = traduzir(item["resumo"])
    jpg = cartao(titulo, corpo, baixar(item["imagem"]), "NOTÍCIAS FORTNITE", logo)
    legenda = (f"📰 {titulo}\n\n🔗 Fonte: {NOME_FONTE}\n{item['link']}\n\n"
               f"Considere usar o código lorivas ao comprar. Vai ajudar muito! #fortnite")
    return jpg, legenda[:1024]


def ler_estado():
    try:
        return json.load(open(ESTADO))
    except Exception:
        return {}


def main():
    estado = ler_estado()
    req = urllib.request.Request(URL_FEED, headers=UA)
    itens = ler_feed(urllib.request.urlopen(req, timeout=60).read().decode("utf-8", errors="replace"))
    novos = selecionar(itens, estado)[:MAX_POR_EXECUCAO]
    logo = logo_pequena()
    for item in novos:
        jpg, legenda = montar(item, logo)
        enviar_foto(jpg, legenda)
        estado.setdefault("ids", []).append(item["id"])
        print("noticia enviada:", item["titulo"])
    if not novos:
        print("sem noticias novas")
    estado["ids"] = estado.get("ids", [])[-300:]
    estado["ignorados"] = estado.get("ignorados", [])[-300:]
    json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
