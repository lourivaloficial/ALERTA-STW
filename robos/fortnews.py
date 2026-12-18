import html, io, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request, uuid
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps
import marca
import assuntos

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
TOPICO = "noticias"                  # sala do grupo (numero em topicos.json)
# Fontes de noticias. Para desligar uma, apague a linha dela.
# "max" = limite de posts por execucao; "horas" = so noticias mais novas que isso.
FONTES = [
    {"nome": "Fortnite News", "url": "https://fortnitenews.com/feed", "idioma": "en", "max": 4, "horas": 36},
    # The Click: o feed so traz o titulo; "pagina" busca a imagem e o texto na materia.
    {"nome": "The Click", "url": "https://www.theclick.gg/category/games/fortnite/feed/", "idioma": "en",
     "max": 3, "horas": 8, "pagina": True,
     "ignorar": ("how ", "where", "all ", "why ", "quests", "locations", "week ", "recipes", "guide", "lego", "best ",
                 "explained", "controversy", "save the world", "mastery monday", "infinite hours")},
    # {"nome": "CriticalHits", "url": "https://criticalhits.com.br/tag/fortnite/feed/", "idioma": "pt", "max": 2, "horas": 12},   # desligado: texto de blog, atrasado e sem video
    # {"nome": "Dexerto", "url": "https://www.dexerto.com/fortnite/feed/", "idioma": "en", "max": 2, "horas": 12},   # desligado: texto de blog, atrasado e sem video
]
NOME_FONTE = "Fortnite News"   # aparece no rodape das imagens-cartao
MAX_TOTAL = 6            # limite geral de posts por execucao
# Titulos em portugues que sao guia/tutorial (nao vao para o grupo). Edite a vontade (minusculo).
IGNORAR_TITULO_PT = ("como encontrar", "como derrotar", "onde encontrar", "respostas", "dicas", "guia ", "melhores ")
ESTADO = "estado/fortnews_estado.json"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
IDADE_MAX_HORAS = 36     # noticias mais velhas que isso sao ignoradas
MAX_PARAGRAFOS = 2       # paragrafos (uma frase de cada) no post
MAX_TOPICOS = 3          # itens de lista (mudancas de patch etc.)
LIMITE_TEXTO = 800       # caracteres (em ingles) do texto da materia que vao na legenda
MAX_POR_EXECUCAO = 4     # no maximo 4 noticias por vez (as outras saem na proxima checagem)
MAX_TENTATIVAS_TRADUCAO = 3   # se a traducao falhar, tenta de novo nas proximas checagens antes de mandar em ingles
# Noticias que nao interessam ao grupo (palavras no titulo, em minusculo). Edite a vontade.
IGNORAR_TITULO = ("tim sweeney", "executives", "lawsuit", "layoffs", "stock", "artificial intelligence", "ai critics", "use of ai")
IGNORAR_PALAVRA_AI = True    # ignora titulos com a palavra "AI"
# Termos que a traducao automatica nao deve mexer, ou que tem traducao fixa.
TERMOS = {
    "Fortnite": "Fortnite", "Palworld": "Palworld", "Hello Neighbor": "Hello Neighbor", "Stray": "Stray",
    "Reanimal": "Reanimal", "Epic Games Store": "Epic Games Store", "Epic Games": "Epic Games",
    "V-Bucks": "V-Bucks", "Save the World": "Salve o Mundo", "Item Shop": "Loja de Itens",
    "Battle Royale": "Battle Royale", "Rocket League": "Rocket League", "The Game Awards": "The Game Awards",
    "Doctor Doom": "Doutor Destino", "Reload": "Reload", "Winterfest": "Festival Invernal",
    "Icon Series": "Série Ícones", "Trailer": "Trailer", "Doomsday Island": "Ilha Doutor Destino",
    "Doomsday": "Doutor Destino", "Mastery Monday": "Segunda da Dominação", "Chapter": "Capítulo", "Crew": "Crew", "Fortnite Festival": "Fortnite Festival",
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


def _mymemory(texto):
    """Segundo tradutor (limite de ~500 caracteres por pedido, entao traduz por frases)."""
    frases = re.split(r"(?<=[.!?])\s+", texto)
    blocos, atual = [], ""
    for fr in frases:
        if len(atual) + len(fr) + 1 > 450 and atual:
            blocos.append(atual)
            atual = fr
        else:
            atual = (atual + " " + fr).strip()
    if atual:
        blocos.append(atual)
    saida = []
    for b in blocos:
        url = ("https://api.mymemory.translated.net/get?langpair=en|pt-br&q=" + urllib.parse.quote(b))
        req = urllib.request.Request(url, headers=UA)
        dados = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
        if str(dados.get("responseStatus")) != "200":
            raise RuntimeError("mymemory: " + str(dados.get("responseDetails")))
        saida.append(html.unescape(dados["responseData"]["translatedText"]))
    return " ".join(saida)


def _google2(texto):
    """Outro endereco do Google, com limite separado."""
    url = ("https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=en&tl=pt&q="
           + urllib.parse.quote(texto))
    dados = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode())
    saida = dados[0]
    return saida[0] if isinstance(saida, list) else saida


TRADUTORES = (("google", _google), ("google2", _google2), ("mymemory", _mymemory))


def traduzir(texto):
    """Devolve (texto, traduziu?). Tenta cada tradutor; se todos falharem, devolve o original."""
    texto = (texto or "").strip()
    if not texto or os.environ.get("SEM_TRADUCAO"):
        return texto, False
    mapa, t = {}, texto
    for i, (en, pt) in enumerate(sorted(TERMOS.items(), key=lambda kv: -len(kv[0]))):
        if re.search(re.escape(en), t):
            chave = f"XQ{i}QX"
            mapa[chave] = pt
            t = re.sub(re.escape(en), chave, t)
    for nome, func in TRADUTORES:
        try:
            saida = func(t)
            if not all(k in saida for k in mapa):      # os marcadores se perderam: traduz sem proteger
                saida = func(texto)
                return saida.strip(), True
            for k, pt in mapa.items():
                saida = saida.replace(k, pt)
            return saida.strip(), True
        except Exception as e:
            print(f"tradutor {nome} falhou:", e)
    return texto, False


