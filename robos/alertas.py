import html, urllib.error, io, json, math, os, re, sys, time, uuid, urllib.request
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps
import epic
import marca

ESTADO_EPIC = "estado/ultimo_epic.txt"
# Emoji animado de V-Bucks (so aparece se o dono do bot tiver Telegram Premium); o 💰 e o reserva
MOEDA = '<tg-emoji emoji-id="5359530877967670669">💰</tg-emoji>'
DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN", "")
DISCORD_CHANNEL_ID = os.environ.get("DISCORD_CHANNEL_ID", "")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
ESTADO = "estado/ultimo_id.txt"
UA = {"User-Agent": "DiscordBot (alertas-stw, 1.0)"}

MISSOES = {
    "Evacuate the Shelter": "Evacue o Abrigo", "Hunt the Titan": "Cace o Titã",
    "Repair the Shelter": "Repare o Abrigo", "Refuel the Homebase": "Reabasteça a Base Inicial",
    "Fight Category 1 Storm": "Enfrente a Tempestade 1", "Fight Category 2 Storm": "Enfrente a Tempestade 2",
    "Fight Category 3 Storm": "Enfrente a Tempestade 3", "Fight Category 4 Storm": "Enfrente a Tempestade 4",
    "Retrieve the Data": "Recupere os Dados", "Ride The Lightning": "Domine o Relâmpago",
    "Rescue the Survivors": "Resgate os Sobreviventes", "Build the Radar Grid": "Construa Grade Radar",
    "Eliminate and Collect": "Elimine e Colete", "Destroy the Encampments": "Destrua Agrupamentos", "Fight the Storm": "Enfrente a Tempestade",
    "Deliver The Bomb": "Entregue a Bomba", "Resupply": "Reabastecimento",
}
NOMES = {
    "Survivor": "Sobrevivente", "Lead Explorer": "Explorador Líder", "Lead Soldier": "Soldado Líder", "Lead Trainer": "Treinador Líder",
    "Assault Defender": "Defensor Assalto", "Pistol Defender": "Defensor Pistola", "Melee Defender": "Defensor Corpo a Corpo",
    "Sniper Defender": "Defensor Sniper", "Shotgun Defender": "Defensor Escopeta",
}

EMOTE = r"<a?:(\w+):(\d+)>"
INICIO = re.compile(r"^(?:•\s*)?\[<a?:s_zones_icon_power\w*:\d+>\s*(\d+)\]\s*<a?:(s_world_icon_\w+):(\d+)>\s*(.+)$")


def normalizar(t):
    t = t.replace("**", "")
    return [re.sub(r"^>\s?", "", l).strip() for l in t.split("\n")]


def ler_missoes(descricoes):
    miss = []
    for d in descricoes:
        cur = None
        for l in normalizar(d):
            if not l:
                continue
            if re.match(r"^\[[^\]]+\]\(https?://[^)]*world-info\)$", l):
                cur = None
                continue
            m = INICIO.match(l)
            if m:
                cur = {"power": int(m[1]), "tipo_id": m[3], "nome": m[4].strip(), "rec": [], "extras": []}
                miss.append(cur)
                continue
            if cur is None or l == "Rewards:" or "s_modifiers_icon" in l:
                continue
            if "s_world_icon_alert" in l:
                ics = re.findall(EMOTE, l)[1:]
                if not ics:
                    continue
                lk = re.search(r"\[([^\]]+)\]\([^)]*variant=([A-Za-z0-9_]+)\)", l)
                q = re.search(r"\sx(\d+[KkMm]?)\s*$", l)
                if lk:
                    cur["rec"].append({"tipo": "heroi", "nome": lk[1], "variant": lk[2], "icone": ics[0][1],
                                       "qtd": int(q[1]) if q else 1})
                else:
                    cur["rec"].append({"tipo": "recurso", "nome": ics[0][0], "icone": ics[0][1],
                                       "qtd": q[1] if q else ""})
            else:
                for nome, i, q in re.findall(r"<a?:(\w+):(\d+)>\s*(?:×(\d+))?", l):
                    cur["extras"].append({"nome": nome, "icone": i, "qtd": q})
    uni, vistos = [], set()
    for m in miss:
        k = json.dumps([m["power"], m["nome"], m["rec"], m["extras"]], sort_keys=True)
        if k not in vistos:
            vistos.add(k)
            uni.append(m)
    uni.sort(key=lambda m: -m["power"])
    return uni


