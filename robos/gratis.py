import io, json, os, re, sys, time, urllib.error, urllib.request, uuid
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageOps
import marca

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
TOPICO = "noticias"                  # sala do grupo (numero em topicos.json)
URL = "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=pt-BR&country=BR&allowCountries=BR"
ESTADO = "estado/gratis_estado.json"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept": "application/json, */*;q=0.8"}
IGNORAR_TITULO = ("mystery",)       # jogos "misteriosos" da liquidacao (o nome real so aparece no dia)
TZ_BR = timezone(timedelta(hours=-3))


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


def data_br(iso):
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TZ_BR)
    hora = f"{dt.hour}h" if dt.minute == 0 else f"{dt.hour}h{dt.minute:02d}"
    return dt.strftime("%d/%m") + " às " + hora


def ofertas_atuais(el, chave):
    """Ofertas (periodos de promocao) de promotions[chave]."""
    saida = []
    for bloco in ((el.get("promotions") or {}).get(chave) or []):
        saida += bloco.get("promotionalOffers") or []
    return saida


def oferta_gratis(el, chave):
    """Oferta que deixa o jogo a R$ 0: desconto de 100% (a Epic marca como discountPercentage 0)."""
    ofertas = ofertas_atuais(el, chave)
    for o in ofertas:
        if (o.get("discountSetting") or {}).get("discountPercentage") == 0:
            return o
    preco = (el.get("price") or {}).get("totalPrice") or {}
    if chave == "promotionalOffers" and ofertas and preco.get("discountPrice") == 0:
        return ofertas[0]
    return None


def link_do_jogo(el):
    for lista in (el.get("offerMappings"), (el.get("catalogNs") or {}).get("mappings")):
        for m in lista or []:
            if m.get("pageSlug"):
                return "https://store.epicgames.com/pt-BR/p/" + m["pageSlug"]
    slug = el.get("productSlug") or el.get("urlSlug")
    if slug and slug != "[]":
        return "https://store.epicgames.com/pt-BR/p/" + slug.split("/")[0]
    return "https://store.epicgames.com/pt-BR/free-games"


def imagem_url(el):
    imgs = {i.get("type"): i.get("url") for i in el.get("keyImages") or []}
    for t in ("OfferImageWide", "DieselStoreFrontWide", "VaultClosed", "Thumbnail", "OfferImageTall"):
        if imgs.get(t):
            return imgs[t]
    return next(iter(imgs.values()), None)


def jogos_gratis(dados):
    """Lista de dicts dos jogos gratis AGORA."""
    saida = []
    elementos = (((dados.get("data") or {}).get("Catalog") or {}).get("searchStore") or {}).get("elements") or []
    for el in elementos:
        titulo = (el.get("title") or "").strip()
        preco = (el.get("price") or {}).get("totalPrice") or {}
        ofertas = ofertas_atuais(el, "promotionalOffers")
        if ofertas and preco.get("discountPrice") == 0:
            print("  candidato:", titulo, "| original:", preco.get("originalPrice"), "| desconto%:",
                  [(o.get("discountSetting") or {}).get("discountPercentage") for o in ofertas])
        if not titulo or any(p in titulo.lower() for p in IGNORAR_TITULO):
            continue
        if preco.get("discountPrice") != 0:
            continue                                   # so jogos que estao a R$ 0 agora
        o = oferta_gratis(el, "promotionalOffers")
        if not o:
            continue
        original = (preco.get("fmtPrice") or {}).get("originalPrice") or ""
        if original in ("0", "R$ 0", "R$ 0,00"):
            original = ""
        saida.append({"id": f"{el.get('id')}|{o.get('endDate')}", "titulo": titulo,
                      "descricao": (el.get("description") or "").strip(), "fim": o.get("endDate"),
                      "preco": original, "link": link_do_jogo(el), "imagem": imagem_url(el)})
    return saida


def baixar(url):
    if os.environ.get("SEM_IMAGENS") or not url:
        return None
    try:
        req = urllib.request.Request(url, headers=UA)
        return Image.open(io.BytesIO(abrir(req, 60))).convert("RGB")
    except Exception as e:
        print("imagem indisponivel:", e)
        return None


def imagem_final(img):
    if img is None:
        return None
    img = ImageOps.contain(img, (1280, 1280))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def legenda(j):
    desc = re.sub(r"\s+", " ", j["descricao"])
    if desc.lower().strip(" .") == j["titulo"].lower().strip(" ."):     # a Epic as vezes repete o nome como descricao
        desc = ""
    if len(desc) > 220:
        desc = desc[:220].rsplit(" ", 1)[0] + "…"
    linhas = [f"🎁 <b>Jogo grátis na Epic Games Store</b>", "", f"🎮 <b>{esc(j['titulo'])}</b>"]
    if desc:
        linhas += ["", esc(desc)]
    linhas.append("")
    if j["preco"]:
        linhas.append(f"💸 De <s>{esc(j['preco'])}</s> por <b>R$ 0</b>")
    if j["fim"]:
        linhas.append(f"⏳ Grátis até <b>{data_br(j['fim'])}</b> (horário de Brasília)")
    linhas += ["", "👇 Resgate na sua biblioteca antes que acabe!", "", "💜 Lorivas Fortnite BR"]
    return "\n".join(linhas)


def esc(t):
    return (t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def tg(metodo, campos, arquivos=()):
    campos = marca.nos_campos(campos)
    b = uuid.uuid4().hex
    corpo = b""
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for nome, dados in arquivos:
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="{nome}"; filename="{nome}.jpg"\r\n'
                  f'Content-Type: image/jpeg\r\n\r\n').encode() + dados + b"\r\n"
    corpo += f"--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{metodo}", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return json.loads(abrir(req, 60).decode())


def enviar(j, jpg):
    botao = json.dumps({"inline_keyboard": [[{"text": "🎁 Resgatar na Epic", "url": j["link"]}]]})
    campos = {"chat_id": TELEGRAM_CHAT_ID, **marca.fio(TOPICO, TELEGRAM_CHAT_ID), "parse_mode": "HTML", "reply_markup": botao}
    if jpg:
        campos["caption"] = legenda(j)[:1024]
        tg("sendPhoto", campos, [("photo", jpg)])
    else:
        campos["text"] = legenda(j)[:4000]
        tg("sendMessage", campos)
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
        import entrega
        entrega.jogo_gratis(j["titulo"], re.sub(r"\s+", " ", j["descricao"]), data_br(j["fim"]) if j["fim"] else "",
                            j["link"], jpg)
    except Exception as e:
        print("sem copia no Drive:", repr(e))


def ler_estado():
    try:
        return json.load(open(ESTADO))
    except Exception:
        return {}


def main():
    estado = ler_estado()
    req = urllib.request.Request(URL, headers=UA)
    jogos = jogos_gratis(json.loads(abrir(req, 60).decode("utf-8", "replace")))
    novos = [j for j in jogos if j["id"] not in estado.get("ids", [])]
    print(len(jogos), "jogos gratis agora;", len(novos), "novos")
    for j in novos:
        try:
            enviar(j, imagem_final(baixar(j["imagem"])))
        except Exception as e:
            print("nao consegui enviar, tento na proxima vez:", j["titulo"], "|", e)
            continue
        estado.setdefault("ids", []).append(j["id"])
        estado["ids"] = estado["ids"][-100:]
        json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)
        print("enviado:", j["titulo"])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "teste":
        os.environ["SEM_IMAGENS"] = "1"
        for j in jogos_gratis(json.load(open(sys.argv[2]))):
            print(legenda(j)); print(j["link"], "|", j["imagem"]); print("-----")
    else:
        main()