# ---------- feed ----------
NS = {"content": "http://purl.org/rss/1.0/modules/content/", "media": "http://search.yahoo.com/mrss/"}


def texto_limpo(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


LIXO = re.compile(r"react below|follow us|as always|we.ll keep you updated|giving away|giveaway|click here|"
                  r"join now|discord|subscribe|sign up|appeared first on|apareceu primeiro|the post .* appeared|"
                  r"leia mais|read more|continue reading|confira o post completo|post completo|em critical hits|"
                  r"o post .* apareceu|originally published|first appeared on", re.I)


def partes_texto(conteudo):
    """Paragrafos e itens de lista da materia, sem figuras, anuncios e frases de rodape."""
    corpo = re.sub(r"<figure.*?</figure>", "", conteudo, flags=re.S)
    corpo = re.sub(r'<div class="kg-card kg-callout.*?</div></div>', "", corpo, flags=re.S)
    partes = []
    for m in re.finditer(r"<(p|li)[^>]*>(.*?)</\1>", corpo, flags=re.S):
        t = texto_limpo(m.group(2))
        if len(t) < 25 or LIXO.search(t):
            continue
        partes.append(("• " if m.group(1) == "li" else "") + t)
    return partes


def recortar(partes, limite):
    """Pega partes inteiras ate caber no limite; corta a ultima no fim de uma frase."""
    saida, total = [], 0
    for p in partes:
        if total + len(p) <= limite:
            saida.append(p)
            total += len(p) + 2
            continue
        sobra = limite - total
        if sobra > 120:
            corte = p[:sobra]
            fim = max(corte.rfind(". "), corte.rfind("? "), corte.rfind("! "))
            if fim > 60:
                saida.append(corte[:fim + 1])
        break
    return saida


def imagens_da_materia(conteudo, capa, maximo=3):
    """Ate 3 imagens da materia (sem repetir e sem as capas com a marca do site)."""
    urls = []
    for m in re.finditer(r"<figure[^>]*>.*?<img[^>]+src=\"([^\"]+)\"", conteudo, flags=re.S):
        u = m.group(1)
        if u not in urls and not re.search(r"/NEWS-\d+", u):
            urls.append(u)
    if not urls:
        for m in re.finditer(r"<img[^>]+src=[\"']([^\"']+)[\"']", conteudo):
            u = m.group(1)
            if u not in urls and u.startswith("http") and not re.search(r"emoji|smilies|logo|avatar|gravatar|pixel|1x1|\.gif", u, re.I):
                urls.append(u)
    if not urls and capa:
        urls.append(capa)
    return urls[:maximo]


def video_da_materia(conteudo):
    """Link do primeiro video do YouTube incorporado na materia (ou None)."""
    m = re.search(r"<iframe[^>]+src=[\"'][^\"']*youtube(?:-nocookie)?\.com/embed/([A-Za-z0-9_-]{11})", conteudo)
    return f"https://youtu.be/{m.group(1)}" if m else None


# frase de conselho ou opiniao do site (nao informa nada novo)
CONSELHO = re.compile(r"\b(worth|you should|you may|you might|if you|make sure|we recommend|consider|check(ing)? the|"
                      r"before (buying|you|purchasing|spending)|keep in mind|remember to|don.t forget)\b", re.I)


def sem_conselho(partes):
    """A frase principal sempre fica; das outras, so as que trazem informacao."""
    return partes[:1] + [p for p in partes[1:] if not CONSELHO.search(re.split(r"(?<=[.!?])\s+", p)[0])]


def da_pagina(pagina):
    """(paragrafos, imagens) tirados da pagina da materia."""
    capa = re.search(r'property="og:image" content="([^"]+)"', pagina)
    corpo = re.search(r'class="entry-content single-content.*?(?=</article>|<footer|$)', pagina, re.S)
    corpo = re.split(r"<h[23][^>]*>[^<]*(?:Related|Frequently)", corpo[0])[0] if corpo else ""
    return partes_texto(corpo), [html.unescape(capa[1])] if capa else []


def ler_feed(xml_texto, fonte=None):
    fonte = fonte or FONTES[0]
    raiz = ET.fromstring(xml_texto)
    itens = []
    for it in raiz.iter("item"):
        titulo = html.unescape((it.findtext("title") or "").strip())
        link = (it.findtext("link") or "").strip()
        guid = (it.findtext("guid") or link).strip()
        data = it.findtext("pubDate")
        try:
            dt = parsedate_to_datetime(data)
        except Exception:
            continue
        if any(p in titulo.lower() for p in fonte.get("ignorar", ())):      # guias e o que outro robo ja cobre
            continue
        cont = it.findtext("{%s}encoded" % NS["content"]) or it.findtext("description") or ""
        capa_el = it.find("media:content", NS)
        capa = capa_el.get("url") if capa_el is not None else None
        if capa is None:
            enc = it.find("enclosure")
            capa = enc.get("url") if enc is not None and "image" in (enc.get("type") or "image") else None
        itens.append({"id": guid, "titulo": titulo, "link": link, "data": dt,
                      "partes": partes_texto(cont), "imagens": imagens_da_materia(cont, capa),
                      "video": video_da_materia(cont),
                      "fonte": fonte["nome"], "idioma": fonte["idioma"]})
    return itens


COMUNS = {"fortnite", "epic", "games", "game", "coming", "chega", "chegando", "novo", "nova", "new", "with", "para"}


def nomes_proprios(titulo):
    """Palavras que identificam o assunto (nomes proprios e numeros), para achar a mesma noticia em outra fonte."""
    return {p.lower() for p in re.findall(r"\b[A-ZÀ-Ý0-9][\wÀ-ÿ'-]{3,}", titulo)} - COMUNS


def repetida(titulo, estado):
    meus = nomes_proprios(titulo)
    return len(meus) >= 2 and any(len(meus & set(t)) >= 2 for t in estado.get("titulos", []))


def interessa(titulo, idioma="en"):
    t = titulo.lower()
    if idioma == "pt" and any(p in t for p in IGNORAR_TITULO_PT):
        return False
    if any(p in t for p in IGNORAR_TITULO):
        return False
    if IGNORAR_PALAVRA_AI and re.search(r"\bai\b", t):
        return False
    return True


def selecionar(itens, estado, horas=None):
    vistos = set(estado.get("ids", [])) | set(estado.get("ignorados", []))
    limite = datetime.now(timezone.utc) - timedelta(hours=horas or IDADE_MAX_HORAS)
    novos = []
    for i in sorted(itens, key=lambda x: x["data"]):
        if i["id"] in vistos or i["data"] < limite:
            continue
        if not interessa(i["titulo"], i.get("idioma", "en")):
            estado.setdefault("ignorados", []).append(i["id"])
            continue
        if repetida(i["titulo"], estado):                     # a mesma noticia ja saiu por outra fonte
            estado.setdefault("ignorados", []).append(i["id"])
            continue
        novos.append(i)
    return novos


# ---------- imagem ----------
def fundo(h):
    return marca.fundo(W, h)


def logo_pequena():
    return marca.logo(260, 136)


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


TOPO = 156                       # altura do cabecalho com a logo


def cartao(titulo, corpo, img, rotulo, logo):
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    ft, fc, ff = fonte(True, 40), fonte(False, 27), fonte(False, 20)
    lt = quebrar(tmp, titulo, ft, W - 2 * PAD)
    lc = quebrar(tmp, corpo, fc, W - 2 * PAD) if corpo else []
    iw = W - 2 * PAD
    ih = int(iw * 9 / 16)
    H = TOPO + ih + 24 + len(lt) * 50 + (14 + len(lc) * 38 if lc else 0) + 24 + 30 + 24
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
    d.text((PAD, H - 40), f"Fonte: {NOME_FONTE}", font=ff, fill=marca.APAGADO)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=90)
    return buf.getvalue()