def contar(uni):
    def soma(f):
        return sum(r["qtd"] for m in uni for r in m["rec"] if r["tipo"] == "heroi" and f(r))
    vb = sum(int(re.sub(r"\D", "", str(r["qtd"])) or 0) * (1000 if str(r["qtd"]).upper().endswith("K") else 1)
             for m in uni for r in m["rec"] if r["tipo"] == "recurso" and eh_vbucks(r["nome"]))
    return {
        "vbucks": vb,
        "sobrev": soma(lambda r: "WorkerBasic_SR" in r["variant"] or ("Worker" in r["variant"] and "_SR_" in r["variant"])),
        "miticos": soma(lambda r: "Manager" in r["variant"] and "_UR_" in r["variant"]),
        "defensores": soma(lambda r: r["variant"].startswith("DID_") and "_SR_" in r["variant"]),
        "herois": soma(lambda r: r["variant"].startswith("HID_") and "_SR_" in r["variant"]),
    }


CACHE = {}


def icone(id_, tam):
    if id_ not in CACHE:
        img = None
        if os.path.isfile(id_):                      # foto salva no projeto (dados da Epic)
            img = Image.open(id_).convert("RGBA")
        elif id_.isdigit() and not os.environ.get("SEM_ICONES"):
            try:
                req = urllib.request.Request(f"https://cdn.discordapp.com/emojis/{id_}.png?size=128", headers=UA)
                img = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read())).convert("RGBA")
            except Exception:
                img = None
        CACHE[id_] = img
    img = CACHE[id_]
    return img.resize((tam, tam)) if img else None


def fonte(negrito, tam):
    nome = "DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf"
    for pasta in ("/usr/share/fonts/truetype/dejavu/", "/usr/share/fonts/dejavu/"):
        try:
            return ImageFont.truetype(pasta + nome, tam)
        except Exception:
            pass
    return ImageFont.load_default()


def eh_vbucks(nome):
    return bool(re.search(r"mtx|vbuck|currenc", nome, re.I))


PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "arte")   # imagens e fontes
W = 1080
POUCAS_LINHAS = 4                    # ate aqui as linhas saem maiores
TOPO = 230                           # altura do cabecalho
POR_IMAGEM = 9                       # linhas por imagem (assim o Telegram nao encolhe)
DESTAQUE = marca.DESTAQUE
MITICO_FUNDO = (184, 130, 0)            # dourado vivo do quadro mitico
BORDA_MITICO, BORDA_LENDARIO = (255, 222, 50), (255, 128, 20)
GRUPOS = (("vbucks", "V-BUCKS", marca.CIANO),
          ("sobreviventes", "SOBREVIVENTES", DESTAQUE),
          ("herois", "HERÓIS E DEFENSORES", DESTAQUE),
          ("materiais", "MATERIAIS 4X OU MAIS", DESTAQUE))


def poppins(peso, tam):
    try:
        return ImageFont.truetype(os.path.join(PASTA, f"Poppins-{peso}.ttf"), tam)
    except Exception:
        return fonte(peso == "SemiBold", tam)


def anton(tam):
    try:
        return ImageFont.truetype(os.path.join(PASTA, "Anton-Regular.ttf"), tam)
    except Exception:
        return fonte(True, tam)


def moeda_vbucks(d, x, y, t):
    d.ellipse([x, y, x + t, y + t], fill=(70, 150, 255), outline=(210, 235, 255), width=3)
    d.text((x + t / 2, y + t / 2), "V", font=fonte(True, int(t * 0.6)), fill="white", anchor="mm")


def icone_vbucks(tam):
    if "vbuck" not in CACHE:
        try:                                     # moeda oficial salva no projeto
            img = Image.open(os.path.join(PASTA, "vbuck.png")).convert("RGBA")
        except Exception:
            img = None
        CACHE["vbuck"] = img
    img = CACHE["vbuck"]
    return img.resize((tam, tam), Image.LANCZOS) if img else None


