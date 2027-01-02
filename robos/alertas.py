import aviso
import html, urllib.error, urllib.parse, io, json, math, os, random, re, sys, time, uuid, urllib.request
from datetime import datetime, timezone
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps
import epic
import marca

ESTADO_EPIC = "estado/ultimo_epic.txt"
# Emoji animado de V-Bucks (so aparece se o dono do bot tiver Telegram Premium); o 💰 e o reserva
MOEDA = '<tg-emoji emoji-id="5359530877967670669">💰</tg-emoji>'
DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN", "")
DISCORD_CHANNEL_ID = os.environ.get("DISCORD_CHANNEL_ID", "")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
TOPICO = "alertas"                  # sala do grupo (numero em topicos.json)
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


SEM_FOTO = []                                        # lideres miticos sem retrato (o dono e avisado)


def selo_lider(tam):
    """Lider sem retrato: selo dourado escrito LIDER, nunca a silhueta preta."""
    t = tam * 4
    im = Image.new("RGBA", (t, t))
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, t - 1, t - 1], fill=(120, 84, 0, 255), outline=BORDA_MITICO + (255,), width=t // 16)
    f = ImageFont.truetype(os.path.join(PASTA, "BarlowSemiCondensed-SemiBold.ttf"), t // 4) if os.path.exists(
        os.path.join(PASTA, "BarlowSemiCondensed-SemiBold.ttf")) else ImageFont.load_default()
    d.text((t / 2, t / 2), "LÍDER", font=f, fill="white", anchor="mm")
    return im