# ---------- telegram ----------
MARCA_NA_IMAGEM = False    # True = poe a logo pequena no canto de cima das imagens


def foto_limpa(img, logo):
    """Arte da materia sem nada por cima (a logo so entra se MARCA_NA_IMAGEM = True)."""
    LARG = 1280
    img = img.convert("RGB")
    h = int(img.height * LARG / img.width)
    img = img.resize((LARG, h), Image.LANCZOS)
    if h > 900:                                   # arte muito alta: corta no centro
        topo = (h - 900) // 2
        img, h = img.crop((0, topo, LARG, topo + 900)), 900
    if MARCA_NA_IMAGEM and logo is not None:
        base = img.convert("RGBA")
        base.alpha_composite(logo, (24, 20))
        img = base.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def _multipart(campos, arquivos):
    b = uuid.uuid4().hex
    corpo = b""
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for nome, dados in arquivos.items():
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="{nome}"; filename="{nome}.jpg"\r\n'
                  f'Content-Type: image/jpeg\r\n\r\n').encode() + dados + b"\r\n"
    corpo += f"--{b}--\r\n".encode()
    return corpo, f"multipart/form-data; boundary={b}"


# oferta do tipo "compre e ganhe a skin": facil de entender errado, o dono confirma antes
COMPRA = r"(?:compr(?:e|a|ar|ando)\b|adquir|pr[ée]-?(?:venda|compra)|purchas|pre-?order)"
GANHA = r"(?:ganh|receb|leve\b|desbloque|b[ôo]nus|de brinde|get\b|unlock)"


def motivo_para_confirmar(jpgs, legenda):
    if not jpgs:
        return "veio sem imagem"
    t = re.sub(r"<[^>]+>", "", legenda).split("💜 Use o código")[0]          # o rodape tambem fala em comprar
    if (re.search(f"{COMPRA}.{{0,160}}{GANHA}|{GANHA}.{{0,160}}{COMPRA}", t, re.I | re.S)
            and re.search(r"skin|traje|outfit|gesto|picareta|mochila", t, re.I)):
        return 'parece oferta de "compre e ganhe"'
    return ""


def _telegram(metodo, corpo, tipo):
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{metodo}", data=corpo,
                                 headers={"Content-Type": tipo})
    return json.loads(abrir(req, 120).decode())["result"]


def _json(metodo, **dados):
    return _telegram(metodo, json.dumps(dados).encode(), "application/json")


def botoes(extra=""):
    """Os mesmos botoes do privado.py: e ele que publica no grupo quando o dono toca."""
    return {"inline_keyboard": [[{"text": "✅ Publicar", "callback_data": "publicar" + extra},
                                 {"text": "❌ Descartar", "callback_data": "descartar"}]]}