def foto_sobrevivente(tam):
    """Sobrevivente comum e aleatorio (o Discord manda so a silhueta): mosaico com alguns rostos."""
    try:
        return Image.open(os.path.join(PASTA, "sobrevivente.png")).convert("RGBA").resize((tam, tam), Image.LANCZOS)
    except Exception:
        return None


def carregar_logo(altura):
    return marca.logo(360, altura)


def fundo_azul(W, H):
    return marca.fundo(W, H)


def quantidade(q):
    n = int(re.sub(r"\D", "", str(q)) or 0)
    return n * 1000 if str(q).upper().endswith("K") else n


def juntar_iguais(recs):
    """A mesma recompensa duas vezes na mesma missao vira uma so, com a quantidade somada."""
    saida, vistos = [], {}
    for r in recs:
        if r["tipo"] != "heroi":
            saida.append(r)
        elif r["variant"] in vistos:
            vistos[r["variant"]]["qtd"] += r["qtd"]
        else:
            vistos[r["variant"]] = dict(r)
            saida.append(vistos[r["variant"]])
    return saida


ORDEM_MAPAS = ("Floresta Pétrea", "Plankerton", "Canny Valley", "Twine Peaks")
ALTURA_MAX = 1280                    # acima disso o Telegram encolhe a imagem
ALT_TITULO = 58                      # faixa com o nome do mapa


def ordem_linha(l):
    """Floresta, Plankerton, Canny, Twine e por fim a Aventura; dentro do mapa, do menor Poder ao maior."""
    mapa = len(ORDEM_MAPAS) if l["aventura"] else ORDEM_MAPAS.index(l["mapa"]) if l["mapa"] in ORDEM_MAPAS else 0
    return (mapa, l["power"] if l["mapa"] else -l["power"], l.get("ordem", 0), not l["mitico"])


def titulo_mapa(l):
    if not l["mapa"]:
        return ""                    # Discord nao informa o mapa
    return ("AVENTURA  •  " if l["aventura"] else "") + l["mapa"].upper()


def fatias(linhas):
    """Divide as linhas em imagens que cabem na altura, contando os titulos de mapa."""
    saida, atual, altura, mapa = [], [], TOPO + 24, None
    for l in linhas:
        nova = 114 + (ALT_TITULO if titulo_mapa(l) != mapa and titulo_mapa(l) else 0)
        if atual and (altura + nova > ALTURA_MAX or len(atual) >= POR_IMAGEM):
            saida.append(atual)
            atual, altura = [], TOPO + 24
            nova = 114 + (ALT_TITULO if titulo_mapa(l) else 0)
        atual.append(l)
        altura += nova
        mapa = titulo_mapa(l)
    return saida + ([atual] if atual else [])


def separar(uni):
    """Uma linha por recompensa que interessa: V-Bucks e lendarios/miticos (raro e epico ficam de fora)."""
    grupos = {g[0]: [] for g in GRUPOS}
    for m in uni:
        for r in juntar_iguais(m["rec"]):
            linha = {"power": m["power"], "missao": m["nome"], "tipo_id": m["tipo_id"], "icone": r["icone"],
                     "mitico": False, "mapa": m.get("mapa", ""), "aventura": m.get("aventura", False)}
            if r["tipo"] == "material":
                linha.update(nome=r["nome"], ordem=r["ordem"])
                grupos["materiais"].append(linha)
                continue
            if r["tipo"] == "recurso":
                if eh_vbucks(r["nome"]):
                    linha.update(nome=f"{quantidade(r['qtd'])} V-Bucks", vbucks=quantidade(r["qtd"]))
                    grupos["vbucks"].append(linha)
                continue
            v = r["variant"]
            if "_SR_" not in v and "_UR_" not in v:
                continue
            if v.startswith("Manager") and "_UR_" not in v:      # lider so interessa se for mitico
                continue
            nome = NOMES.get(r["nome"], r["nome"])
            if r["qtd"] > 1:
                nome = f"{r['qtd']}x " + ("Sobreviventes lendários" if v.startswith("WorkerBasic") and "_SR_" in v else nome)
            linha.update(nome=nome, variant=v, qtd=r["qtd"], mitico="_UR_" in v)
            if v.startswith(("Worker", "Manager")):
                if linha["nome"].startswith("Sobrevivente"):
                    linha["nome"] = linha["nome"].replace("Sobrevivente", "Sobrevivente lendário")
                grupos["sobreviventes"].append(linha)
            else:
                grupos["herois"].append(linha)
    for linhas in grupos.values():
        linhas.sort(key=ordem_linha)
    return grupos


