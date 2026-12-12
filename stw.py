"""Salve o Mundo: aviso da Hora do Poder e noticias (atualizacoes, eventos e recompensas).

Uso normal:   python stw.py
Previa local: python stw.py previa <pasta>   (nao envia nada e nao grava estado)
"""
import html, io, json, os, re, sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from PIL import Image, ImageDraw, ImageFont

import fortnews as fn

URL_AGENDA = "https://fortnitedb.com/"
URL_FEED = "https://www.theclick.gg/category/games/fortnite-save-the-world/feed/"
ESTADO = "stw_estado.json"
PASTA = os.path.dirname(os.path.abspath(__file__))
BRT = timezone(timedelta(hours=-3))
AVISAR_ANTES = 60        # minutos antes do inicio em que o aviso ja pode sair
AVISAR_DEPOIS = 30       # se o robo atrasar, ainda avisa ate tantos minutos depois do inicio
HORAS_NOTICIA = 72       # noticias mais velhas que isso sao ignoradas
NOTICIAS_POR_DIA = 2
# So entra noticia com uma destas palavras no titulo...
QUERO = ("patch notes", "update", "hotfix", "event", "reward", "season", "ventures", "twitch drops", "free")
# ...e nenhuma destas (guias).
NAO_QUERO = ("how to", "where to", "how do", "guide", "best ", "why ")
CLASSES = {"outlanders": "FORASTEIROS", "ninjas": "NINJAS", "soldiers": "SOLDADOS", "constructors": "CONSTRUTORES"}

ROXO1, ROXO2 = (88, 50, 165), (24, 14, 48)
AMARELO, BRANCO, AZUL = (255, 200, 40), (255, 255, 255), (70, 150, 255)


def baixar_texto(url):
    req = fn.urllib.request.Request(url, headers=fn.UA)
    return fn.abrir(req, 60).decode("utf-8", errors="replace")


# ---------- imagem ----------
def anton(tam):
    return ImageFont.truetype(os.path.join(PASTA, "Anton-Regular.ttf"), tam)


def _centro(d, y, texto, tam, cor, largura=1080):
    f = anton(tam)
    while d.textlength(texto, font=f) > largura - 80 and tam > 30:
        tam -= 4
        f = anton(tam)
    d.text((largura / 2, y), texto, font=f, fill=cor, anchor="ma")