def enviar(jpgs, legenda):
    """Vai para o grupo; o que for duvidoso vai para o privado do dono, com os botoes Publicar e Descartar."""
    if marca.sem_post_direto(legenda):
        return
    destino, teclado = TELEGRAM_CHAT_ID, {}
    motivo = motivo_para_confirmar(jpgs, legenda)
    if motivo:
        import discord_noticias                     # aqui para nao importar em circulo
        destino = discord_noticias.dono()
        teclado = {"reply_markup": json.dumps(botoes())}
        _json("sendMessage", chat_id=destino, text=f"⚠️ Confirme antes de publicar: {motivo}.")
    if not jpgs:                                   # materia sem imagem: vai so o texto
        _json("sendMessage", **marca.nos_campos({"chat_id": destino, **marca.fio(TOPICO, destino), "text": legenda[:4000], "parse_mode": "HTML",
                                                 **teclado}, {"🚨": "noticias"}))
        return
    if len(jpgs) == 1:
        campos = marca.nos_campos({"chat_id": destino, **marca.fio(TOPICO, destino), "caption": legenda, "parse_mode": "HTML", **teclado},
                                  {"🚨": "noticias"})
        corpo, tipo = _multipart(campos, {"photo": jpgs[0]})
        metodo = "sendPhoto"
    else:
        midia = []
        for k in range(len(jpgs)):
            m = {"type": "photo", "media": f"attach://f{k}"}
            if k == 0:
                m.update({"caption": legenda, "parse_mode": "HTML"})
            midia.append(m)
        corpo, tipo = _multipart(marca.nos_campos({"chat_id": destino, **marca.fio(TOPICO, destino), "media": json.dumps(midia)}, {"🚨": "noticias"}),
                                 {f"f{k}": j for k, j in enumerate(jpgs)})
        metodo = "sendMediaGroup"
    resposta = _telegram(metodo, corpo, tipo)
    if motivo and len(jpgs) > 1:                    # album nao aceita botoes: vao numa mensagem a parte
        ids = [m["message_id"] for m in resposta]
        _json("sendMessage", chat_id=destino, text="Publicar no grupo?", reply_to_message_id=ids[0],
              reply_markup=botoes(f":{ids[0]}-{ids[-1]}"))


def enviar_video(url):
    """Segunda mensagem, sem som e sem link aparente: so o titulo e o player do YouTube."""
    if marca.sem_post_direto(url):
        return
    dados = {"chat_id": TELEGRAM_CHAT_ID, **marca.fio(TOPICO, TELEGRAM_CHAT_ID), "text": "🎬 Assista ao vídeo", "disable_notification": True,
             "link_preview_options": {"url": url, "prefer_large_media": True}}
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                                 data=json.dumps(dados).encode(), headers={"Content-Type": "application/json"})
    abrir(req, 60)


EMOJIS_TITULO = [
    (("collab", "colabora", "crossover", "x fortnite"), "🤝"), (("hotfix", "nerf", "buff", "balance", "patch", "update", "atualiza"), "🛠️"),
    (("skin", "outfit", "traje", "cosmetic"), "👕"), (("leak", "vaz"), "👀"), (("event", "evento", "live", "concert", "show"), "🎤"),
    (("season", "temporada", "chapter", "capítulo", "capitulo"), "🚀"), (("map", "mapa"), "🗺️"), (("vbucks", "v-bucks", "free", "grátis", "gratis"), "🎁"),
    (("delay", "adiado", "bug", "down", "maintenance", "manutenção"), "⚠️"), (("release", "lança", "lanca", "trailer"), "🎬"),
]
EMOJIS_TEXTO = [
    (("trailer", "vídeo", "video"), "🎬"), (("novembro", "dezembro", "janeiro", "fevereiro", "novemb", "decemb", "january"), "📅"),
    (("traje", "outfit", "skin"), "👕"), (("arma", "weapon", "rifle", "dano", "damage"), "🔫"), (("gesto", "emote"), "💃"),
    (("loja", "comprar", "pré-compra", "pre-purchase"), "🛒"), (("ainda não", "has not", "sem data", "not yet"), "❓"),
]


def escolher_emoji(texto, tabela, padrao):
    t = texto.lower()
    for chaves, emoji in tabela:
        if any(c in t for c in chaves):
            return emoji
    return padrao


DETALHE_INUTIL = re.compile(r"trailer|opens (in|with)|shows|wearing|standing|appears? |can be seen|first tile|next up|"
                            r"tile|teased|screenshot|pictured|looks like|aesthetic|features a|cast of", re.I)
TEM_FATO = re.compile(r"\d|available|coming|arrive|release|launch|free|reward|price|v-bucks|live|now|will |starts?|ends?|"
                      r"added|removed|changes|fixed|nerf|buff|increase|reduc", re.I)


def escolher_partes(partes):
    """Lide (1o paragrafo) + so o que traz fato util: datas, itens, valores, mudancas. Corta descricao."""
    if not partes:
        return []
    saida = [partes[0]]
    for p in partes[1:]:
        lista = p.startswith("• ")
        if not lista and DETALHE_INUTIL.search(p):
            continue
        if lista or TEM_FATO.search(p):
            saida.append(p)
    return saida