def selo_projeto(categoria, tam):
    """Projeto sem figura no cadastro: selo escrito ARMA ou ARMADILHA (nunca figura inventada)."""
    t = tam * 4
    im = Image.new("RGBA", (t, t))
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, t - 1, t - 1], fill=(40, 62, 110, 255), outline=DESTAQUE + (255,), width=t // 16)
    texto = "ARMADILHA" if categoria == "armadilha" else "ARMA"
    f = ImageFont.truetype(os.path.join(PASTA, "BarlowSemiCondensed-SemiBold.ttf"), t // (7 if len(texto) > 5 else 4)) \
        if os.path.exists(os.path.join(PASTA, "BarlowSemiCondensed-SemiBold.ttf")) else ImageFont.load_default()
    d.text((t / 2, t / 2), texto, font=f, fill="white", anchor="mm")
    return im


def icone(id_, tam):
    if id_.startswith("projeto:"):
        return selo_projeto(id_[8:], tam).resize((tam, tam), Image.LANCZOS)
    if id_.startswith("lider:"):
        if id_[6:] not in SEM_FOTO:
            SEM_FOTO.append(id_[6:])
        return selo_lider(tam).resize((tam, tam), Image.LANCZOS)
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
QUADRO = 0                           # altura fixa (1350 = Instagram/Threads); 0 = altura do conteudo
POR_IMAGEM = 9                       # linhas por imagem (assim o Telegram nao encolhe)
DESTAQUE = marca.DESTAQUE
MITICO_FUNDO = (184, 130, 0)            # dourado vivo do quadro mitico
BORDA_MITICO, BORDA_LENDARIO = (255, 222, 50), (255, 128, 20)
GRUPOS = (("vbucks", "V-BUCKS", marca.CIANO),
          ("sobreviventes", "SOBREVIVENTES", DESTAQUE),
          ("herois", "HERÓIS", DESTAQUE),
          ("defensores", "DEFENSORES", DESTAQUE),
          ("projetos_lendarios", "PROJETOS LENDÁRIOS", DESTAQUE),
          ("materiais", "MATERIAIS 4X OU MAIS", DESTAQUE))


def letra(peso, tam):
    """Barlow Semi Condensed (estreita e leve). O texto pequeno ganha um pouco mais de tamanho."""
    tam = int(round(tam * (1.15 if tam <= 22 else 1.07)))
    try:
        return ImageFont.truetype(os.path.join(PASTA, f"BarlowSemiCondensed-{peso}.ttf"), tam)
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
    """Sobrevivente comum e aleatorio (o Discord manda so a silhueta): um rosto grande e dois pequenos,
    em circulos com o aro laranja de lendario (sem o quadrado do mosaico)."""
    try:
        base = Image.open(os.path.join(PASTA, "sobrevivente.png")).convert("RGBA").resize((256, 256), Image.LANCZOS)
    except Exception:
        return None
    t = tam * 4                                     # desenha grande e reduz: circulo sem serrilhado
    im = Image.new("RGBA", (t, t))
    grande, peq = t * 63 // 100, t * 42 // 100      # nao se encostam: nada e recortado

    def bola(x, y, lado, corte):                    # corte: canto do mosaico (rosto) que vai dentro
        rosto = base.crop((corte[0], corte[1], corte[0] + 128, corte[1] + 128)).resize((lado, lado), Image.LANCZOS)
        m = Image.new("L", (lado, lado))
        ImageDraw.Draw(m).ellipse([0, 0, lado - 1, lado - 1], fill=255)
        rosto.putalpha(m)
        ImageDraw.Draw(rosto).ellipse([0, 0, lado - 1, lado - 1], outline=BORDA_LENDARIO, width=max(2, t // 34))
        im.alpha_composite(rosto, (x, y))

    bola(0, (t - grande) // 2, grande, (128, 128))
    bola(t - peq, 0, peq, (128, 0))
    bola(t - peq, t - peq, peq, (0, 128))
    return im.resize((tam, tam), Image.LANCZOS)


def carregar_logo(altura):
    return marca.logo(360, altura)


# ---------- artes oficiais do Salve o Mundo no fundo: um dia uma clara, no outro uma roxa ----------
# nome do arquivo em arte/stw/capas -> onde fica o centro da cena na largura da arte
ARTES_CLARAS = {"durr_burger": 0.62, "base": 0.34, "bagunca": 0.52, "quadrinhos": 0.40,
                "salve_o_mundo": 0.50, "estrada": 0.74}
ARTES_ROXAS = {"tempestade_roxa": 0.50, "rei_da_tempestade": 0.68, "cybar": 0.50, "defesa": 0.76,
               "horrores": 0.72, "invasao": 0.62}


def usar_fundo(data):
    """Escolhe a arte do dia. Se faltar o arquivo (ou ARTE_ANTIGA=1), fica o azul de sempre."""
    TEMA.pop("arte", None)
    TEMA.pop("alfa", None)
    if os.environ.get("ARTE_ANTIGA"):
        return
    try:
        dia = datetime.strptime(data, "%d/%m/%y").toordinal()
        clara = dia % 2 == 1
        grupo = ARTES_CLARAS if clara else ARTES_ROXAS
        nome = list(grupo)[(dia // 2) % len(grupo)]
        img = Image.open(os.path.join(PASTA, "stw", "capas", nome + ".webp")).convert("RGB")
        TEMA.update(arte=(img, grupo[nome], clara, nome), alfa=188 if clara else 165,
                    quadro=(12, 28, 80) if clara else (14, 30, 85))
        print("fundo do dia:", nome)
    except Exception as e:
        print("sem a arte de fundo (uso o azul):", repr(e))


def fundo_arte(W, H, inicio, largura, ponto):
    """A arte nitida no alto; atras das linhas ela fica desfocada e um pouco mais escura."""
    img, centro, clara, _ = TEMA["arte"]
    e = max(W / img.width, H / img.height)
    grande = img.resize((math.ceil(img.width * e), math.ceil(img.height * e)), Image.LANCZOS)
    x = min(max(int(grande.width * centro - W * ponto), 0), grande.width - W)
    y = int((grande.height - H) * 0.3)
    base = grande.crop((x, y, x + W, y + H))

    def degrade(a0, a1):                              # um valor no alto, outro atras das linhas
        c = Image.new("L", (1, H))
        c.putdata([int(255 * (a0 + (a1 - a0) * min(1, max(0, (k - inicio + 90) / 120)))) for k in range(H)])
        c = c.resize((W, H))
        if largura and largura < W:                   # lista estreita: a direita fica como no alto
            alto = Image.new("L", (W, H), int(255 * a0))
            lado = Image.new("L", (W, 1))
            lado.putdata([int(255 * min(1, max(0, (largura + 60 - k) / 90))) for k in range(W)])
            c = Image.composite(c, alto, lado.resize((W, H)))
        return c

    im = Image.composite(base.filter(ImageFilter.GaussianBlur(10 if clara else 9)), base, degrade(0, 1))
    veu = (20, 34, 92) if clara else (25, 45, 115)
    im = Image.composite(Image.new("RGB", (W, H), veu), im, degrade(0.12, 0.30 if clara else 0.18))
    topo = Image.new("L", (1, H))                     # escurece o alto para o titulo e a data
    topo.putdata([int((195 if clara else 110) * max(0, 1 - k / 340)) for k in range(H)])
    return Image.composite(Image.new("RGB", (W, H), (6, 12, 45)), im, topo.resize((W, H))).convert("RGBA")


def fundo_azul(W, H, inicio=230, largura=None, ponto=0.5):
    if TEMA.get("arte"):
        try:
            return fundo_arte(W, H, inicio, largura, ponto)
        except Exception as e:
            print("fundo com arte falhou (uso o azul):", repr(e))
    if not TEMA["fundo"]:
        return marca.fundo(W, H)
    g = Image.radial_gradient("L").resize((W, H), Image.BICUBIC)
    return ImageOps.colorize(g, *TEMA["fundo"]).convert("RGBA")


def quantidade(q):
    n = int(re.sub(r"\D", "", str(q)) or 0)
    return n * 1000 if str(q).upper().endswith("K") else n


def juntar_iguais(recs):
    """A mesma recompensa duas vezes na mesma missao vira uma so, com a quantidade somada."""
    saida, vistos = [], {}
    for r in recs:
        if r["tipo"] not in ("heroi", "projeto"):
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
            if r["tipo"] == "projeto":                          # arma ou armadilha lendaria (ou mitica) do alerta
                linha.update(nome=r["nome"], variant=r["variant"], qtd=r["qtd"], mitico=r["mitico"],
                             categoria=r["categoria"])
                grupos["projetos_lendarios"].append(linha)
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
                grupos["defensores" if v.startswith("DID_") else "herois"].append(linha)
    for linhas in grupos.values():
        linhas.sort(key=ordem_linha)
    return grupos


def quadros_vidro(im, caixas, raio, forca=105):
    """Quadros escuros suaves, meio transparentes: o azul do fundo aparece atras."""
    camada = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    forca = max(forca, TEMA.get("alfa", 0))
    for x, y, w, h in caixas:
        d.rounded_rectangle([x, y, x + w, y + h], raio, fill=TEMA["quadro"] + (forca,), outline=(255, 255, 255, 40), width=2)
    im.alpha_composite(camada)


def texto_leve(d, x, y, texto, f, cor, ancora="lm"):
    """Texto com sombra curta, sem contorno grosso. Devolve onde ele termina."""
    d.text((x, y + 2), texto, font=f, fill=TEMA["quadro"], anchor=ancora)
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
        f, fp = letra("SemiBold", tam), letra("SemiBold", int(tam * 0.66))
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
    while d.textlength(titulo, font=letra("SemiBold", tam)) > W - x - 30 and tam > 30:
        tam -= 2
    texto_leve(d, x, 78, titulo, letra("SemiBold", tam), cor)
    d.text((x, 128), f"Salve o Mundo  •  {data}", font=letra("Regular", 25), fill=marca.GELO, anchor="lm")
    f = letra("Medium", 19)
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
    z = 1.6 if QUADRO else 1.4 if len(linhas) <= POUCAS_LINHAS else 1.0   # poucas linhas: tudo maior
    while True:
        def u(v, z=z):
            return int(round(v * z))
        grande = chave == "sobreviventes" and len(linhas) <= POUCAS_LINHAS and z > 1     # mosaico bem visivel
        foto = (u(140) if QUADRO else 170) if grande else u(88)
        altura = foto + 24 if grande else u(104)
        H = TOPO + len(linhas) * (altura + u(10)) + sum(u(ALT_TITULO) for t in titulos if t) + 24
        if H <= ALTURA_MAX or z <= 1:
            break
        z = max(1.0, z - 0.05)
    if QUADRO and H < QUADRO:             # Instagram: a sobra vira altura dos quadros
        extra = min((QUADRO - H) // len(linhas), 80)
        altura += extra
        H += extra * len(linhas)
    meio = (altura - u(104)) // 2          # centraliza o texto na linha mais alta
    folga = max(0, QUADRO - H)
    H += folga
    im = fundo_azul(W, H)
    topos, y = [], TOPO + min(folga // 2, 30)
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
            f = letra("SemiBold", u(28))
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
        d.text((xm, ty + u(77)), MISSOES.get(l["missao"], l["missao"]), font=letra("Regular", u(25)),
               fill=marca.GELO, anchor="lm")
        d.text((W - 100, ty + u(44)), str(l["power"]), font=letra("SemiBold", u(40)),
               fill="white" if l["mitico"] else DESTAQUE, anchor="mm")
        d.text((W - 100, ty + u(82)), "PODER", font=letra("Medium", u(16)), fill=marca.GELO, anchor="mm")
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", **({"quality": 97, "subsampling": 0} if QUADRO else {"quality": 92}))
    return buf.getvalue()


MAT_POR_PAGINA = 13                    # linhas de materiais por pagina
MAT_LINHA, MAT_TITULO = 68, 36


# ---------- heroi do dia: sai da loja do evento do Salve o Mundo, entao muda junto com a temporada ----------
LOJAS_HEROI = ("STWRotationalEventStorefront", "STWSpecialEventStorefront")
# nome na loja -> nome da skin (a arte de corpo inteiro e a da skin); nome novo e procurado como esta
SKIN_DO_HEROI = {"Survivalist Jonesy": "Jonesy the First", "Black Knight Garridan": "Black Knight",
                 "Lynx Kassandra": "Lynx", "Subzero Zenith": "Zenith"}
# cores que combinam com cada um: (meio do fundo, bordas); heroi novo ganha cor tirada da arte
CORES_HEROI = {
    "survivalist_jonesy": ((40, 150, 140), (8, 60, 60)), "powerhouse": ((60, 145, 170), (12, 42, 62)),
    "lok_bot": ((70, 130, 215), (15, 45, 105)), "snowstrike": ((0, 170, 235), (10, 50, 140)),
    "machinist_mina": ((200, 120, 35), (80, 40, 8)), "robo_ray": ((25, 175, 170), (0, 72, 85)),
    "samurai_scrapper": ((180, 55, 50), (55, 10, 14)), "subzero_zenith": ((120, 150, 180), (35, 52, 80)),
    "robo_kevin": ((185, 140, 30), (70, 45, 5)), "metal_team_leader": ((100, 118, 142), (28, 34, 50)),
    "black_knight_garridan": ((135, 50, 60), (22, 16, 24)), "lynx_kassandra": ((225, 75, 145), (55, 30, 130)),
    "lars": ((165, 125, 90), (55, 36, 22)), "the_ice_queen": ((125, 100, 215), (25, 22, 80)),
}
TEMA = {"fundo": None, "quadro": (0, 30, 120), "heroi": None}       # sem tema: o azul da marca
PASTA_HEROIS = os.path.join(PASTA, "stw", "personagens")


def apelido(nome):
    return re.sub(r"[^a-z]+", "_", nome.lower()).strip("_")


def herois_a_venda():
    """Nomes do que se vende na loja do evento (herois e outras coisas; so heroi tem arte)."""
    try:
        catalogo = epic.consultar(epic.LOJA)
        nomes = [re.search(r"1 x (.+?) for \d+", e.get("devName", "")) for loja in catalogo["storefronts"]
                 if loja["name"] in LOJAS_HEROI for e in loja["catalogEntries"]]
        return sorted({m[1].strip() for m in nomes if m})
    except Exception as e:
        print("nao li a loja do evento:", e)
        return []


# a unica arte de corpo inteiro que existe e de outro visual da skin: melhor sem ela do que errada
ARTE_ERRADA = ("subzero_zenith", "lynx_kassandra")


def arte_do_heroi(nome):
    """Arte salva em arte/stw/personagens; heroi novo e baixado na hora. None se nao houver."""
    if apelido(nome) in ARTE_ERRADA:
        return None
    caminho = os.path.join(PASTA_HEROIS, apelido(nome) + ".webp")
    if os.path.exists(caminho):
        return Image.open(caminho).convert("RGBA")
    try:
        busca = urllib.parse.urlencode({"name": SKIN_DO_HEROI.get(nome, nome), "type": "outfit",
                                        "language": "pt-BR", "searchLanguage": "en"})
        dados = json.loads(abrir(urllib.request.Request(
            "https://fortnite-api.com/v2/cosmetics/br/search?" + busca, headers=UA), 30, 1).decode())["data"]
        img = Image.open(io.BytesIO(abrir(urllib.request.Request(dados["images"]["featured"], headers=UA), 40, 2)))
        img = img.convert("RGBA")
        return img.crop(img.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())
    except Exception:
        return None


def cores_da_arte(img):
    """Cor media das partes coloridas, para um heroi que ainda nao tem cores escolhidas."""
    pontos = [(r, g, b) for r, g, b, a in img.resize((64, 64)).getdata() if a > 200 and max(r, g, b) - min(r, g, b) > 40]
    if not pontos:
        return ((100, 118, 142), (28, 34, 50))
    media = [sum(c) / len(pontos) for c in zip(*pontos)]
    k = 170 / max(media)
    return (tuple(int(c * k) for c in media), tuple(int(c * k * 0.35) for c in media))


def intercalar_por_cor(nomes):
    """Reordena os herois para que vizinhos na lista tenham cores bem diferentes (matiz oposto):
    ordena pelo matiz e alterna a primeira metade com a segunda. Sem cor conhecida, vai para o fim."""
    import colorsys

    def matiz(n):
        cor = (CORES_HEROI.get(apelido(n)) or (None,))[0]
        return colorsys.rgb_to_hsv(*(c / 255 for c in cor))[0] if cor else None

    com = sorted((n for n in nomes if matiz(n) is not None), key=matiz)
    sem = [n for n in nomes if matiz(n) is None]
    dist = lambda x, y: min(abs(matiz(x) - matiz(y)), 1 - abs(matiz(x) - matiz(y)))
    saida = com[:1]
    resto = com[1:]
    while resto:                                         # sempre o mais diferente do anterior
        prox = max(resto, key=lambda n: (dist(saida[-1], n), n))
        saida.append(prox)
        resto.remove(prox)
    return saida + sem


def usar_heroi(data):
    """Um heroi por dia entre os que estao a venda; todas as imagens do dia saem nas cores dele."""
    salvos = [f[:-5] for f in os.listdir(PASTA_HEROIS) if f.endswith(".webp")] if os.path.isdir(PASTA_HEROIS) else []
    nomes = herois_a_venda() or sorted(salvos)
    if not nomes:
        return
    dia = datetime.strptime(data, "%d/%m/%y").toordinal()
    # primeiro os que ja tem arte salva; os demais so sao procurados se a temporada trouxe nomes novos
    conhecidos = [n for n in nomes if apelido(n) in salvos]
    novos = [n for n in nomes if apelido(n) not in salvos]
    conhecidos = intercalar_por_cor(conhecidos)         # dias seguidos nao repetem a cor
    ordem = conhecidos[dia % len(conhecidos):] + conhecidos[:dia % len(conhecidos)] if conhecidos else []
    if len(conhecidos) < 3:                              # loja trocada: os novos vem na frente
        ordem = novos + ordem
    for nome in ordem:
        img = arte_do_heroi(nome)
        if img:
            cores = CORES_HEROI.get(apelido(nome)) or cores_da_arte(img)
            TEMA.update(heroi=img, fundo=cores, quadro=tuple(int(c * 0.6) for c in cores[1]))
            print("heroi do dia:", nome)
            return


def cenario(im, data):
    """Fundo do Salve o Mundo (ceu de tempestade, cidade em ruinas e chao) nas cores do heroi do dia."""
    W, H = im.size
    claro, escuro = TEMA["fundo"]
    sorte = random.Random(data)
    tom = lambda cor, para, q: tuple(int(a + (b - a) * q) for a, b in zip(cor, para))

    def pintar(mascara, cor):
        camada = Image.new("RGBA", im.size, cor + (0,))
        camada.putalpha(mascara)
        im.alpha_composite(camada)

    def ruido(cols, lins):
        g = Image.frombytes("L", (cols, lins), bytes(sorte.randrange(256) for _ in range(cols * lins)))
        return g.resize((W, H), Image.BICUBIC)

    nuvens = ruido(4, 9)
    for cols, lins, peso in ((8, 18, 0.5), (17, 38, 0.27), (36, 80, 0.14), (80, 170, 0.07)):
        nuvens = Image.blend(nuvens, ruido(cols, lins), peso / (1 + peso))
    nuvens = nuvens.filter(ImageFilter.GaussianBlur(4))
    ceu = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, 255 - int(v * 1.9)))      # so em cima
    for ruim, cor, forca in ((nuvens, tom(claro, (255, 255, 255), 0.3), 0.55), (ImageOps.invert(nuvens), tom(escuro, (0, 0, 0), 0.3), 0.6)):
        pintar(ImageChops.multiply(ruim.point(lambda v: max(0, min(255, (v - 118) * 6))), ceu).point(lambda v: int(v * forca)), cor)

    for base, alto, cor, opaco in ((H - 75, 230, tom(escuro, claro, 0.3), 120), (H - 45, 145, tom(escuro, (0, 0, 0), 0.3), 200)):
        predios, janelas = Image.new("L", im.size), Image.new("L", im.size)
        d, j = ImageDraw.Draw(predios), ImageDraw.Draw(janelas)
        x = -20
        while x < W:
            larg, alt = sorte.randint(55, 120), sorte.randint(int(alto * 0.4), alto)
            topo = base - alt
            d.rectangle([x, topo, x + larg, base], fill=opaco)
            caixa = sorte.randint(14, max(15, larg - 24))          # casa de maquinas ou antena no telhado
            d.rectangle([x + 10, topo - 14, x + 10 + caixa // 2, topo], fill=opaco)
            if sorte.random() < 0.3:
                d.line([(x + larg - 16, topo), (x + larg - 16, topo - 40)], fill=opaco, width=3)
            if sorte.random() < 0.4:                               # canto desabado
                d.polygon([(x + larg - 30, topo), (x + larg + 1, topo), (x + larg + 1, topo + 34)], fill=0)
            for wx in range(x + 10, x + larg - 14, 20):
                for wy in range(int(topo) + 40, base - 16, 28):
                    if x > 560 and sorte.random() < 0.12:
                        j.rectangle([wx, wy, wx + 6, wy + 9], fill=120)
            x += larg + sorte.randint(-6, 22)
        d.rectangle([0, base, W, H], fill=opaco)
        pintar(predios, cor)
        pintar(janelas, DESTAQUE)

    nevoa = Image.new("L", im.size)
    ImageDraw.Draw(nevoa).ellipse([560, H - 150, 1180, H + 40], fill=110)
    pintar(nevoa.filter(ImageFilter.GaussianBlur(40)), tom(claro, (255, 255, 255), 0.3))


def pagina_materiais(linhas, data, titulo="MATERIAIS 4X OU MAIS"):
    """Lista compacta (mapa, material, 4x/5x, missao e Poder) com um personagem do lado direito."""
    titulos, anterior = [], None
    for l in linhas:
        t = titulo_mapa(l)
        titulos.append("" if t == anterior else t)
        anterior = t
    topo, linha, faixas = TOPO, MAT_LINHA, sum(1 for t in titulos if t)
    if QUADRO:                                            # Instagram: linhas e letras crescem ate preencher
        linha = min(124, int((QUADRO - topo - 24) / (len(linhas) + faixas * MAT_TITULO / MAT_LINHA)))
    z = min(1.2, linha / MAT_LINHA)                       # letra para de crescer antes de bater no Poder
    u = lambda v: int(round(v * z))
    usado = topo + len(linhas) * linha + faixas * u(MAT_TITULO) + 14
    H = max(usado, QUADRO or 900)
    im = fundo_azul(W, H, topo, 730, 0.84)
    topos, y = [], topo + min((H - usado) // 2, 30) * bool(QUADRO)
    dentro = (linha - u(MAT_LINHA)) // 2                  # centraliza o texto no quadro mais alto
    for t in titulos:
        y += u(MAT_TITULO) if t else 0
        topos.append(y)
        y += linha
    if TEMA["fundo"] and not TEMA.get("arte"):
        cenario(im, data)
    if TEMA["heroi"] is not None and not TEMA.get("arte"):   # heroi do dia (a arte ja tem personagens)
        arte = ImageOps.contain(TEMA["heroi"], (500, H - topo + 30), Image.LANCZOS)
        # centraliza o corpo no espaco livre (a sombra do chao e transparente e nao conta)
        corpo = arte.getchannel("A").crop((0, 0, arte.width, int(arte.height * 0.8))).point(lambda v: 255 if v > 200 else 0)
        esq, _, dir_, _ = corpo.getbbox() or (0, 0, arte.width, 0)
        x, ya = 915 - (esq + dir_) // 2, H - arte.height + 10
        marca.sombra_de(im, arte, x, ya)
        im.alpha_composite(arte, (x, ya))
    quadros_vidro(im, [(30, y, 700, linha - 6) for y in topos], u(14), 195)
    cabecalho(im, titulo, DESTAQUE, data)
    d = ImageDraw.Draw(im)
    for l, t, y in zip(linhas, titulos, topos):
        if t:
            fim = texto_leve(d, 44, y - u(19), t.title(), letra("Medium", u(23)), DESTAQUE) + 14
            d.rounded_rectangle([fim, y - u(19) - 1, 730, y - u(19) + 1], 1, fill=DESTAQUE)
        y += dentro
        ic = icone(l["icone"], u(44))
        if ic:
            im.alpha_composite(ic, (48, y + u(9)))
            d = ImageDraw.Draw(im)
        vezes, nome = l["nome"].split(" ", 1)
        tx = 68 + u(44)
        x2 = texto_leve(d, tx, y + u(18), nome, letra("SemiBold", u(27)), "white") + u(10)
        d.rounded_rectangle([x2, y + u(6), x2 + u(38), y + u(30)], u(12), fill=DESTAQUE)
        d.text((x2 + u(19), y + u(18)), vezes, font=letra("SemiBold", u(19)), fill=marca.MARINHO, anchor="mm")
        xm, simbolo = tx, icone(l["tipo_id"], u(23))
        if simbolo:
            im.alpha_composite(simbolo, (tx, y + u(33)))
            d = ImageDraw.Draw(im)
            xm = tx + u(30)
        d.text((xm, y + u(46)), MISSOES.get(l["missao"], l["missao"]), font=letra("Medium", u(22)), fill=marca.GELO, anchor="lm")
        texto_leve(d, 708, y + u(22), str(l["power"]), letra("SemiBold", u(32)), DESTAQUE, "rm")
        d.text((708, y + u(48)), "PODER", font=letra("Medium", u(17)), fill=marca.GELO, anchor="rm")
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", **({"quality": 97, "subsampling": 0} if QUADRO else {"quality": 92}))
    return buf.getvalue()


def paginas_materiais(linhas, data):
    """Divide em paginas parecidas; elas vao juntas, em album."""
    n = math.ceil(len(linhas) / MAT_POR_PAGINA)
    por = math.ceil(len(linhas) / n) if n else 0
    titulo = frase_total("materiais", linhas).upper() if linhas else ""
    return [pagina_materiais(linhas[i * por:(i + 1) * por], data, titulo) for i in range(n)][:10]


ALT_LINHA, VAO_LINHA = 96, 8        # linha compacta das listas


def dividir(linhas):
    """Paginas de tamanho parecido (nunca sobra uma linha sozinha)."""
    if not linhas:
        return []
    cabem = ((QUADRO or ALTURA_MAX) - TOPO - 24 + VAO_LINHA) // (ALT_LINHA + VAO_LINHA)
    n = math.ceil(len(linhas) / cabem)
    por, resto = divmod(len(linhas), n)
    saida, i = [], 0
    for k in range(n):
        j = i + por + (k < resto)
        saida.append(linhas[i:j])
        i = j
    return saida


def cortar(d, texto, peso, tam, limite):
    """Diminui a letra ate o texto caber."""
    while d.textlength(texto, font=letra(peso, tam)) > limite and tam > 18:
        tam -= 1
    return letra(peso, tam)


def heroi_do_placar(im, data, y0):
    """Cenario e heroi do dia (da cintura para cima, passando por tras da 1a linha), no canto direito."""
    if TEMA.get("arte"):
        lado = Image.new("L", (W, 1))
        lado.putdata([int(150 * max(0, 1 - x / 720)) for x in range(W)])
        sombra = Image.new("RGBA", (W, max(1, y0 - TOPO)), (6, 12, 45, 0))
        alto = Image.linear_gradient("L").resize(sombra.size).point(lambda v: min(255, v * 4, (255 - v) * 4))
        sombra.putalpha(ImageChops.multiply(lado.resize(sombra.size), alto))
        im.alpha_composite(sombra, (0, TOPO))
        return
    if TEMA["fundo"]:
        cenario(im, data)
    if TEMA["heroi"] is None:
        return
    visivel = y0 + 30 - TOPO
    arte = TEMA["heroi"].crop(TEMA["heroi"].getchannel("A").point(lambda v: 255 if v > 200 else 0).getbbox())
    e = min(visivel * 1.55 / arte.height, 700 / arte.width)
    arte = arte.resize((round(arte.width * e), round(arte.height * e)), Image.LANCZOS)
    arte = arte.crop((0, 0, arte.width, min(arte.height, visivel)))
    x, ya = min(790 - arte.width // 2, W - arte.width), y0 + 30 - arte.height
    marca.sombra_de(im, arte, x, ya)
    im.alpha_composite(arte, (x, ya))


RECOMPENSA = {"sobreviventes": ("sobrevivente", "sobreviventes"), "herois": ("herói", "heróis"),
              "projetos_lendarios": ("projeto", "projetos"),
              "defensores": ("defensor", "defensores")}


def frase_total(chave, linhas):
    """O total da categoria por extenso: "5 heróis lendários", "50 V-Bucks"."""
    if chave == "vbucks":
        return f"{sum(l['vbucks'] for l in linhas)} V-Bucks"
    if chave == "materiais":
        return f"{len(linhas)} " + ("material" if len(linhas) == 1 else "materiais") + " 4x ou mais"
    lendarios = sum(l["qtd"] for l in linhas if not l["mitico"])
    miticos = sum(l["qtd"] for l in linhas if l["mitico"])
    um, varios = RECOMPENSA[chave]
    um_m, varios_m = ("líder mítico", "líderes míticos") if chave == "sobreviventes" else (f"{um} mítico", f"{varios} míticos")
    if not lendarios:
        return f"{miticos} " + (um_m if miticos == 1 else varios_m)
    texto = f"{lendarios} " + (f"{um} lendário" if lendarios == 1 else f"{varios} lendários")
    if not miticos:
        return texto
    lider = chave == "sobreviventes"
    return texto + f" + {miticos} " + (("líder mítico" if miticos == 1 else "líderes míticos") if lider
                                       else ("mítico" if miticos == 1 else "míticos"))


def retrato_redondo(id_, tam, cor):
    """Retrato do heroi ou defensor inteiro dentro do circulo, com o aro por cima (nada vaza para fora)."""
    foto = icone(id_, tam * 4)
    if foto is None:
        return None
    t = tam * 4                                     # desenha grande e reduz: sem serrilhado
    disco = Image.new("RGBA", (t, t))
    ImageDraw.Draw(disco).ellipse([0, 0, t - 1, t - 1], fill=(92, 100, 140, 255))
    disco.alpha_composite(foto)
    mascara = Image.new("L", (t, t))
    ImageDraw.Draw(mascara).ellipse([0, 0, t - 1, t - 1], fill=255)
    disco.putalpha(ImageChops.multiply(disco.getchannel("A"), mascara))
    ImageDraw.Draw(disco).ellipse([0, 0, t - 1, t - 1], outline=cor + (255,), width=13)
    return disco.resize((tam, tam), Image.LANCZOS)


def pagina_lista(linhas, data, chave, titulo, todas=None):
    """V-Bucks, sobreviventes e herois: uma linha por recompensa. No Instagram, quando ha poucas linhas,
    sobra espaco para o total bem grande com o heroi do dia ao lado."""
    n, todas = len(linhas), todas or linhas                  # o total e sempre o da categoria inteira
    total = sum(l["vbucks" if chave == "vbucks" else "qtd"] for l in todas)
    grande = bool(QUADRO) and n <= 5
    alt, vao = ((130, 12) if n <= 4 else (112, 10)) if grande else (104, 10) if n <= 7 else (ALT_LINHA, VAO_LINHA)
    if QUADRO and not grande:                             # Instagram: a sobra vira altura das linhas
        alt = min(130, (QUADRO - TOPO - 24 - (n - 1) * vao) // n)
    bloco = n * alt + (n - 1) * vao
    y0 = QUADRO - 40 - bloco if grande else TOPO
    H = QUADRO or y0 + bloco + 24
    if y0 + bloco > H:
        raise ValueError("linhas demais para uma imagem")
    im = fundo_azul(W, H, y0)
    if grande:
        heroi_do_placar(im, data, y0)
    topos = [y0 + i * (alt + vao) for i in range(n)]
    camada = Image.new("RGBA", im.size)
    dc = ImageDraw.Draw(camada)
    for l, y in zip(linhas, topos):
        caixa = [30, y, W - 30, y + alt]
        if l["mitico"]:
            dc.rounded_rectangle(caixa, 20, fill=MITICO_FUNDO, outline=BORDA_MITICO, width=4)
        else:
            dc.rounded_rectangle(caixa, 20, fill=TEMA["quadro"] + (TEMA.get("alfa", 205),), outline=(255, 255, 255, 40), width=2)
    im.alpha_composite(camada)
    cabecalho(im, titulo if grande else frase_total(chave, todas).upper(), DESTAQUE, data)
    d = ImageDraw.Draw(im)

    def colar(ic, x, y):
        nonlocal d
        if ic:
            im.alpha_composite(ic, (x, y))
            d = ImageDraw.Draw(im)

    def moeda(x, y, t):
        ic = icone_vbucks(t)
        if ic:
            colar(ic, x, y)
        else:
            moeda_vbucks(d, x, y, t)

    if grande:                                            # placar grande
        cy = (TOPO + y0) // 2
        texto_leve(d, 60, cy - 175 if chave != "vbucks" else cy - 165, "TOTAL DO DIA", letra("SemiBold", 40), "white")
        if chave == "vbucks":
            missoes = len({(l["mapa"], l["power"], l["missao"]) for l in todas})
            moeda(56, cy - 50, 120)
            texto_leve(d, 196, cy + 8, str(total), anton(170), DESTAQUE)
            texto_leve(d, 60, cy + 140, "V-BUCKS", anton(76), marca.CIANO)
            texto_leve(d, 60, cy + 215, f"em {missoes} " + ("missão" if missoes == 1 else "missões"),
                       letra("Medium", 32), "white")
        else:                                             # "5 / DEFENSORES / LENDÁRIOS"
            texto_leve(d, 60, cy - 20, str(total), anton(170), DESTAQUE)
            um, varios = RECOMPENSA[chave]
            texto_leve(d, 60, cy + 105, (um if total == 1 else varios).upper(), anton(68), marca.CIANO)
            tipo = "NO TOTAL" if any(l["mitico"] for l in todas) else "LENDÁRIO" if total == 1 else "LENDÁRIOS"
            texto_leve(d, 60, cy + 180, tipo, anton(68), "white")

    for l, y in zip(linhas, topos):
        meio, mitico = y + alt // 2, l["mitico"]
        cor = marca.CIANO if chave == "vbucks" else BORDA_MITICO if mitico else BORDA_LENDARIO
        d.rounded_rectangle([30, y + 20, 39, y + alt - 20], 4, fill=cor)
        variante = l.get("variant", "")
        if chave == "vbucks":
            moeda(52, meio - 40, 80)
            d.text((220, meio - 12), str(l["vbucks"]), font=anton(56), fill="white", anchor="mm")
            d.text((220, meio + 32), "V-BUCKS", font=letra("SemiBold", 20), fill=marca.CIANO, anchor="mm")
            sep, tx = 306, 334
        else:
            if variante.startswith("WorkerBasic"):
                colar(foto_sobrevivente(82), 52, meio - 41)
            else:
                colar(retrato_redondo(l["icone"], 88, cor), 48, meio - 44)
            d.text((192, meio), f"{l['qtd']}x", font=anton(46), anchor="mm",
                   fill=DESTAQUE if l["qtd"] > 1 and not mitico else "white")
            sep, tx = 248, 274
        d.rounded_rectangle([sep, y + 20, sep + 2, y + alt - 20], 1, fill=(150, 175, 220))
        limite = W - 200 - tx
        missao = MISSOES.get(l["missao"], l["missao"])
        mapa = titulo_mapa(l).title()
        premio = re.sub(r"^\d+x ", "", l["nome"])
        simbolo = icone(l["tipo_id"], 40)
        x = tx
        if chave in ("herois", "defensores", "projetos_lendarios"):   # nome em cima, missao e mapa embaixo
            sub_x = tx
            colar(icone(l["tipo_id"], 30), tx, meio + 9)
            if simbolo:
                sub_x += 38
            tipo = ("Armadilha" if l.get("categoria") == "armadilha" else "Arma") if chave == "projetos_lendarios" \
                else "Herói" if variante.startswith("HID_") else ""
            partes = [(tipo, (255, 176, 80)), (missao, marca.GELO), (mapa, DESTAQUE)]
            cheio = premio
        else:
            colar(simbolo, tx, meio - 38)
            if simbolo:
                x += 50
            sub_x = tx
            partes = [(mapa, DESTAQUE)]
            if chave == "sobreviventes":
                partes.append((premio, "white" if mitico else (255, 176, 80)))
            cheio = missao
        folga = 140 if mitico else 0
        f = cortar(d, cheio, "SemiBold", 34, limite - (x - tx) - folga)
        fim = texto_leve(d, x, meio - 18, cheio, f, "white")
        if mitico:
            etiqueta_mitico(d, int(fim) + 16, meio - 34, 32)
        partes = [p for p in partes if p[0]]
        fs = cortar(d, "  •  ".join(p[0] for p in partes), "Medium", 27, limite - (sub_x - tx))
        for k, (texto, cor_texto) in enumerate(partes):
            if k:
                sub_x = texto_leve(d, sub_x, meio + 25, "  •  ", fs, marca.GELO)
            sub_x = texto_leve(d, sub_x, meio + 25, texto, fs, "white" if mitico else cor_texto)
        d.text((W - 68, meio - 12), str(l["power"]), font=letra("SemiBold", 48),
               fill="white" if mitico else DESTAQUE, anchor="rm")
        d.text((W - 68, meio + 30), "PODER", font=letra("Medium", 22), fill=marca.GELO, anchor="rm")
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", **({"quality": 97, "subsampling": 0} if QUADRO else {"quality": 92}))
    return buf.getvalue()


def imagens(grupos, data):
    """Um post por categoria com conteudo (categoria grande vira album)."""
    saida = []
    for chave, titulo, cor in GRUPOS:
        linhas = grupos[chave]
        if chave == "materiais":
            if linhas:
                saida.append(paginas_materiais(linhas, data))       # lista = album
            continue
        partes = []
        for parte in dividir(linhas):
            try:
                if os.environ.get("ARTE_ANTIGA"):
                    raise RuntimeError("arte antiga pedida")
                partes.append(pagina_lista(parte, data, chave, titulo, linhas))
            except Exception as e:
                print("tela nova falhou (uso a antiga):", repr(e))
                partes.append(desenhar(parte, data, titulo, cor, chave))
        if partes:                              # cada categoria e um post; com mais de uma pagina, vai em album
            saida.append(partes)
    return saida[:10]


def texto_missao(nome):
    """'Fight Category 1 Storm' -> 'enfrente a tempestade categoria 1'; as demais em minusculas."""
    m = re.match(r"Fight Category (\d) Storm", nome)
    return f"enfrente a tempestade categoria {m[1]}" if m else MISSOES.get(nome, nome).lower()


SITE_URL = "https://lourivaloficial.github.io/ALERTA-STW/alertas/"
DICA_APP = f'📱 Filtre as missões no <a href="{SITE_URL}?origem=telegram">Radar STW</a> e instale o app no celular'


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
    titulos = {"vbucks": f"Alerta de V-Bucks {MOEDA}", "sobreviventes": "🧍 Alerta de sobreviventes",
               "projetos_lendarios": "🔫 Alerta de projetos lendários",
               "herois": "🦸 Alerta de heróis", "defensores": "🛡️ Alerta de defensores",
               "materiais": "Alerta de materiais 4x ou mais"}
    saida = [f"<b>📋 Resumo dos alertas {data[:5]}</b>"]
    for chave, _, _ in GRUPOS:
        linhas = grupos[chave]                        # um post por categoria, uma legenda
        if linhas:
            if chave == "vbucks":
                saida.append(legenda(titulos[chave], data, [linha_legenda(l) for l in linhas]))
            else:                                     # com o total: "Alerta de 5 heróis lendários"
                inicio = icones_materiais(linhas) if chave == "materiais" else titulos[chave].split(" ")[0] + " "
                saida.append(f"<b>{inicio}Alerta de {frase_total(chave, linhas)} {data[:5]}</b>")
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
             item("Heróis lendários", "herois", lendario("HID_"), BORDA_LENDARIO),
             item("Defensores lendários", "defensores", lendario("DID_"), BORDA_LENDARIO),
             item("Projetos lendários", "projetos_lendarios", lambda l: True, BORDA_LENDARIO),
             item("Missões 4x materiais", "materiais", lambda l: True, marca.CIANO)]
    return [i for i in itens if i[1] or i[0] == "V-Bucks"]


def resumo(grupos, data, n160=0):
    """Placar do resumo: o numero vem primeiro. No Instagram, o total de lendarios e o heroi do dia em cima."""
    try:
        if os.environ.get("ARTE_ANTIGA"):
            raise RuntimeError("arte antiga pedida")
        return resumo_novo(grupos, data, n160)
    except Exception as e:
        print("resumo novo falhou (uso o antigo):", repr(e))
        return resumo_antigo(grupos, data)


def resumo_novo(grupos, data, n160):
    itens = contagem(grupos)
    if n160:
        icone160 = grupos["sobreviventes"] or grupos["herois"] or grupos["defensores"] or grupos["materiais"]
        itens.append(("Missões 160 de Twine", n160, DESTAQUE, "160", icone160[0] if icone160 else None))
    n = len(itens)
    grande = bool(QUADRO) and n <= 6
    alt, vao = (100, 10) if grande else (112, 10)
    if QUADRO and not grande:
        alt = min(150, (QUADRO - TOPO - 24 - (n - 1) * vao) // n)
    bloco = n * alt + (n - 1) * vao
    y0 = QUADRO - 40 - bloco if grande else TOPO
    H = QUADRO or y0 + bloco + 24
    im = fundo_azul(W, H, y0)
    if grande:
        heroi_do_placar(im, data, y0)
    topos = [y0 + k * (alt + vao) for k in range(n)]
    camada = Image.new("RGBA", im.size)
    dc = ImageDraw.Draw(camada)
    for (_, _, _, _, l), y in zip(itens, topos):
        caixa = [30, y, W - 30, y + alt]
        if l and l["mitico"] and itens[topos.index(y)][3] != "160":
            dc.rounded_rectangle(caixa, 20, fill=MITICO_FUNDO, outline=BORDA_MITICO, width=4)
        else:
            dc.rounded_rectangle(caixa, 20, fill=TEMA["quadro"] + (TEMA.get("alfa", 205),), outline=(255, 255, 255, 40), width=2)
    im.alpha_composite(camada)
    cabecalho(im, "RESUMO DOS ALERTAS", DESTAQUE, data)
    d = ImageDraw.Draw(im)
    if grande:
        cy = (TOPO + y0) // 2
        lendarios = sum(l["qtd"] for k in ("sobreviventes", "herois", "defensores") for l in grupos[k])
        mitico = any(l["mitico"] for k in ("sobreviventes", "herois", "defensores") for l in grupos[k])
        texto_leve(d, 60, cy - 165, "ALERTAS DO DIA", letra("SemiBold", 40), "white")
        texto_leve(d, 60, cy + 8, str(lendarios), anton(170), DESTAQUE)
        texto_leve(d, 60, cy + 140, "NO TOTAL" if mitico else "LENDÁRIOS", anton(76), marca.CIANO)
    for (rotulo, total, cor, chave, l), y in zip(itens, topos):
        meio = y + alt // 2
        d.rounded_rectangle([30, y + 20, 39, y + alt - 20], 4, fill=DESTAQUE if chave in ("vbucks", "160") else cor)
        if total:
            d.text((150, meio), str(total), font=anton(68), anchor="mm",
                   fill="white" if chave != "vbucks" else DESTAQUE)
        else:
            d.text((150, meio), "0", font=anton(68), fill=marca.APAGADO, anchor="mm")
        d.rounded_rectangle([250, y + 20, 252, y + alt - 20], 1, fill=(150, 175, 220))
        ic = None
        if chave == "vbucks":
            ic = icone_vbucks(80)
        elif chave == "160":
            ic = icone(l["tipo_id"], 72) if l else None
        elif l and l.get("variant", "").startswith("WorkerBasic"):
            ic = foto_sobrevivente(82)
        ic = ic or (icone(l["icone"], 80) if l else None)
        if ic:
            im.alpha_composite(ic, (318 - ic.width // 2, meio - ic.height // 2))
            d = ImageDraw.Draw(im)
        elif chave == "vbucks":
            moeda_vbucks(d, 278, meio - 40, 80)
        escrever_nome(d, 390, meio, rotulo, W - 450, 40)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", **({"quality": 97, "subsampling": 0} if QUADRO else {"quality": 92}))
    return buf.getvalue()


def resumo_antigo(grupos, data):
    itens = contagem(grupos)
    passo = min(212, (QUADRO - TOPO - 30) // len(itens)) if QUADRO else 144
    u = lambda v: int(round(v * passo / 144))
    H = TOPO + len(itens) * passo + 24
    topo = TOPO + max(0, QUADRO - H) // 2
    H = max(H, QUADRO)
    im = fundo_azul(W, H)
    quadros_vidro(im, [(30, topo + k * passo, W - 60, u(132)) for k in range(len(itens))], u(26))
    cabecalho(im, "RESUMO DOS ALERTAS", DESTAQUE, data)
    d = ImageDraw.Draw(im)
    y = topo
    for rotulo, total, cor, chave, linha in itens:
        mitico = bool(linha and linha["mitico"])
        if mitico:
            d.rounded_rectangle([30, y, W - 30, y + u(132)], u(26), fill=MITICO_FUNDO)
        d.rounded_rectangle([30, y + u(26), 39, y + u(106)], 4, fill=cor)
        ic = None
        if chave == "vbucks":
            ic = icone_vbucks(u(104))
        elif linha and linha.get("variant", "").startswith("WorkerBasic"):
            ic = foto_sobrevivente(u(104))
        ic = ic or (icone(linha["icone"], u(104)) if linha else None)
        if ic:
            im.alpha_composite(ic, (64, y + u(14)))
        elif chave == "vbucks":
            moeda_vbucks(d, 68, y + u(18), u(96))
        d = ImageDraw.Draw(im)
        escrever_nome(d, 92 + u(104), y + u(66), rotulo, W - u(104) - 312, u(36))
        d.text((W - 70, y + u(66)), str(total) if total else "nenhum", font=letra("SemiBold", u(56 if total else 32)),
               fill="white" if mitico else DESTAQUE if total else marca.APAGADO, anchor="rm")
        y += passo
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", **({"quality": 97, "subsampling": 0} if QUADRO else {"quality": 92}))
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


ENVIADOS = []                    # numeros das mensagens enviadas neste lote (para apagar o lote anterior depois)
ESTADO_MSGS = "estado/alertas_msgs.json"


def guardar_ids(resposta):
    try:
        r = json.loads(resposta.decode())["result"]
        ENVIADOS.extend(m["message_id"] for m in (r if isinstance(r, list) else [r]))
    except Exception as e:
        print("nao guardei o numero da mensagem (tudo bem):", e)


def apagar_lote_anterior():
    """Depois de postar o lote novo, apaga o do dia anterior: a sala fica sempre so com o ultimo.
    Mexe SO em numeros anotados (deleteMessage apaga por numero: nao toca outras salas): os do proprio robo e os
    de membros que o privado.py anotou na sala Alertas (autorizado pelo dono em 19/12). Mostra no log quantas
    apagou; as do robo que falharem por rede ficam para a proxima."""
    try:
        antigos = json.load(open(ESTADO_MSGS)).get("ids", [])
    except (OSError, ValueError):
        antigos = []
    # mensagens de MEMBROS na sala (anotadas pelo privado.py): so as anteriores ao lote novo
    try:
        membros = json.load(open("estado/alertas_membros.json")).get("ids", [])
    except (OSError, ValueError):
        membros = []
    try:
        feitos_m = json.load(open(ESTADO_MSGS)).get("membros_apagados", [])
    except (OSError, ValueError):
        feitos_m = []
    try:                                           # mensagens fixadas da sala (robos/fixar_topicos.py): nunca apagar
        fixadas = {v["id"] for v in json.load(open("estado/fixadas.json", encoding="utf-8")).values()}
    except (OSError, ValueError, KeyError, TypeError):
        fixadas = set()
    antigos = [m for m in antigos if m not in fixadas]
    membros = [m for m in membros if m not in fixadas]
    corte = min(ENVIADOS) if ENVIADOS else 0
    de_membros = [m for m in membros if m < corte and m not in feitos_m]
    apagadas, apagadas_m, ja_sumiam, pendentes, membros_ok = 0, 0, 0, [], []
    for mid in antigos + de_membros:
        try:
            req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/deleteMessage",
                                         data=json.dumps({"chat_id": TELEGRAM_CHAT_ID, "message_id": mid}).encode(),
                                         headers={"Content-Type": "application/json"})
            abrir(req, 30)
            if mid in de_membros:
                membros_ok.append(mid)
                apagadas_m += 1
            else:
                apagadas += 1
        except Exception as e:
            motivo = str(e)
            if "400" in motivo:                       # "message to delete not found": ja foi apagada
                ja_sumiam += 1
                if mid in de_membros:
                    membros_ok.append(mid)
            elif mid not in de_membros:
                pendentes.append(mid)
            print("nao consegui apagar", mid, "(tudo bem):", e)
    print(f"LIMPEZA DA SALA ALERTAS: {apagadas} mensagem(ns) do robo e {apagadas_m} de membros apagada(s) "
          f"({len(de_membros)} de membros estavam anotadas); {ja_sumiam} ja tinham sumido, "
          f"{len(pendentes)} do robo ficam para a proxima; lote novo guardado: {len(ENVIADOS)} mensagem(ns). "
          f"Sobrou alerta velho conhecido: {'SIM ' + str(pendentes) if pendentes else 'nao'}.")
    if ENVIADOS:
        json.dump({"ids": pendentes + list(ENVIADOS), "membros_apagados": (feitos_m + membros_ok)[-500:]},
                  open(ESTADO_MSGS, "w"))


def enviar_foto(jpg, silencioso=False, texto=""):
    b = uuid.uuid4().hex
    campos = {"chat_id": TELEGRAM_CHAT_ID, **marca.fio(TOPICO, TELEGRAM_CHAT_ID),
              "disable_notification": "true" if silencioso else "false"}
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
        guardar_ids(abrir(req, 120))
    except urllib.error.HTTPError as e:
        if e.code != 400 or "<tg-emoji" not in texto:
            raise
        print("Telegram recusou o emoji animado; enviando o comum")
        enviar_foto(jpg, silencioso, re.sub(r"</?tg-emoji[^>]*>", "", texto))


def enviar_album(jpgs, silencioso=False, texto=""):
    """Varias paginas numa postagem so (a legenda fica na primeira)."""
    b = uuid.uuid4().hex
    midia = [{"type": "photo", "media": f"attach://f{i}"} for i in range(len(jpgs))]
    texto = marca.emojis(texto)
    if texto:
        midia[0].update(caption=texto, parse_mode="HTML")
    campos = {"chat_id": TELEGRAM_CHAT_ID, **marca.fio(TOPICO, TELEGRAM_CHAT_ID),
              "disable_notification": "true" if silencioso else "false",
              "media": json.dumps(midia)}
    corpo = b""
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for i, jpg in enumerate(jpgs):
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="f{i}"; filename="m{i}.jpg"\r\n'
                  f'Content-Type: image/jpeg\r\n\r\n').encode() + jpg + b"\r\n"
    corpo += f"--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMediaGroup", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        guardar_ids(abrir(req, 120))
    except urllib.error.HTTPError as e:
        if e.code != 400 or "<tg-emoji" not in texto:
            raise
        enviar_album(jpgs, silencioso, re.sub(r"</?tg-emoji[^>]*>", "", texto))


def enviar(jpg, silencioso=False, texto=""):
    if not isinstance(jpg, list):
        enviar_foto(jpg, silencioso, texto)
    elif len(jpg) == 1:
        enviar_foto(jpg[0], silencioso, texto)
    else:
        enviar_album(jpg, silencioso, texto)


def escolher_lote(msgs, ultimo):
    """Mensagens novas postadas ate 15 min antes da mais nova."""
    t_novo = datetime.fromisoformat(msgs[-1]["timestamp"])
    return [m for m in msgs if int(m["id"]) > ultimo and
            (t_novo - datetime.fromisoformat(m["timestamp"])).total_seconds() < 900]


def ler_lote(lote):
    return ler_missoes([e["description"] for m in lote for e in m["embeds"] if e.get("description")])


def contar_160(mundo):
    try:
        import twine160
        return len(twine160.missoes_160(mundo))
    except Exception as e:
        print("sem a contagem das 160:", e)
        return 0


def montar(grupos, data, mundo=None):
    """Imagens e legendas na ordem de envio: V-Bucks, sobreviventes, herois e o resumo por ultimo."""
    usar_heroi(data)
    usar_fundo(data)
    jpgs = imagens(grupos, data) + [resumo(grupos, data, contar_160(mundo) if mundo else 0)]
    textos = legendas(grupos, data)
    return jpgs, textos[1:] + textos[:1]


def extra_160(mundo, data):
    """(imagem, legenda) das missoes 160 de Twine; se algo falhar, os alertas vao sem ela."""
    try:
        import twine160                                   # ele usa este modulo, por isso o import aqui
        jpg = twine160.imagem(mundo, data)
        return (jpg, twine160.legenda(data)) if jpg else None
    except Exception as e:
        print("sem a imagem das 160:", e)
        return None


def avisar_dono(texto, chave=None):
    """Aviso so no privado do dono; falhar aqui nao atrapalha os alertas."""
    if aviso.ja_foi(texto, chave):
        print("aviso ja mandado hoje:", texto); return
    try:
        def api(metodo, corpo):
            req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{metodo}",
                                         data=json.dumps(corpo).encode(), headers={"Content-Type": "application/json"})
            return json.loads(urllib.request.urlopen(req, timeout=30).read())["result"]
        dono = next(a["user"]["id"] for a in api("getChatAdministrators", {"chat_id": TELEGRAM_CHAT_ID})
                    if a["status"] == "creator")
        api("sendMessage", {"chat_id": dono, "text": texto})
        aviso.anotar(texto, chave)
    except Exception as e:
        print("nao consegui avisar o dono:", e)


def enviar_lote(uni, marcar, mundo=None):
    """Desenha e envia; marcar() grava o estado logo apos o primeiro envio (evita repetir)."""
    data = datetime.now(timezone.utc).strftime("%d/%m/%y")   # mesma data que a loja usa (padrao do jogo, UTC)
    grupos = separar(uni)
    jpgs, textos = montar(grupos, data, mundo)
    extra = extra_160(mundo, data) if mundo else None
    if extra:                                     # logo antes do resumo, que fecha o lote
        jpgs.insert(len(jpgs) - 1, extra[0])
        textos.insert(len(textos) - 1, extra[1])
    try:                                          # capa e banner do codigo, os mesmos do Instagram
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
        import instagram_alertas as ig
        jpgs.insert(0, ig.capa(data, grupos=grupos))
        textos.insert(0, f"Alertas do Salve o Mundo {data[:5]}\n\n{DICA_APP}")
        jpgs.append(ig.saida(data, rodape="Usou o código? Manda o print aqui no grupo   •   #EpicPartner"))
        textos.append("Código de criador: lorivas\n\n" + DICA_APP)
    except Exception as e:
        print("sem capa e banner do codigo (segue sem eles):", repr(e))
    ENVIADOS.clear()
    enviar(jpgs[0], texto=textos[0])              # so a primeira toca o celular
    marcar()
    for j, t in zip(jpgs[1:], textos[1:]):
        try:
            enviar(j, silencioso=True, texto=t)
        except Exception as e:
            print("nao consegui enviar uma das imagens:", e)
    apagar_lote_anterior()
    print("enviado:", len(uni), "missoes,", len(jpgs), "imagens")
    try:                                          # tudo o que foi ao Telegram tambem fica no Drive
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
        import entrega
        entrega.guardar(("Lorivas", "Alertas Salve o Mundo", f"{datetime.now(timezone.utc):%d-%m-%Y}", "Telegram"),
                        [(f"{i:02d}.jpg", j) for i, j in enumerate(jpgs, 1)],
                        "\n\n".join(entrega.limpo(t) for t in textos))
    except Exception as e:
        print("ATENCAO: alertas nao foram para o Drive:", repr(e))
    if epic.PROJETOS_SEM_CADASTRO:
        faltam = sorted(set(epic.PROJETOS_SEM_CADASTRO))
        avisar_dono("⚠️ Alertas de " + data[:5] + ": projeto lendário que não está no cadastro, ficou FORA da arte "
                    "(não invento nome): " + ", ".join(faltam) + ". Rodar: python ferramentas/gerar_dados_stw.py projetos")
    if SEM_FOTO:
        avisar_dono("⚠️ Alertas de " + data[:5] + ": líder mítico SEM foto (saiu com o selo LÍDER, não com a silhueta): "
                    + ", ".join(SEM_FOTO) + ". Preciso do retrato desse líder em arte/stw/fotos.")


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
    enviar_lote(uni, lambda: open(ESTADO_EPIC, "w").write(ate), mundo)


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
    jpgs, textos = montar(grupos, data, dados if isinstance(dados, dict) else None)
    for i, j in enumerate(x for item in jpgs for x in (item if isinstance(item, list) else [item])):
        open(os.path.join(pasta, f"alertas_{i}.jpg"), "wb").write(j)
        print(f"alertas_{i}.jpg", Image.open(io.BytesIO(j)).size)
    print([(i[0], i[1]) for i in contagem(grupos)])
    for t in textos:
        print("\n" + t, f"\n[{len(t)} caracteres]")


if __name__ == "__main__":
    sys.modules["alertas"] = sys.modules[__name__]
    if len(sys.argv) > 2 and sys.argv[1] == "teste":      # teste arquivo.json [pasta]
        testar(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ".")
    elif epic.credenciais():                             # com o login da Epic, nao usa o Discord
        main_epic()
    else:
        main()
