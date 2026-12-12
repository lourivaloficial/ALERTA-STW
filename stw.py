"""Salve o Mundo: Hora do Poder, Lhama gratis, loja semanal e noticias (atualizacoes, eventos e recompensas).

Uso normal:   python stw.py
Previa local: python stw.py previa <pasta>   (nao envia nada e nao grava estado)
"""
import html, io, json, os, re, sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from PIL import Image, ImageDraw, ImageFont, ImageOps

import fortnews as fn

URL_AGENDA = "https://fortnitedb.com/"
URL_FEED = "https://www.theclick.gg/category/games/fortnite-save-the-world/feed/"
URL_LOJA = "https://fortnitedb.com/save-the-world-store"
ESTADO = "stw_estado.json"
SEM_FOTO = "https://b2.fortnitedb.com/file/peepoT/T-Icon-Schematic-CARD.png"  # quando o site nao tem a imagem
PASTA = os.path.dirname(os.path.abspath(__file__))
BRT = timezone(timedelta(hours=-3))
AVISAR_ANTES = 60        # minutos antes do inicio em que o aviso ja pode sair
AVISAR_DEPOIS = 30       # se o robo atrasar, ainda avisa ate tantos minutos depois do inicio
HORAS_NOTICIA = 72       # noticias mais velhas que isso sao ignoradas
NOTICIAS_POR_DIA = 2
# Loja do evento (herois e armas): o site nao informa quando acaba. Se souber (o jogo mostra),
# escreva aqui como "30/12/2026". Vazio = o post so diz desde quando esta na loja.
EVENTO_ATE = ""
VEZES_EVENTO = 3         # quantas vezes o mesmo quadro sai, no maximo
DIAS_ENTRE = 6           # dias entre uma repeticao e outra
# So entra noticia com uma destas palavras no titulo...
QUERO = ("patch notes", "update", "hotfix", "event", "reward", "season", "ventures", "twitch drops", "free")
# ...e nenhuma destas (guias).
NAO_QUERO = ("how to", "where to", "how do", "guide", "best ", "why ")
CLASSES = {"outlanders": "FORASTEIROS", "ninjas": "NINJAS", "soldiers": "SOLDADOS", "constructors": "CONSTRUTORES"}

ROXO1, ROXO2 = (88, 50, 165), (24, 14, 48)
AMARELO, BRANCO, AZUL = (255, 200, 40), (255, 255, 255), (70, 150, 255)
CONTORNO = (36, 22, 90)


def baixar_texto(url):
    req = fn.urllib.request.Request(url, headers=fn.UA)
    return fn.abrir(req, 60).decode("utf-8", errors="replace")


# ---------- imagem ----------
def anton(tam):
    return ImageFont.truetype(os.path.join(PASTA, "Anton-Regular.ttf"), tam)


def _centro(im, y, texto, tam, cor, inicio=0):
    """Titulo inclinado, com contorno e sombra, centralizado entre `inicio` e a borda direita."""
    d = ImageDraw.Draw(im)
    f = anton(tam)
    while d.textlength(texto, font=f) > 1080 - inicio - 80 and tam > 30:
        tam -= 4
        f = anton(tam)
    borda, sombra = max(3, round(tam * 0.06)), max(3, round(tam * 0.07))
    alto = int(tam * 1.6) + 2 * borda + sombra
    camada = Image.new("RGBA", (im.width, alto))
    c = ImageDraw.Draw(camada)
    x = (inicio + im.width) / 2
    for desce, enche in ((sombra, CONTORNO), (0, cor)):
        c.text((x, borda + desce), texto, font=f, fill=enche, anchor="ma", stroke_width=borda, stroke_fill=CONTORNO)
    inclina = 0.18
    camada = camada.transform(camada.size, Image.AFFINE, (1, inclina, -inclina * alto / 2, 0, 1, 0), Image.BICUBIC)
    im.alpha_composite(camada, (0, max(0, y - borda)))


def por_logo(im, altura=250):
    """Logo grande no canto de cima; devolve onde o texto ao lado pode comecar."""
    try:
        lg = Image.open(os.path.join(PASTA, "logo.png")).convert("RGBA")
    except Exception:
        return 0
    lg = lg.resize((int(lg.width * altura / lg.height), altura), Image.LANCZOS)
    im.alpha_composite(lg, (24, 20))
    return 24 + lg.width