def montar(item, logo, estado):
    """Devolve (lista de imagens, legenda), ou None se a traducao falhou e ainda vale tentar de novo depois."""
    pt = item.get("idioma") == "pt"
    titulo, ok = (item["titulo"], True) if pt else traduzir(item["titulo"])
    titulo = re.sub(r"^fortnite\s*[–—-]\s*", "", titulo, flags=re.I) or titulo
    resultado = []
    partes = item["partes"][:2] if pt else escolher_partes(item["partes"])
    for p in recortar(partes, LIMITE_TEXTO):
        item_lista = "• " if p.startswith("• ") else ""
        if pt:
            resultado.append(p)
            continue
        t, o = traduzir(p[len(item_lista):])
        ok = ok and o
        resultado.append(item_lista + t)
    if not ok:
        tent = estado.setdefault("tentativas", {})
        tent[item["id"]] = tent.get(item["id"], 0) + 1
        if tent[item["id"]] < MAX_TENTATIVAS_TRADUCAO:
            print(f"sem traducao ({tent[item['id']]}/{MAX_TENTATIVAS_TRADUCAO}), tento de novo depois:", item["titulo"])
            return None
        print("traducao indisponivel, enviando em ingles:", item["titulo"])
    jpgs = []
    for u in item["imagens"]:
        im = baixar(u)
        if im is not None:
            jpgs.append(foto_limpa(im, logo))
    emoji_titulo = escolher_emoji(item["titulo"] + " " + titulo, EMOJIS_TITULO, "🚨")
    blocos, giro = [], 0
    paragrafos = [r for r in resultado if not r.startswith("• ")][:MAX_PARAGRAFOS]
    topicos = [r for r in resultado if r.startswith("• ")][:MAX_TOPICOS]
    for r in [r for r in resultado if r in paragrafos or r in topicos]:     # post curto, na ordem da materia
        lista = r.startswith("• ")
        txt = r[2:] if lista else r
        txt = re.split(r"(?<=[.!?])\s+", txt)[0]          # so a primeira frase de cada paragrafo
        if len(txt) > 220:
            txt = txt[:219].rsplit(" ", 1)[0] + "…"
        e = "▪️" if lista else escolher_emoji(txt, EMOJIS_TEXTO, ["🔹", "🔸"][giro % 2])
        giro += 0 if lista else 1
        blocos.append((lista, f"{e} {html.escape(txt)}"))
    prefixo = "" if "FORTNITE" in titulo.upper() else "Fortnite | "
    cabeca = f"{emoji_titulo} <b>{prefixo}{html.escape(marca.sem_caixa_alta(titulo))}</b>\n\n"
    rodape = "\n\n💜 Use o código <b>lorivas</b> ao comprar. Vai ajudar muito!"      # sem link de materia
    def juntar(bl):
        t = ""
        for k, (lista, b) in enumerate(bl):
            t += ("\n" if lista and k and bl[k - 1][0] else "\n\n" if k else "") + b
        return t
    texto = juntar(blocos)
    while len(re.sub(r"<[^>]+>", "", cabeca + texto + rodape)) > 1000 and len(blocos) > 1:
        blocos.pop()
        texto = juntar(blocos)
    return jpgs, cabeca + texto + rodape


# ---------- videos oficiais (canais da Epic no YouTube) ----------
CANAL_BR = "UCaqLTryO8w6MQwpkFRVS4ow"        # Fortnite Brasil (ja vem em portugues)
CANAL_GLOBAL = "UClG8odDC8TS6Zpqk9CGVQiQ"    # Fortnite (ingles, costuma sair primeiro)
VIDEO_HORAS = 24          # so videos publicados ha menos que isso
ESPERA_BR_MIN = 30        # o video em ingles so sai se o canal BR e o Discord (discord_noticias.py) nao mandarem antes
MAX_VIDEOS = 3            # por execucao
ESPERA_PC_MIN = 0         # por 15 quando a tarefa do PC estiver instalada. o PC do dono (videos_pc.py) tem esse tempo para mandar o video; depois vai o link
NO_PC = False             # videos_pc.py muda para True: la so vai video de verdade, nunca o link
TENTATIVAS_DOWNLOAD = 2   # rodadas tentando baixar antes de mandar so a imagem (cada uma usa outro servidor)
ATOM = {"a": "http://www.w3.org/2005/Atom", "m": "http://search.yahoo.com/mrss/"}


def ler_canal(xml_texto):
    """Videos normais do canal (Shorts ficam de fora)."""
    itens = []
    for e in ET.fromstring(xml_texto).findall("a:entry", ATOM):
        link = e.find("a:link", ATOM).get("href")
        m = re.search(r"watch\?v=([A-Za-z0-9_-]{11})", link)
        if not m:
            continue
        itens.append({"url": f"https://youtu.be/{m.group(1)}",
                      "titulo": (e.findtext("a:title", "", ATOM)).strip(),
                      "descricao": e.findtext("m:group/m:description", "", ATOM),
                      "data": datetime.fromisoformat(e.findtext("a:published", "", ATOM))})
    return itens


def escolher_videos(br, ingles, enviados, agora):
    """Lista de (video, em_ingles, urls_para_marcar). A versao brasileira tem preferencia."""
    def perto(a, b):
        return abs((a["data"] - b["data"]).total_seconds()) <= 600

    def novo(v):
        return v["url"] not in enviados and agora - v["data"] <= timedelta(hours=VIDEO_HORAS)
    saida = []
    for v in br:
        if novo(v):
            saida.append((v, False, [v["url"]] + [g["url"] for g in ingles if perto(g, v)]))
    for v in ingles:
        if novo(v) and agora - v["data"] >= timedelta(minutes=ESPERA_BR_MIN) and not any(perto(v, b) for b in br):
            saida.append((v, True, [v["url"]]))
    return sorted(saida, key=lambda x: x[0]["data"])


def resumo_video(descricao):
    """Primeiras linhas uteis da descricao (antes das redes sociais), ex.: data + frase."""
    uteis = []
    for l in (x.strip() for x in descricao.split("\n")):
        if re.match(r"(follow|siga)\b", l, re.I):
            break
        if l and "http" not in l and not l.startswith("#"):
            uteis.append(l)
    return " ".join(uteis[:2])[:300]


def legenda_video(titulo, resumo):
    texto = f"🎬 <b>{html.escape(marca.sem_caixa_alta(titulo))}</b>"
    if resumo and resumo.lower().rstrip(".!") != titulo.lower().rstrip(".!"):
        texto += f"\n\n{html.escape(resumo)}"
    return texto + "\n\n💜 Use o código <b>lorivas</b> ao comprar. Vai ajudar muito!"


