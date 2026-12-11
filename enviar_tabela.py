import html, re, hashlib, io, json, os, sys, uuid, urllib.request
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
URL_NOTICIAS = "https://fortnite-api.com/v2/news?language=pt-BR"
URL_MAPA = "https://fortnite-api.com/v1/map?language=pt-BR"
ESTADO = "noticias_estado.json"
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


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode())["data"]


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
    g = Image.radial_gradient("L").resize((W, h), Image.BICUBIC)
    return ImageOps.colorize(g, (88, 50, 165), (24, 14, 48)).convert("RGBA")


def logo_pequena():
    try:
        lg = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")).convert("RGBA")
        return lg.resize((int(lg.width * 64 / lg.height), 64), Image.LANCZOS)
    except Exception:
        return None


def cartao_noticia(titulo, corpo, img, rotulo, logo):
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    ft, fc = fonte(True, 40), fonte(False, 27)
    lt = quebrar(tmp, titulo, ft, W - 2 * PAD)
    lc = quebrar(tmp, corpo, fc, W - 2 * PAD) if util(corpo) else []
    iw = W - 2 * PAD
    ih = int(iw * 9 / 16)
    H = 90 + ih + 24 + len(lt) * 50 +