def quadros_vidro(im, caixas, raio):
    """Quadros escuros suaves, meio transparentes: o azul do fundo aparece atras."""
    camada = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    for x, y, w, h in caixas:
        d.rounded_rectangle([x, y, x + w, y + h], raio, fill=(0, 30, 120, 95), outline=(255, 255, 255, 40), width=2)
    im.alpha_composite(camada)


def texto_leve(d, x, y, texto, f, cor, ancora="lm"):
    """Texto com sombra curta, sem contorno grosso. Devolve onde ele termina."""
    d.text((x, y + 2), texto, font=f, fill=(0, 30, 95), anchor=ancora)
    d.text((x, y), texto, font=f, fill=cor, anchor=ancora)
    return x + d.textlength(texto, font=f)


COR_PALAVRA = {"lendário": (255, 176, 80), "lendários": (255, 176, 80), "lendária": (255, 176, 80),
               "mítico": BORDA_MITICO, "míticos": BORDA_MITICO, "v-bucks": (150, 225, 255)}


def escrever_nome(d, x, cy, nome, limite, tam):
    """Nome da recompensa: raridade em cor suave e a repeticao ("2x") numa etiqueta pequena no fim.
    Devolve a largura usada."""
    vezes = re.match(r"(\d+x) ", nome)
    texto = nome[vezes.end():] if vezes else nome
    while True:
        f, fp = poppins("SemiBold", tam), poppins("SemiBold", int(tam * 0.66))
        alt = int(tam * 0.88)
        larg_v = int(d.textlength(vezes[1], font=fp) + tam * 0.6) if vezes else 0
        folga = int(tam * 0.44) if vezes else 0
        total = d.textlength(texto, font=f) + folga + larg_v
        if total <= limite or tam <= 20:
            break
        tam -= 1
    px = x
    for k, palavra in enumerate(texto.split(" ")):
        cor = COR_PALAVRA.get(palavra.lower().strip("(),"), "white")
        px = texto_leve(d, px, cy, (" " if k else "") + palavra, f, cor)
    if vezes:
        px += folga
        d.rounded_rectangle([px, cy - alt // 2, px + larg_v, cy + alt // 2], alt // 2, fill=DESTAQUE)
        d.text((px + larg_v / 2, cy), vezes[1], font=fp, fill=marca.MARINHO, anchor="mm")
        px += larg_v
    return int(px - x)


def cabecalho(im, titulo, cor, data):
    """Logo com espaco em volta, um filete amarelo e os textos ao lado."""
    d = ImageDraw.Draw(im)
    x = 56
    logo = carregar_logo(196)
    if logo:
        marca.sombra_de(im, logo, 48, 18)
        im.alpha_composite(logo, (48, 18))
        d = ImageDraw.Draw(im)
        x = 48 + logo.width + 34
        d.rounded_rectangle([x, 56, x + 3, 176], 1, fill=DESTAQUE)
        x += 34
    tam = 52
    while d.textlength(titulo, font=poppins("SemiBold", tam)) > W - x - 30 and tam > 30:
        tam -= 2
    texto_leve(d, x, 78, titulo, poppins("SemiBold", tam), cor)
    d.text((x, 128), f"Salve o Mundo  •  {data}", font=poppins("Regular", 25), fill=marca.GELO, anchor="lm")
    f = poppins("Medium", 19)
    w = int(d.textlength("USE O CÓDIGO LORIVAS", font=f)) + 32
    d.rounded_rectangle([x, 152, x + w, 186], 17, fill=DESTAQUE)
    d.text((x + w / 2, 169), "USE O CÓDIGO LORIVAS", font=f, fill=marca.MARINHO, anchor="mm")


def etiqueta_mitico(d, x, y, alt):
    """Pilula dourada com estrela e a palavra MÍTICO."""
    f = anton(int(alt * 0.62))
    larg = int(d.textlength("MÍTICO", font=f)) + int(alt * 1.75)
    d.rounded_rectangle([x, y, x + larg, y + alt], alt // 2, fill=BORDA_MITICO)
    cx, cy, r = x + alt * 0.72, y + alt / 2, alt * 0.3
    pontos = [(cx + (r if i % 2 == 0 else r * 0.45) * math.sin(i * math.pi / 5),
               cy - (r if i % 2 == 0 else r * 0.45) * math.cos(i * math.pi / 5)) for i in range(10)]
    d.polygon(pontos, fill=(60, 36, 0))
    d.text((x + alt * 1.2, cy), "MÍTICO", font=f, fill=(60, 36, 0), anchor="lm")


def desenhar(linhas, data, titulo, cor, chave):
    titulos = []                                           # titulo do mapa antes de cada linha ("" = nenhum)
    for k, l in enumerate(linhas):
        t = titulo_mapa(l)
        titulos.append(t if k == 0 or t != titulo_mapa(linhas[k - 1]) else "")
    z = 1.4 if len(linhas) <= POUCAS_LINHAS else 1.0       # poucas linhas: tudo maior
    while True:
        def u(v, z=z):
            return int(round(v * z))
        grande = chave == "sobreviventes" and len(linhas) <= POUCAS_LINHAS and z > 1     # mosaico bem visivel
        foto = 170 if grande else u(88)
        altura = foto + 24 if grande else u(104)
        H = TOPO + len(linhas) * (altura + u(10)) + sum(u(ALT_TITULO) for t in titulos if t) + 24
        if H <= ALTURA_MAX or z <= 1:
            break
        z = max(1.0, z - 0.1)
    meio = (altura - u(104)) // 2          # centraliza o texto na linha mais alta
    im = fundo_azul(W, H)
    topos, y = [], TOPO
    for t in titulos:
        y += u(ALT_TITULO) if t else 0
        topos.append(y)
        y += altura + u(10)
    quadros_vidro(im, [(30, topo, W - 60, altura) for topo in topos], u(20))
    cabecalho(im, titulo, cor, data)
    d = ImageDraw.Draw(im)
    for l, t, y in zip(linhas, titulos, topos):
        if t:                                             # faixa com o nome do mapa
            cy = y - u(30)
            f = poppins("SemiBold", u(28))
            x_fim = texto_leve(d, 44, cy, t.title(), f, DESTAQUE) + u(18)
            d.rounded_rectangle([x_fim, cy - 1, W - 36, cy + 1], 1, fill=DESTAQUE)
        caixa = [30, y, W - 30, y + altura]
        if l["mitico"]:
            d.rounded_rectangle(caixa, u(20), fill=MITICO_FUNDO, outline=BORDA_MITICO, width=4)
        fy = y + (altura - foto) // 2
        ic = None
        if chave == "vbucks":
            ic = icone_vbucks(foto)
        elif l.get("variant", "").startswith("WorkerBasic"):
            ic = foto_sobrevivente(foto)
        ic = ic or icone(l["icone"], foto)
        if ic:
            im.alpha_composite(ic, (52, fy))
        elif chave == "vbucks":
            moeda_vbucks(d, 56, fy + u(4), u(80))
        d = ImageDraw.Draw(im)
        cor_risco = marca.CIANO if chave in ("vbucks", "materiais") else BORDA_MITICO if l["mitico"] else BORDA_LENDARIO
        d.rounded_rectangle([30, y + u(22), 39, y + altura - u(22)], 4, fill=cor_risco)     # risco lateral, como no resumo
        tx = 52 + foto + 24
        ty = y + meio
        limite = W - 180 - tx - (u(122) if l["mitico"] and not grande else 0)
        largura = escrever_nome(d, tx, ty + u(34), l["nome"], limite, u(32))
        if l["mitico"]:
            # na linha grande a etiqueta vai acima do nome
            px, py = (tx, y + 14) if grande else (tx + largura + 18, ty + u(16))
            etiqueta_mitico(d, px, py, u(30) if grande else u(36))
        xm = tx
        im_missao = icone(l["tipo_id"], u(42))
        if im_missao:
            im.alpha_composite(im_missao, (tx, ty + u(56)))
            d = ImageDraw.Draw(im)
            xm = tx + u(50)
        d.text((xm, ty + u(77)), MISSOES.get(l["missao"], l["missao"]), font=poppins("Regular", u(25)),
               fill=marca.GELO, anchor="lm")
        d.text((W - 100, ty + u(44)), str(l["power"]), font=poppins("SemiBold", u(40)),
               fill="white" if l["mitico"] else DESTAQUE, anchor="mm")
        d.text((W - 100, ty + u(82)), "PODER", font=poppins("Medium", u(16)), fill=marca.GELO, anchor="mm")
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=92)
    return buf.getvalue()


def imagens(grupos, data):
    """Uma imagem por grupo com conteudo (grupo grande vira duas)."""
    saida = []
    for chave, titulo, cor in GRUPOS:
        linhas = grupos[chave]
        for parte in fatias(linhas):
            saida.append(desenhar(parte, data, titulo, cor, chave))
    return saida[:10]


def texto_missao(nome):
    """'Fight Category 1 Storm' -> 'enfrente a tempestade categoria 1'; as demais em minusculas."""
    m = re.match(r"Fight Category (\d) Storm", nome)
    return f"enfrente a tempestade categoria {m[1]}" if m else MISSOES.get(nome, nome).lower()


def legenda(titulo, data, linhas):
    """Texto embaixo da imagem. O Telegram aceita ate 1024 caracteres: corta por linha inteira."""
    saida = [f"<b>{titulo} {data[:5]}</b>", ""]
    for l in linhas:
        saida.append(l)
        if len(re.sub(r"<[^>]+>", "", "\n".join(saida))) > 1000:
            saida[-1] = "…"
            break
    return "\n".join(saida)


def linha_legenda(l):
    onde = f"<u>{html.escape(l['mapa'])}</u>" + (" (Aventura)" if l["aventura"] else "") if l["mapa"] else ""
    premio = f"{l['vbucks']} v-bucks" if "vbucks" in l else l["nome"] + (" (mítico)" if l["mitico"] else "")
    inicio = f"{onde} ⚡<u>{l['power']}</u>".strip()
    return f"{inicio} - {texto_missao(l['missao'])} - {html.escape(premio)}"


def icones_materiais(linhas):
    """Os emojis dos materiais que estao na imagem (gota, relampago, estilha)."""
    simbolos = "".join("💧⚡🔮"[k] for k in sorted({l["ordem"] for l in linhas}))
    return marca.emojis(simbolos, {"💧": "gota", "⚡": "relampago", "🔮": "estilha"}) + " "


def legendas(grupos, data):
    """Uma por imagem, na mesma ordem de [resumo] + imagens(). Mini titulo em todas; a lista so nos V-Bucks."""
    titulos = {"vbucks": f"ALERTA DE V-BUCKS {MOEDA}", "sobreviventes": "🧍 ALERTA DE SOBREVIVENTES",
               "herois": "🦸 ALERTA DE HERÓIS E DEFENSORES", "materiais": "ALERTA DE MATERIAIS 4X OU MAIS"}
    saida = [f"<b>📋 RESUMO DOS ALERTAS {data[:5]}</b>"]
    for chave, _, _ in GRUPOS:
        for parte in fatias(grupos[chave]):
            saida.append(legenda(titulos[chave], data, [linha_legenda(l) for l in parte]) if chave == "vbucks"
                         else f"<b>{icones_materiais(parte) if chave == 'materiais' else ''}{titulos[chave]} {data[:5]}</b>")
    return saida[:11]


def contagem(grupos):
    """(rotulo, total, cor, grupo, linha de exemplo) do que vai no resumo. V-Bucks sempre aparece."""
    def item(rotulo, chave, filtro, cor):
        linhas = [l for l in grupos[chave] if filtro(l)]
        campo = "vbucks" if chave == "vbucks" else "qtd"
        return (rotulo, sum(l.get(campo, 1) for l in linhas), cor, chave, linhas[0] if linhas else None)

    def lendario(prefixo):
        return lambda l: not l["mitico"] and l["variant"].startswith(prefixo)
    itens = [item("V-Bucks", "vbucks", lambda l: True, marca.CIANO),
             item("Líderes míticos", "sobreviventes", lambda l: l["mitico"], BORDA_MITICO),
             item("Heróis míticos", "herois", lambda l: l["mitico"], BORDA_MITICO),
             item("Sobreviventes lendários", "sobreviventes", lendario("Worker"), BORDA_LENDARIO),
             item("Defensores lendários", "herois", lendario("DID_"), BORDA_LENDARIO),
             item("Heróis lendários", "herois", lendario("HID_"), BORDA_LENDARIO),
             item("Missões 4x materiais", "materiais", lambda l: True, marca.CIANO)]
    return [i for i in itens if i[1] or i[0] == "V-Bucks"]


def resumo(grupos, data):
    itens = contagem(grupos)
    H = TOPO + len(itens) * 144 + 24
    im = fundo_azul(W, H)
    quadros_vidro(im, [(30, TOPO + k * 144, W - 60, 132) for k in range(len(itens))], 26)
    cabecalho(im, "RESUMO DOS ALERTAS", DESTAQUE, data)
    d = ImageDraw.Draw(im)
    y = TOPO
    for rotulo, total, cor, chave, linha in itens:
        mitico = bool(linha and linha["mitico"])
        if mitico:
            d.rounded_rectangle([30, y, W - 30, y + 132], 26, fill=MITICO_FUNDO)
        d.rounded_rectangle([30, y + 26, 39, y + 106], 4, fill=cor)
        ic = None
        if chave == "vbucks":
            ic = icone_vbucks(104)
        elif linha and linha.get("variant", "").startswith("WorkerBasic"):
            ic = foto_sobrevivente(104)
        ic = ic or (icone(linha["icone"], 104) if linha else None)
        if ic:
            im.alpha_composite(ic, (64, y + 14))
        elif chave == "vbucks":
            moeda_vbucks(d, 68, y + 18, 96)
        d = ImageDraw.Draw(im)
        escrever_nome(d, 196, y + 66, rotulo, W - 196 - 220, 36)
        d.text((W - 70, y + 66), str(total) if total else "nenhum", font=poppins("SemiBold", 56 if total else 32),
               fill="white" if mitico else DESTAQUE if total else marca.APAGADO, anchor="rm")
        y += 144
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=92)
    return buf.getvalue()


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


def http_json(url, dados=None, cab=None):
    req = urllib.request.Request(url, data=json.dumps(dados).encode() if dados is not None else None,
                                 headers={**UA, "Content-Type": "application/json", **(cab or {})})
    return json.loads(abrir(req, 30).decode())


def enviar_foto(jpg, silencioso=False, texto=""):
    b = uuid.uuid4().hex
    campos = {"chat_id": TELEGRAM_CHAT_ID, "disable_notification": "true" if silencioso else "false"}
    texto = marca.emojis(texto)
    if texto:
        campos.update(caption=texto, parse_mode="HTML")
    corpo = b""
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    corpo += (f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="alertas.jpg"\r\n'
              f'Content-Type: image/jpeg\r\n\r\n').encode() + jpg + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        abrir(req, 120)
    except urllib.error.HTTPError as e:
        if e.code != 400 or "<tg-emoji" not in texto:
            raise
        print("Telegram recusou o emoji animado; enviando o comum")
        enviar_foto(jpg, silencioso, re.sub(r"</?tg-emoji[^>]*>", "", texto))


def escolher_lote(msgs, ultimo):
    """Mensagens novas postadas ate 15 min antes da mais nova."""
    t_novo = datetime.fromisoformat(msgs[-1]["timestamp"])
    return [m for m in msgs if int(m["id"]) > ultimo and
            (t_novo - datetime.fromisoformat(m["timestamp"])).total_seconds() < 900]


def ler_lote(lote):
    return ler_missoes([e["description"] for m in lote for e in m["embeds"] if e.get("description")])


def montar(grupos, data):
    """Imagens e legendas na ordem de envio: V-Bucks, sobreviventes, herois e o resumo por ultimo."""
    jpgs = imagens(grupos, data) + [resumo(grupos, data)]
    textos = legendas(grupos, data)
    return jpgs, textos[1:] + textos[:1]


def enviar_lote(uni, marcar):
    """Desenha e envia; marcar() grava o estado logo apos o primeiro envio (evita repetir)."""
    data = datetime.now(timezone.utc).strftime("%d/%m/%y")   # mesma data que a loja usa (padrao do jogo, UTC)
    grupos = separar(uni)
    jpgs, textos = montar(grupos, data)
    enviar_foto(jpgs[0], texto=textos[0])         # so a primeira toca o celular
    marcar()
    for j, t in zip(jpgs[1:], textos[1:]):
        try:
            enviar_foto(j, silencioso=True, texto=t)
        except Exception as e:
            print("nao consegui enviar uma das imagens:", e)
    print("enviado:", len(uni), "missoes,", len(jpgs), "imagens")


def main_epic():
    mundo = epic.baixar_mundo()
    ate = epic.validade(mundo)
    feito = open(ESTADO_EPIC).read().strip() if os.path.exists(ESTADO_EPIC) else ""
    if not ate or datetime.fromisoformat(ate.replace("Z", "+00:00")) <= datetime.now(timezone.utc):
        print("alertas do dia ainda nao viraram, aguarda a proxima execucao"); return
    if ate == feito:
        print("nada novo"); return
    uni = epic.missoes(mundo)
    if not uni:
        print("nenhuma missao encontrada"); return
    enviar_lote(uni, lambda: open(ESTADO_EPIC, "w").write(ate))


def main():
    ultimo =int(open(ESTADO).read().strip() or 0) if os.path.exists(ESTADO) else 0
    msgs = http_json(f"https://discord.com/api/v10/channels/{DISCORD_CHANNEL_ID}/messages?limit=30",
                     cab={"Authorization": f"Bot {DISCORD_TOKEN}"})
    msgs = sorted((m for m in msgs if m.get("embeds")), key=lambda m: int(m["id"]))
    if not msgs:
        print("sem mensagens com embed"); return
    novo = msgs[-1]
    if int(novo["id"]) <= ultimo:
        print("nada novo"); return
    idade = (datetime.now(timezone.utc) - datetime.fromisoformat(novo["timestamp"])).total_seconds()
    if idade < 180:
        print("lote ainda chegando, aguarda a proxima execucao"); return
    uni = ler_lote(escolher_lote(msgs, ultimo))
    if not uni:
        print("nenhuma missao encontrada"); return
    enviar_lote(uni, lambda: open(ESTADO, "w").write(novo["id"]))


def testar(arquivo, pasta):
    """Gera as imagens sem enviar, a partir de um discord.json ou do world.json da Epic."""
    dados = json.load(open(arquivo, encoding="utf-8"))
    if isinstance(dados, dict):
        uni, data = epic.missoes(dados), datetime.now(timezone.utc).strftime("%d/%m/%y")
    else:
        msgs = sorted((m for m in dados if m.get("embeds")), key=lambda m: int(m["id"]))
        uni = ler_lote(escolher_lote(msgs, 0))
        data = datetime.fromisoformat(msgs[-1]["timestamp"]).strftime("%d/%m/%y")
    grupos = separar(uni)
    jpgs, textos = montar(grupos, data)
    for i, j in enumerate(jpgs):
        open(os.path.join(pasta, f"alertas_{i}.jpg"), "wb").write(j)
        print(f"alertas_{i}.jpg", Image.open(io.BytesIO(j)).size)
    print([(i[0], i[1]) for i in contagem(grupos)])
    for t in textos:
        print("\n" + t, f"\n[{len(t)} caracteres]")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "teste":      # teste arquivo.json [pasta]
        testar(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ".")
    elif epic.credenciais():                             # com o login da Epic, nao usa o Discord
        main_epic()
    else:
        main()