def arrumar_cookies(texto):
    """Devolve o texto no formato Netscape (cookies.txt), ou "" se nao der. Nunca mostra o conteudo."""
    linhas = [l for l in texto.replace("\ufeff", "").replace("\r", "").split("\n") if l.strip()]
    boas = []
    for l in linhas:                      # ao copiar e colar, as tabulacoes podem virar espacos
        c = l.strip().split(None, 6)
        if len(c) >= 6 and c[1] in ("TRUE", "FALSE") and c[3] in ("TRUE", "FALSE") and c[4].isdigit():
            boas.append("\t".join(c if len(c) == 7 else c + [""]))
    if not boas:
        jeito = "esta em JSON" if texto.lstrip()[:1] in ("[", "{") else "nao tem as colunas do cookies.txt"
        print(f"YOUTUBE_COOKIES no formato errado: {jeito} ({len(linhas)} linhas)")
        return ""
    print(f"cookies lidos: {len(boas)} linhas")
    return "# Netscape HTTP Cookie File\n" + "\n".join(boas) + "\n"


def traduzir_falas(textos):
    """Traduz as falas num pedido so (uma por linha); se as linhas se misturarem, traduz uma a uma."""
    tudo, ok = traduzir("\n".join(textos))
    linhas = [l.strip() for l in tudo.split("\n") if l.strip()]
    if ok and len(linhas) == len(textos):
        return linhas
    saida = []
    for t in textos:
        tr, ok = traduzir(t)
        if not ok:
            raise RuntimeError("sem traducao")
        saida.append(tr)
    return saida


def srt_das_legendas(dados):
    """Converte a legenda em ingles do YouTube (json3) em SRT em portugues, sem [Music] e sem linhas sobrepostas."""
    falas = []
    for e in dados.get("events", []):
        texto = "".join(s.get("utf8", "") for s in e.get("segs", []))
        texto = " ".join(re.sub(r"\[[^\]]*\]|>>|♪", " ", texto).split())
        if texto:
            ini = e.get("tStartMs", 0)
            falas.append([ini, ini + e.get("dDurationMs", 2000), texto])
    if not falas:
        return ""
    for a, b in zip(falas, falas[1:]):
        a[1] = min(a[1], b[0])
    for fala, pt in zip(falas, traduzir_falas([f[2] for f in falas])):
        fala[2] = pt

    def hora(ms):
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    return "".join(f"{n}\n{hora(i)} --> {hora(f)}\n{t}\n\n" for n, (i, f, t) in enumerate(falas, 1))


def legendar(pasta, video, url, extra, ffmpeg):
    """Grava a legenda em portugues (fala em ingles traduzida) no video. Devolve o arquivo que vai ser enviado."""
    try:
        cmd = [sys.executable, "-m", "yt_dlp", "--no-playlist", "--js-runtimes", "node", "--skip-download",
               "--write-subs", "--write-auto-subs", "--sub-langs", "en-orig,en", "--sub-format", "json3",
               "-o", os.path.join(pasta, "leg"), *extra, url]
        subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        achadas = [os.path.join(pasta, f"leg.{i}.json3") for i in ("en-orig", "en")]
        with open(next(a for a in achadas if os.path.exists(a)), encoding="utf-8") as f:
            srt = srt_das_legendas(json.load(f))
        if not srt:
            return video
        with open(os.path.join(pasta, "leg.srt"), "w", encoding="utf-8") as f:
            f.write(srt)
        fonte_leg = os.path.join(marca.PASTA, "Anton-Regular.ttf")
        shutil.copy(fonte_leg, pasta)
        saida = os.path.join(pasta, "legendado.mp4")
        estilo = "FontName=Anton,FontSize=18,Outline=1.5,Shadow=0.5,MarginV=20"
        subprocess.run([ffmpeg, "-y", "-i", video, "-vf", f"subtitles=leg.srt:fontsdir=.:force_style='{estilo}'",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "copy",
                        "-movflags", "+faststart", saida], cwd=pasta, check=True, capture_output=True, timeout=300)
        print("legenda gravada no video")
        return saida
    except Exception as e:
        print("sem legenda:", type(e).__name__)
        return video


def baixar_video(url):
    """Baixa o video em MP4 (ate 720p e 49 MB, o limite do bot). Devolve os bytes, ou None se nao der."""
    with tempfile.TemporaryDirectory() as pasta:
        saida = os.path.join(pasta, "video.mp4")
        cmd = [sys.executable, "-m", "yt_dlp", "--no-playlist", "--js-runtimes", "node", "--max-filesize", "49M",
               "-f", "bv*[height<=720][vcodec^=avc1]+ba[language^=pt][ext=m4a]/"     # dublagem em portugues, se houver
                     "bv*[height<=720][vcodec^=avc1]+ba[ext=m4a]/b[height<=720][ext=mp4]",
               "--merge-output-format", "mp4", "-o", saida]
        ffmpeg, idioma = "ffmpeg", os.path.join(pasta, "idioma.txt")
        try:                                                         # junta o video com o som
            import imageio_ffmpeg
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            cmd += ["--ffmpeg-location", ffmpeg]
        except ImportError:
            pass
        cmd += ["--print-to-file", "%(language)s", idioma]           # idioma do audio escolhido
        cookies = os.environ.get("YOUTUBE_COOKIES", "").strip()      # Secret do GitHub: login de uma conta do YouTube
        cookies = arrumar_cookies(cookies) if cookies else ""
        tentativas = []
        if cookies:
            arquivo = os.path.join(pasta, "cookies.txt")             # apagado junto com a pasta
            with open(arquivo, "w", encoding="utf-8", newline="\n") as f:
                f.write(cookies)
            tentativas.append(("com login", ["--cookies", arquivo]))
        for cliente in ("default",):     # poucos pedidos: insistir demais faz o YouTube bloquear o login
            tentativas.append((cliente, ["--extractor-args", "youtube:player_client=" + cliente]))
        for nome, extra in tentativas:
            try:
                r = subprocess.run(cmd + extra + [url], capture_output=True, text=True, timeout=90)
                if os.path.exists(saida) and os.path.getsize(saida) <= 49 * 1024 * 1024:
                    print("video baixado:", nome)
                    pronto = saida
                    with open(idioma, encoding="utf-8") as f:
                        if f.read().startswith("en"):                # sem dublagem: legenda em portugues
                            pronto = legendar(pasta, saida, url, extra, ffmpeg)
                    if os.path.getsize(pronto) > 49 * 1024 * 1024:
                        pronto = saida
                    with open(pronto, "rb") as f:
                        return f.read()
                linhas = [l for l in r.stderr.splitlines() if "cookie file entry" not in l]   # registro e publico
                erros = [l for l in linhas if l.startswith("ERROR")] or [l for l in linhas if l.startswith("WARNING")]
                print(f"nao baixou ({nome}):", " | ".join(erros)[:200])
            except Exception as e:
                print(f"nao baixou ({nome}):", type(e).__name__)
    return None