def banner(linhas, arte=None):
    """Banner 1080x1080. `linhas` = lista de (texto, tamanho, cor)."""
    im = fn.fundo(1080).resize((1080, 1080))
    d = ImageDraw.Draw(im)
    y = 60
    logo = fn.logo_pequena()
    if logo:
        im.alpha_composite(logo, ((1080 - logo.width) // 2, 36))
        y = 130
    _centro(d, y, "SALVE O MUNDO", 52, BRANCO)
    y += 90
    if arte is not None:
        arte = arte.copy()
        arte.thumbnail((380, 380), Image.LANCZOS)
        im.alpha_composite(arte, ((1080 - arte.width) // 2, y))
        y += arte.height + 20
    else:
        y += 130
    for texto, tam, cor in linhas:
        _centro(d, y, texto, tam, cor)
        y += int(tam * 1.35)
    _centro(d, 1000, "CÓDIGO DE CRIADOR: LORIVAS", 40, AMARELO)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=92)
    return buf.getvalue()


# ---------- Hora do Poder ----------
def ler_agenda(pagina):
    m = re.search(r"data-schedule='(.*?)'", pagina, re.S)
    if not m:
        raise RuntimeError("agenda da Hora do Poder nao encontrada na pagina")
    agenda = []
    for e in json.loads(html.unescape(m.group(1))):
        info = e.get("info") or {}
        agenda.append({"classe": e.get("hero", ""),
                       "inicio": datetime.fromisoformat(e["start_time_iso"]).astimezone(BRT),
                       "fim": datetime.fromisoformat(e["end_time_iso"]).astimezone(BRT),
                       "bonus": info.get("benefit", ""), "penalidade": info.get("drawback", ""),
                       "premio": info.get("reward", ""), "icone": info.get("icon")})
    return agenda


def montar_poder(ev):
    classe = CLASSES.get(ev["classe"].lower(), ev["classe"].upper())
    dia = ev["inicio"].strftime("%d/%m")
    horas = f"{ev['inicio']:%Hh%M} às {ev['fim']:%Hh%M}".replace("h00", "h")
    jpg = banner([("HORA DO PODER", 130, AMARELO), (f"{dia}  •  {horas}", 70, BRANCO),
                  (f"CLASSE: {classe}", 56, AZUL)], fn.baixar(ev["icone"]))
    blocos = [f"⚡ <b>HORA DO PODER NO SALVE O MUNDO</b>",
              f"📅 {dia}, das {horas} (horário de Brasília)\n🦸 Classe em destaque: <b>{classe.title()}</b>"]
    detalhes = []
    for emoji, chave in (("✅", "bonus"), ("⚠️", "penalidade"), ("🎁", "premio")):
        texto, ok = fn.traduzir(ev[chave])
        if ok and texto:
            detalhes.append(f"{emoji} {html.escape(texto)}")
    if detalhes:
        blocos.append("\n".join(detalhes))
    blocos.append("💜 Use o código <b>lorivas</b>")
    return jpg, "\n\n".join(blocos)


def poder_para_avisar(agenda, agora, avisados):
    return [e for e in agenda
            if e["inicio"].isoformat() not in avisados
            and timedelta(minutes=-AVISAR_DEPOIS) <= e["inicio"] - agora <= timedelta(minutes=AVISAR_ANTES)]


# ---------- noticias ----------
def interessa(titulo):
    t = titulo.lower()
    return any(p in t for p in QUERO) and not any(p in t for p in NAO_QUERO)


def ler_noticias(xml_texto, agora):
    itens = []
    for it in ET.fromstring(xml_texto).iter("item"):
        titulo = html.unescape((it.findtext("title") or "").strip())
        link = (it.findtext("link") or "").strip()
        try:
            data = parsedate_to_datetime(it.findtext("pubDate"))
        except Exception:
            continue
        if interessa(titulo) and agora - data <= timedelta(hours=HORAS_NOTICIA):
            itens.append({"id": it.findtext("guid") or link, "titulo": titulo, "link": link, "data": data})
    return sorted(itens, key=lambda x: x["data"])


def montar_noticia(item):
    """Titulo, duas frases traduzidas, link e credito. None se a traducao falhar (tenta depois)."""
    pagina = baixar_texto(item["link"])
    artigo = re.search(r"<article.*?</article>", pagina, re.S)
    partes = [p for p in fn.partes_texto(artigo.group(0) if artigo else pagina) if not p.startswith("• ")][:2]
    original = re.sub(r"^fortnite\s+|\s+explained$", "", item["titulo"], flags=re.I)
    titulo, ok = fn.traduzir(original)
    blocos = []
    for p in partes:
        frase = re.split(r"(?<=[.!?])\s+", p)[0]
        texto, o = fn.traduzir(frase[:300])
        ok = ok and o
        blocos.append(f"🔹 {html.escape(texto)}")
    if not ok:
        return None
    titulo = re.sub(r"^(fortnite )?(salve o mundo )?[:–—-]*\s*", "", titulo, flags=re.I) or titulo
    capa = re.search(r'<meta property="og:image" content="([^"]+)"', pagina)
    img = fn.baixar(html.unescape(capa.group(1))) if capa else None
    if img is not None:
        jpg = fn.foto_limpa(img, None)
    else:
        jpg = banner([("NOVIDADES", 130, AMARELO), (item["data"].astimezone(BRT).strftime("%d/%m"), 70, BRANCO)])
    legenda = (f"⛈️ <b>SALVE O MUNDO | {html.escape(titulo.upper())}</b>\n\n" + "\n\n".join(blocos)
               + f"\n\n🔗 <a href=\"{html.escape(item['link'])}\">Matéria completa</a> (TheClick)"
               + "\n💜 Use o código <b>lorivas</b>")
    return jpg, legenda


# ---------- principal ----------
def ler_estado():
    try:
        return json.load(open(ESTADO, encoding="utf-8"))
    except Exception:
        return {}


def gravar(estado):
    json.dump(estado, open(ESTADO, "w", encoding="utf-8"), ensure_ascii=False)


def main():
    estado = ler_estado()
    agora = datetime.now(BRT)

    try:
        for ev in poder_para_avisar(ler_agenda(baixar_texto(URL_AGENDA)), agora, estado.get("poder", [])):
            jpg, legenda = montar_poder(ev)
            fn.enviar([jpg], legenda)
            estado["poder"] = (estado.get("poder", []) + [ev["inicio"].isoformat()])[-20:]
            gravar(estado)
            print("Hora do Poder avisada:", ev["inicio"])
    except Exception as e:
        print("erro na Hora do Poder:", e)

    try:
        hoje = agora.strftime("%Y-%m-%d")
        if estado.get("dia") != hoje:
            estado["dia"], estado["no_dia"] = hoje, 0
        for item in ler_noticias(baixar_texto(URL_FEED), agora):
            if estado["no_dia"] >= NOTICIAS_POR_DIA:
                break
            if item["id"] in estado.get("ids", []):
                continue
            pronto = montar_noticia(item)
            if pronto is None:
                continue
            fn.enviar([pronto[0]], pronto[1])
            estado["ids"] = (estado.get("ids", []) + [item["id"]])[-200:]
            estado["no_dia"] += 1
            gravar(estado)
            print("noticia do Salve o Mundo enviada:", item["titulo"])
            break                                # uma por execucao
    except Exception as e:
        print("erro nas noticias do Salve o Mundo:", e)


def previa(pasta):
    os.makedirs(pasta, exist_ok=True)
    agora = datetime.now(BRT)
    proximos = [e for e in ler_agenda(baixar_texto(URL_AGENDA)) if e["inicio"] > agora]
    noticias = ler_noticias(baixar_texto(URL_FEED), agora)
    print("sessoes futuras:", len(proximos), "| noticias que passam no filtro:", [n["titulo"] for n in noticias])
    prontos = []
    if proximos:
        prontos.append(("hora_do_poder", montar_poder(proximos[0])))
    patch = [n for n in noticias if "patch notes" in n["titulo"].lower()] or noticias
    if patch:
        prontos.append(("noticia", montar_noticia(patch[-1])))
    for nome, pronto in prontos:
        if pronto is None:
            print(nome, ": traducao falhou")
            continue
        open(os.path.join(pasta, nome + ".jpg"), "wb").write(pronto[0])
        print(f"===== {nome}\n{pronto[1]}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "previa":
        previa(sys.argv[2] if len(sys.argv) > 2 else "previa_stw")
    else:
        main()