def banner(linhas, arte=None):
    """Banner 1080x1080. `linhas` = lista de (texto, tamanho, cor)."""
    im = fn.fundo(1080).resize((1080, 1080))
    x = por_logo(im)
    d = ImageDraw.Draw(im)
    _centro(im, 95, "SALVE O MUNDO", 100, BRANCO, x)
    y = 280
    if arte is not None:
        arte = arte.copy()
        arte.thumbnail((320, 320), Image.LANCZOS)
        im.alpha_composite(arte, ((1080 - arte.width) // 2, y))
        y += arte.height + 20
    else:
        y += 130
    for texto, tam, cor in linhas:
        _centro(im, y, texto, tam, cor)
        y += int(tam * 1.35)
    _centro(im, 1000, "CÓDIGO DE CRIADOR: LORIVAS", 40, AMARELO)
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


# ---------- Lhama gratis ----------
def ler_lhamas(pagina, agora):
    """Janelas (inicio, fim) das Lhamas gratis de hoje (o site informa em UTC)."""
    i = pagina.find("First Appearance")
    if i < 0:
        return []
    tabela = pagina[i:pagina.find("</table>", i)]
    hoje = agora.astimezone(timezone.utc).date()
    janelas = []
    for linha in re.findall(r"<tr>(.*?)</tr>", tabela, re.S):
        horas = re.findall(r"(\d\d):(\d\d):\d\d UTC", linha)
        if len(horas) < 2:
            continue
        a, b = (datetime(hoje.year, hoje.month, hoje.day, int(h), int(m), tzinfo=timezone.utc) for h, m in horas[:2])
        if b <= a:
            b += timedelta(days=1)
        janelas.append((a.astimezone(BRT), b.astimezone(BRT)))
    return janelas


def montar_lhama(inicio, fim):
    ate = f"{fim:%Hh%M}".replace("h00", "h")
    jpg = banner([("LHAMA GRÁTIS", 130, AMARELO), (f"PEGUE ATÉ {ate}", 80, BRANCO),
                  (f"{inicio:%d/%m}", 56, AZUL)])
    legenda = (f"🦙 <b>LHAMA GRÁTIS NO SALVE O MUNDO</b>\n\n⏰ {inicio:%d/%m}: pegue até {ate} (horário de Brasília)"
               "\n👉 Entre no jogo e abra a loja de Lhamas\n\n💜 Use o código <b>lorivas</b>")
    return jpg, legenda


# ---------- loja semanal ----------
# Nomes traduzidos; o que nao estiver aqui sai como no site. Edite a vontade.
NOMES = (("Pure Drop of Rain", "Pura Gota de Chuva"), ("Lightning in a Bottle", "Relâmpago Engarrafado"),
         ("Eye of the Storm", "Olho da Tempestade"), ("Storm Shard", "Fragmento da Tempestade"),
         ("Uncommon PERK-UP!", "PERK-UP! Incomum"), ("Rare PERK-UP!", "PERK-UP! Raro"),
         ("Epic PERK-UP!", "PERK-UP! Épico"), ("Legendary PERK-UP!", "PERK-UP! Lendário"),
         ("Rare Flux", "Fluxo Raro"), ("Epic Flux", "Fluxo Épico"), ("Legendary Flux", "Fluxo Lendário"),
         ("Melee Defender", "Defensor Corpo a Corpo"), ("Survivor", "Sobrevivente"))
CORES = {"uncommon": (80, 160, 50), "rare": (40, 120, 215), "epic": (140, 70, 200),
         "legendary": (210, 110, 30), "mythic": (200, 160, 30)}


def nome_pt(nome):
    for en, pt in NOMES:
        if nome.endswith(en):
            return nome[:-len(en)] + pt
    return nome


def ler_loja(pagina, secao="Weekly Shop"):
    m = re.search(r'new_block_header[^>]*>\s*' + secao + r'\s*</div>', pagina)
    if not m:
        raise RuntimeError(f"secao {secao} nao encontrada")
    fim = pagina.find("new_block_header", m.end())
    trecho = pagina[m.end():fim if fim > 0 else len(pagina)]
    itens = []
    for bloco in trecho.split('class="item-wrapper"')[1:]:
        nome = re.search(r'item-overlay--name[^>]*>(.*?)</div>', bloco, re.S)
        preco = re.search(r'item--bottom.*?<img[^>]*>\s*([\d,.]+)', bloco, re.S)
        if not (nome and preco):
            continue
        qtd = re.search(r'item-overlay--left[^>]*>\s*(\d+) left', bloco)
        icone = re.search(r'item--image">\s*<img src="([^"]+)"', bloco)
        raridade = re.search(r'data-rarity="(\w+)"', bloco)
        itens.append({"nome": html.unescape(nome.group(1).strip()), "preco": int(re.sub(r"\D", "", preco.group(1))),
                      "qtd": int(qtd.group(1)) if qtd else 0, "icone": icone.group(1) if icone else None,
                      "raridade": raridade.group(1) if raridade else ""})
    if not itens:
        raise RuntimeError(f"nenhum item na secao {secao}")
    return itens


def assinatura(itens):
    """Muda quando a loja troca (a quantidade restante nao conta)."""
    return "|".join(sorted(f"{i['nome']}:{i['preco']}" for i in itens))


def cartao_item(it, larg, alt):
    """Um quadro da grade: brilho na cor da raridade, item grande, nome e preco em faixa amarela."""
    cor = CORES.get(it["raridade"], (110, 110, 140))
    brilho = Image.radial_gradient("L").resize((larg * 2, larg * 2), Image.BICUBIC)
    brilho = brilho.crop((larg // 2, larg - 105, larg // 2 + larg, larg - 105 + alt))
    claro = tuple(min(255, int(c * 1.15) + 25) for c in cor)
    escuro = tuple(int(c * 0.25) for c in cor)
    q = ImageOps.colorize(brilho, claro, escuro).convert("RGBA")
    arte = fn.baixar(it["icone"]) or fn.baixar(SEM_FOTO)
    if arte is not None:
        arte = arte.crop(arte.getbbox())                       # tira a sobra transparente
        arte = ImageOps.contain(arte, (larg - 16, 200), Image.LANCZOS)
        q.alpha_composite(arte, ((larg - arte.width) // 2, 8 + (200 - arte.height) // 2))
    faixa = Image.new("RGBA", (larg, alt))
    f = ImageDraw.Draw(faixa)
    f.rectangle([0, 208, larg, 287], fill=(20, 12, 44, 215))
    f.rectangle([0, 287, larg, alt], fill=AMARELO)
    q.alpha_composite(faixa)
    d = ImageDraw.Draw(q)
    centro, tam = larg / 2, 34
    nome = nome_pt(it["nome"]).upper()
    while True:                                                # maior letra que cabe em 2 linhas
        linhas = fn.quebrar(d, nome, anton(tam), larg - 18)
        if tam <= 22 or (len(linhas) <= 2 and all(d.textlength(l, font=anton(tam)) <= larg - 18 for l in linhas)):
            break
        tam -= 2
    passo = int(tam * 1.15)
    y = 247 - passo * (len(linhas[:2]) - 1) / 2
    for k, l in enumerate(linhas[:2]):
        d.text((centro, y + k * passo), l, font=anton(tam), fill=BRANCO, anchor="mm")
    d.text((centro, (287 + alt) / 2), f"{it['preco']} OURO", font=anton(40), fill=CONTORNO, anchor="mm")
    selo = it.get("classe") or (f"LIMITE {it['qtd']}" if it["qtd"] > 1 else "")
    if selo:
        w = d.textlength(selo, font=anton(22))
        d.rounded_rectangle([larg - w - 22, 8, larg - 8, 42], 10, fill=(20, 12, 44))
        d.text((larg - 15, 25), selo, font=anton(22), fill=BRANCO, anchor="rm")
    mascara = Image.new("L", (larg, alt), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, larg - 1, alt - 1], 20, fill=255)
    q.putalpha(mascara)
    ImageDraw.Draw(q).rounded_rectangle([0, 0, larg - 1, alt - 1], 20, outline=claro, width=5)
    return q


def imagem_loja(itens, dia, titulo="LOJA SEMANAL"):
    colunas, larg, alt, vao, topo = 4, 257, 345, 10, 290
    linhas = (len(itens) + colunas - 1) // colunas
    H = topo + linhas * (alt + vao) + 100
    im = fn.fundo(H).resize((1080, H))
    x = por_logo(im)
    _centro(im, 55, titulo, 120, AMARELO, x)
    _centro(im, 195, f"SALVE O MUNDO  •  {dia}", 46, BRANCO, x)
    for n, it in enumerate(itens):
        linha = n // colunas
        na_linha = min(colunas, len(itens) - linha * colunas)    # ultima linha fica centralizada
        esquerda = (1080 - na_linha * larg - (na_linha - 1) * vao) // 2
        im.alpha_composite(cartao_item(it, larg, alt),
                           (esquerda + (n % colunas) * (larg + vao), topo + linha * (alt + vao)))
    _centro(im, H - 75, "CÓDIGO DE CRIADOR: LORIVAS", 40, AMARELO)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=92)
    return buf.getvalue()


def montar_loja(itens, dia):
    linhas = [f"▪️ {html.escape(nome_pt(i['nome']))}: <b>{i['preco']}</b>" for i in itens]
    legenda = ("🛒 <b>LOJA SEMANAL DO SALVE O MUNDO</b>\n\nPreços em ouro:\n" + "\n".join(linhas)
               + "\n\n💜 Use o código <b>lorivas</b>")
    while len(legenda) > 1000 and linhas:
        linhas.pop()
        legenda = ("🛒 <b>LOJA SEMANAL DO SALVE O MUNDO</b>\n\nPreços em ouro:\n" + "\n".join(linhas)
                   + "\n…e mais na imagem\n\n💜 Use o código <b>lorivas</b>")
    return imagem_loja(itens, dia), legenda


# ---------- herois da loja do evento ----------
CLASSE_ICONE = {"T-Soldier-HID": "SOLDADO", "T-Constructor-HID": "CONSTRUTOR",
                "T-Ninja-HID": "NINJA", "T-Outlander-HID": "FORASTEIRO"}


# Herois cujo icone nao segue o padrao de nome.
HEROIS_AVULSOS = {"Snowstrike": "HERÓI"}


def so_herois(itens):
    """Separa os herois pelo nome do icone; os mais caros primeiro."""
    herois = []
    for it in itens:
        arquivo = (it["icone"] or "").rsplit("/", 1)[-1]
        classe = next((c for p, c in CLASSE_ICONE.items() if arquivo.startswith(p)), None) or HEROIS_AVULSOS.get(it["nome"])
        if classe:
            herois.append(dict(it, classe=classe, qtd=0))
    return sorted(herois, key=lambda i: -i["preco"])


def montar_herois(herois, dia):
    linhas = [f"▪️ {html.escape(h['nome'])} ({h['classe'].title()}): <b>{h['preco']}</b>" for h in herois]
    cabeca = "🦸 <b>HERÓIS NA LOJA DO SALVE O MUNDO</b>\n\nPreços em ouro:\n"
    rodape = "\n\n💜 Use o código <b>lorivas</b>"
    legenda = cabeca + "\n".join(linhas) + rodape
    while len(legenda) > 880 and linhas:
        linhas.pop()
        legenda = cabeca + "\n".join(linhas) + "\n…e mais na imagem" + rodape
    return imagem_loja(herois, dia, "HERÓIS NA LOJA"), legenda


# ---------- armas da loja do evento ----------
NAO_E_ARMA = ("missing", "Hero Supercharger", "Armory Slot", "Survivor")


def so_armas(itens):
    """Armas, armadilhas e esquemas: o que sobra da loja do evento sem os herois."""
    herois = {h["nome"] for h in so_herois(itens)}
    armas = []
    for it in itens:
        if it["nome"] in herois or it["nome"] in NAO_E_ARMA:
            continue
        tipo = ("ESQUEMA" if "Schematic" in it["nome"] else
                "ARMADILHA" if "Trap" in (it["icone"] or "") else "ARMA")
        nome = it["nome"].replace("Rare Schematic", "Esquema Raro").replace("Epic Schematic", "Esquema Épico")
        armas.append(dict(it, nome=nome, classe=tipo, qtd=0))
    return sorted(armas, key=lambda i: -i["preco"])


def montar_armas(armas, dia):
    linhas = [f"▪️ {html.escape(a['nome'])}: <b>{a['preco']}</b>" for a in armas]
    cabeca = "🔫 <b>ARMAS NA LOJA DO SALVE O MUNDO</b>\n\nPreços em ouro:\n"
    rodape = "\n\n💜 Use o código <b>lorivas</b>"
    legenda = cabeca + "\n".join(linhas) + rodape
    while len(legenda) > 880 and linhas:
        linhas.pop()
        legenda = cabeca + "\n".join(linhas) + "\n…e mais na imagem" + rodape
    return imagem_loja(armas, dia, "ARMAS NA LOJA"), legenda


# ---------- repeticao da loja do evento ----------
def fim_do_evento():
    return datetime.strptime(EVENTO_ATE, "%d/%m/%Y").date() if EVENTO_ATE else None


def hora_de_postar(reg, sig, agora):
    """1o envio quando muda; depois um lembrete apos DIAS_ENTRE; o ultimo perto do fim (se a data for conhecida)."""
    fim = fim_do_evento()
    if fim and agora.date() > fim:
        return False
    if reg.get("sig") != sig:
        return True
    if reg["vezes"] >= VEZES_EVENTO or not 12 <= agora.hour < 21:     # lembrete so em horario bom
        return False
    dias = (agora.date() - datetime.fromisoformat(reg["ultima"]).date()).days
    if fim and reg["vezes"] == VEZES_EVENTO - 1:
        return dias >= 1 and (fim - agora.date()).days <= 2
    return dias >= DIAS_ENTRE


def nota_prazo(pagina):
    """Frase sobre o prazo, so com o que se sabe de verdade."""
    if EVENTO_ATE:
        return f"⏳ Fica na loja até {EVENTO_ATE[:5]}"
    m = re.search(r"Event Store Since.*?(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", pagina, re.S)
    if not m:
        return "⏳ Fica na loja durante o evento"
    desde = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).astimezone(BRT)
    return f"⏳ Na loja desde {desde:%d/%m} e fica durante o evento"


def com_prazo(legenda, pagina, vezes):
    extra = nota_prazo(pagina) + ("\n🔁 Lembrete: ainda dá para pegar" if vezes else "")
    return legenda.replace("Preços em ouro:", extra + "\n\nPreços em ouro:", 1)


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
        loja = baixar_texto(URL_LOJA)
    except Exception as e:
        print("erro ao abrir a loja do Salve o Mundo:", e)
        loja = ""

    try:
        for inicio, fim in ler_lhamas(loja, agora):
            chave = inicio.isoformat()
            if inicio <= agora < fim - timedelta(minutes=5) and chave not in estado.get("lhamas", []):
                jpg, legenda = montar_lhama(inicio, fim)
                fn.enviar([jpg], legenda)
                estado["lhamas"] = (estado.get("lhamas", []) + [chave])[-20:]
                gravar(estado)
                print("Lhama gratis avisada:", chave)
    except Exception as e:
        print("erro na Lhama gratis:", e)

    try:
        if loja:
            itens = ler_loja(loja)
            if assinatura(itens) != estado.get("loja"):
                jpg, legenda = montar_loja(itens, agora.strftime("%d/%m"))
                fn.enviar([jpg], legenda)
                estado["loja"] = assinatura(itens)
                gravar(estado)
                print("loja semanal enviada")
    except Exception as e:
        print("erro na loja semanal:", e)

    for chave, separar, montar in (("herois", so_herois, montar_herois), ("armas", so_armas, montar_armas)):
        try:
            if not loja:
                break
            itens = separar(ler_loja(loja, "Event Shop"))
            sig = assinatura(itens)
            reg = estado.get(chave) or {}
            if not itens or not hora_de_postar(reg, sig, agora):
                continue
            vezes = reg["vezes"] if reg.get("sig") == sig else 0
            jpg, legenda = montar(itens, agora.strftime("%d/%m"))
            fn.enviar([jpg], com_prazo(legenda, loja, vezes))
            estado[chave] = {"sig": sig, "vezes": vezes + 1, "ultima": agora.isoformat()}
            gravar(estado)
            print(f"{chave} da loja enviados ({vezes + 1}a vez)")
        except Exception as e:
            print(f"erro nos {chave} da loja:", e)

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
    loja = baixar_texto(URL_LOJA)
    janelas = ler_lhamas(loja, agora)
    print("lhamas gratis hoje:", [f"{a:%H:%M}-{b:%H:%M}" for a, b in janelas])
    if janelas:
        prontos.append(("lhama", montar_lhama(*janelas[-1])))
    prontos.append(("loja_semanal", montar_loja(ler_loja(loja), agora.strftime("%d/%m"))))
    if proximos:
        prontos.append(("hora_do_poder", montar_poder(proximos[0])))
    patch = [n for n in noticias if "patch notes" in n["titulo"].lower()] or noticias
    if patch:
        prontos.append(("noticia", montar_noticia(patch[-1])))
    jpg, legenda = montar_herois(so_herois(ler_loja(loja, "Event Shop")), agora.strftime("%d/%m"))
    prontos.append(("herois", (jpg, com_prazo(legenda, loja, 0))))
    prontos.append(("armas", montar_armas(so_armas(ler_loja(loja, "Event Shop")), agora.strftime("%d/%m"))))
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