def enviar_mp4(mp4, legenda):
    if marca.sem_post_direto(legenda):
        return
    campos = marca.nos_campos({"chat_id": TELEGRAM_CHAT_ID, **marca.fio(TOPICO, TELEGRAM_CHAT_ID), "caption": legenda, "parse_mode": "HTML",
                               "supports_streaming": "true", "width": "1280", "height": "720"}, {"🚨": "noticias"})
    b = uuid.uuid4().hex
    corpo = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                     for k, v in campos.items())
    corpo += (f'--{b}\r\nContent-Disposition: form-data; name="video"; filename="video.mp4"\r\n'
              f'Content-Type: video/mp4\r\n\r\n').encode() + mp4 + f"\r\n--{b}--\r\n".encode()
    abrir(urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendVideo", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"}), 180, tentativas=2)


ULTIMO_MP4 = []


def postar_video(url, legenda, insistir=False, repetido=False):
    """Envia o proprio video; se o download falhar, vai a imagem do trailer com um botao para assistir.
    Com insistir=True nao manda a reserva: devolve False para tentar o video na proxima rodada."""
    mp4 = baixar_video(url)
    ULTIMO_MP4[:] = [mp4] if mp4 else []                 # para a copia no Drive (01.mp4 + capa.jpg)
    if mp4:
        try:
            enviar_mp4(mp4, legenda)
            print("enviado como video")
            return True
        except urllib.error.HTTPError as e:          # o Telegram recusou: usa o player
            print("telegram recusou o video:", e)
    if not marca.NOTICIA_DIRETA:                      # sem post direto: nada de reserva com imagem
        return "repetido" if not mp4 else True
    if insistir or NO_PC:
        return False
    if repetido:                     # sem o video, a imagem so repetiria o que o grupo ja viu
        print("video nao baixou e o assunto ja saiu; nao mando a imagem")
        return "repetido"
    botao = json.dumps({"inline_keyboard": [[{"text": "▶️ Assistir ao trailer", "url": url}]]})
    capa = url.rsplit("/", 1)[-1]
    for tamanho in ("maxresdefault", "hqdefault"):       # nem todo video tem a capa grande
        dados = marca.nos_campos({"chat_id": TELEGRAM_CHAT_ID, **marca.fio(TOPICO, TELEGRAM_CHAT_ID), "photo": f"https://i.ytimg.com/vi/{capa}/{tamanho}.jpg",
                                  "caption": legenda, "parse_mode": "HTML", "reply_markup": botao}, {"🚨": "noticias"})
        try:
            abrir(urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto",
                                         data=json.dumps(dados).encode(), headers={"Content-Type": "application/json"}), 60)
            return
        except urllib.error.HTTPError as e:
            if tamanho == "hqdefault":
                raise
            print("sem capa grande:", e)


def para_o_drive(titulo, legenda, fonte, confirmado, jpgs, link="", video=False, mp4=None):
    """Copia a noticia para o Drive (Lorivas/Notícias Fortnite); nunca atrapalha o Telegram."""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
        import entrega
        entrega.noticia(titulo, legenda, fonte, confirmado, jpgs, link, video,
                        extras=[("01.mp4", mp4)] if mp4 else [])
    except Exception as e:
        print("sem copia no Drive:", repr(e))


def capa_do_video(url):
    """Capa do trailer (JPEG) para a entrega do Drive; None se nao baixar."""
    try:
        capa = url.rsplit("/", 1)[-1].split("v=")[-1]
        for tamanho in ("maxresdefault", "hqdefault"):
            im = baixar(f"https://i.ytimg.com/vi/{capa}/{tamanho}.jpg")
            if im is not None and im.width > 400:
                buf = io.BytesIO()
                im.convert("RGB").save(buf, "JPEG", quality=92)
                return buf.getvalue()
    except Exception as e:
        print("sem capa do trailer:", repr(e))
    return None


def videos_oficiais(estado):
    canais = []
    for canal in (CANAL_BR, CANAL_GLOBAL):
        try:
            req = urllib.request.Request("https://www.youtube.com/feeds/videos.xml?channel_id=" + canal, headers=UA)
            canais.append(ler_canal(abrir(req, 60).decode("utf-8", errors="replace")))
        except Exception as e:
            print("nao consegui ler o canal", canal, e)
            return                              # sem os dois canais nao da para saber o que e repetido
    enviados = set(estado.get("videos", []))
    try:
        enviados |= set(json.load(open("estado/pc_estado.json")).get("videos", []))     # o que o PC ja mandou
    except Exception:
        pass
    agora = datetime.now(timezone.utc)
    escolhidos = escolher_videos(canais[0], canais[1], enviados, agora)
    if not NO_PC:                                        # da a vez ao PC antes de mandar o link
        escolhidos = [e for e in escolhidos if agora - e[0]["data"] >=
                      timedelta(minutes=ESPERA_PC_MIN + (ESPERA_BR_MIN if e[1] else 0))]
    for video, em_ingles, urls in escolhidos[:MAX_VIDEOS]:
        original = video["titulo"]
        if assuntos.ja_saiu(original, video=True):
            print("esse trailer ja saiu:", original)
            estado["videos"] = (estado.get("videos", []) + urls)[-100:]
            continue
        titulo, descricao = video["titulo"], video["descricao"]
        if em_ingles:
            titulo, ok = traduzir(titulo)
            descricao, ok2 = traduzir(resumo_video(descricao))
            if not (ok and ok2):
                tent = estado.setdefault("tentativas", {})
                tent[video["url"]] = tent.get(video["url"], 0) + 1
                if tent[video["url"]] < MAX_TENTATIVAS_TRADUCAO:
                    json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)
                    print("sem traducao, tento depois:", video["titulo"])
                    continue
                print("traducao indisponivel, enviando em ingles:", video["titulo"])
        else:
            descricao = resumo_video(descricao)
        falhas = estado.setdefault("downloads", {})
        try:
            insistir = falhas.get(video["url"], 0) < TENTATIVAS_DOWNLOAD - 1
            resultado = postar_video(video["url"], legenda_video(titulo, descricao), insistir,
                                     assuntos.ja_saiu(original))
            if resultado is False:
                falhas[video["url"]] = falhas.get(video["url"], 0) + 1
                json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)
                print("video nao baixou, tento na proxima rodada:", video["url"])
                continue
            falhas.pop(video["url"], None)
            if resultado != "repetido" and marca.NOTICIA_DIRETA:     # sem post direto nao anota: o coletor/Muse ainda precisam ver o assunto
                assuntos.anotar(estado, original, video=resultado is True)
        except Exception as e:
            print("nao consegui enviar o video:", video["url"], "|", e)
            continue
        estado["videos"] = (estado.get("videos", []) + urls)[-100:]
        json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)
        print("video oficial enviado:", video["titulo"])
        capa = capa_do_video(video["url"])
        para_o_drive(titulo, legenda_video(titulo, descricao), "Canal oficial do Fortnite no YouTube", True,
                     [capa] if capa else [], video["url"], True, ULTIMO_MP4[0] if ULTIMO_MP4 else None)
        ULTIMO_MP4.clear()


def ler_estado():
    try:
        return json.load(open(ESTADO))
    except Exception:
        return {}


def main():
    estado = ler_estado()
    logo = logo_pequena()
    total = 0
    videos_oficiais(estado)
    for fonte in FONTES:
        if total >= MAX_TOTAL:
            break
        try:
            req = urllib.request.Request(fonte["url"], headers=UA)
            itens = ler_feed(abrir(req, 60).decode("utf-8", errors="replace"), fonte)
        except Exception as e:
            print(f"nao consegui ler {fonte['nome']}:", e)
            continue
        novos = selecionar(itens, estado, fonte.get("horas"))
        limite_fonte = min(fonte.get("max", 3), MAX_TOTAL - total)
        if fonte is not FONTES[0] and len(novos) > limite_fonte:      # fontes extras: so as mais novas; o resto nao vira "atrasado"
            estado.setdefault("ignorados", []).extend(i["id"] for i in novos[:-limite_fonte])
            novos = novos[-limite_fonte:]
        else:
            novos = novos[:limite_fonte]
        for item in novos:
            if item.get("video") and item["video"] in estado.get("videos", []):   # o trailer oficial ja saiu
                estado.setdefault("ignorados", []).append(item["id"])
                continue
            if fonte.get("pagina"):
                try:
                    req = urllib.request.Request(item["link"], headers=UA)
                    item["partes"], item["imagens"] = da_pagina(abrir(req, 60).decode("utf-8", errors="replace"))
                    item["partes"] = sem_conselho(item["partes"])
                except Exception as e:
                    print("nao consegui abrir a materia, tento na proxima vez:", item["titulo"], "|", e)
                    continue
            pronto = montar(item, logo, estado)
            if pronto is None:
                continue
            jpgs, legenda = pronto
            try:
                enviar(jpgs, legenda)
            except Exception as e:
                print("nao consegui enviar esta noticia, tento na proxima vez:", item["titulo"], "|", e)
                continue
            estado.setdefault("ids", []).append(item["id"])
            estado["titulos"] = (estado.get("titulos", []) + [sorted(nomes_proprios(item["titulo"]))])[-80:]
            json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)       # salva a cada envio
            total += 1
            print(f"noticia enviada ({fonte['nome']}):", item["titulo"])
            para_o_drive(item["titulo"], legenda, fonte["nome"], False, jpgs, item.get("link", ""), bool(item.get("video")))
            video = item.get("video")
            if video and video not in estado.get("videos", []):          # o mesmo trailer nao sai duas vezes
                try:
                    enviar_video(video)
                    estado["videos"] = (estado.get("videos", []) + [video])[-100:]
                    json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)
                except Exception as e:
                    print("nao consegui enviar o video:", video, "|", e)
        json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)
    if not total:
        print("sem noticias novas")
    estado["tentativas"] = {k: v for k, v in estado.get("tentativas", {}).items() if k not in set(estado.get("ids", []))}
    estado["ids"] = estado.get("ids", [])[-400:]
    estado["ignorados"] = estado.get("ignorados", [])[-400:]
    json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
