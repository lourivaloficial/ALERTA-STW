import urllib.error, io, json, math, os, re, sys, time, uuid, urllib.request
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps
import epic
import marca

ESTADO_EPIC = "ultimo_epic.txt"
DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN", "")
DISCORD_CHANNEL_ID = os.environ.get("DISCORD_CHANNEL_ID", "")
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
ESTADO = "ultimo_id.txt"
UA = {"User-Agent": "DiscordBot (alertas-stw, 1.0)"}

MISSOES = {
    "Evacuate the Shelter": "Evacue o Abrigo", "Hunt the Titan": "Cace o Titã",
    "Repair the Shelter": "Repare o Abrigo", "Refuel the Homebase": "Reabasteça a Base Inicial",
    "Fight Category 1 Storm": "Atlas 1", "Fight Category 2 Storm": "Atlas 2",
    "Fight Category 3 Storm": "Atlas 3", "Fight Category 4 Storm": "Atlas 4",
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


PASTA = os.path.dirname(os.path.abspath(__file__))
W = 1080
POUCAS_LINHAS = 4                    # ate aqui as linhas saem maiores
TOPO = 230                           # altura do cabecalho
POR_IMAGEM = 9                       # linhas por imagem (assim o Telegram nao encolhe)
DESTAQUE = marca.DESTAQUE
MITICO_FUNDO = (184, 130, 0)            # dourado vivo do quadro mitico
BORDA_MITICO, BORDA_LENDARIO = (255, 222, 50), (255, 128, 20)
GRUPOS = (("vbucks", "V-BUCKS", marca.CIANO),
          ("sobreviventes", "SOBREVIVENTES", DESTAQUE),
          ("herois", "HERÓIS E DEFENSORES", DESTAQUE))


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


def separar(uni):
    """Uma linha por recompensa que interessa: V-Bucks e lendarios/miticos (raro e epico ficam de fora)."""
    grupos = {g[0]: [] for g in GRUPOS}
    for m in uni:
        for r in juntar_iguais(m["rec"]):
            linha = {"power": m["power"], "missao": m["nome"], "tipo_id": m["tipo_id"], "icone": r["icone"],
                     "mitico": False, "mapa": m.get("mapa", "")}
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
        linhas.sort(key=lambda x: (not x["mitico"], -x["power"]))      # miticos sempre no topo
    return grupos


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
        d.rounded_rectangle([x, 52, x + 5, 180], 2, fill=DESTAQUE)
        x += 34
    tam = 62
    while d.textlength(titulo, font=anton(tam)) > W - x - 30 and tam > 36:
        tam -= 2
    for desce, enche in ((6, marca.MARINHO), (0, cor)):       # contorno e sombra destacam o titulo
        d.text((x, 76 + desce), titulo, font=anton(tam), fill=enche, anchor="lm", stroke_width=5,
               stroke_fill=marca.MARINHO)
    d.text((x, 130), f"Salve o Mundo  •  {data}", font=poppins("Regular", 27), fill=marca.GELO, anchor="lm")
    f = poppins("SemiBold", 21)
    w = int(d.textlength("USE O CÓDIGO LORIVAS", font=f)) + 36
    d.rounded_rectangle([x, 152, x + w, 190], 19, fill=DESTAQUE)
    d.text((x + w / 2, 171), "USE O CÓDIGO LORIVAS", font=f, fill=marca.MARINHO, anchor="mm")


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
    z = 1.4 if len(linhas) <= POUCAS_LINHAS else 1.0       # poucas linhas: tudo maior

    def u(v):
        return int(round(v * z))
    grande = chave == "sobreviventes" and len(linhas) <= POUCAS_LINHAS     # mosaico bem visivel
    foto = 190 if grande else u(88)
    altura = foto + 24 if grande else u(104)
    meio = (altura - u(104)) // 2          # centraliza o texto na linha mais alta
    H = TOPO + len(linhas) * (altura + u(10)) + 24
    im = fundo_azul(W, H)
    marca.sombra_quadros(im, [(30, TOPO + k * (altura + u(10)), W - 60, altura) for k in range(len(linhas))], u(20))
    cabecalho(im, titulo, cor, data)
    d = ImageDraw.Draw(im)
    y = TOPO
    for l in linhas:
        caixa = [30, y, W - 30, y + altura]
        if l["mitico"]:
            d.rounded_rectangle(caixa, u(20), fill=MITICO_FUNDO, outline=BORDA_MITICO, width=4)
        else:
            d.rounded_rectangle(caixa, u(20), fill=marca.CARTAO_CLARO)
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
        if chave != "vbucks":           # moldura da foto: laranja = lendario, amarelo = mitico
            d.rounded_rectangle([49, fy - 3, 52 + foto + 3, fy + foto + 3], 10,
                                outline=BORDA_MITICO if l["mitico"] else BORDA_LENDARIO, width=5)
        tx = 52 + foto + 24
        ty = y + meio
        nome, tam = l["nome"], u(34)
        limite = W - 180 - tx - (u(122) if l["mitico"] and not grande else 0)
        while d.textlength(nome, font=poppins("SemiBold", tam)) > limite and tam > 22:
            tam -= 1
        fn = poppins("SemiBold", tam)
        vezes = re.match(r"\d+x ", nome)          # "2x " em amarelo
        x_nome = tx
        if vezes:
            d.text((tx, ty + u(34)), vezes[0], font=fn, fill=DESTAQUE, anchor="lm")
            x_nome += d.textlength(vezes[0], font=fn)
        d.text((x_nome, ty + u(34)), nome[len(vezes[0]) if vezes else 0:], font=fn, fill="white", anchor="lm")
        if l["mitico"]:
            # na linha grande a etiqueta vai acima do nome
            px, py = (tx, y + 14) if grande else (tx + int(d.textlength(nome, font=fn)) + 18, ty + u(16))
            etiqueta_mitico(d, px, py, u(30) if grande else u(36))
        xm = tx
        im_missao = icone(l["tipo_id"], u(42))
        if im_missao:
            im.alpha_composite(im_missao, (tx, ty + u(56)))
            d = ImageDraw.Draw(im)
            xm = tx + u(50)
        local = "  •  ".join(t for t in (MISSOES.get(l["missao"], l["missao"]), l["mapa"]) if t)
        tam_local = u(25)
        while d.textlength(local, font=poppins("Regular", tam_local)) > W - 180 - xm and tam_local > 18:
            tam_local -= 1
        d.text((xm, ty + u(77)), local, font=poppins("Regular", tam_local), fill=marca.GELO, anchor="lm")
        d.text((W - 100, ty + u(44)), str(l["power"]), font=anton(u(48)),
               fill="white" if l["mitico"] else DESTAQUE, anchor="mm")
        d.text((W - 100, ty + u(82)), "PODER", font=poppins("Medium", u(16)), fill=marca.GELO, anchor="mm")
        y += altura + u(10)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=92)
    return buf.getvalue()


def imagens(grupos, data):
    """Uma imagem por grupo com conteudo (grupo grande vira duas)."""
    saida = []
    for chave, titulo, cor in GRUPOS:
        linhas = grupos[chave]
        for i in range(0, len(linhas), POR_IMAGEM):
            saida.append(desenhar(linhas[i:i + POR_IMAGEM], data, titulo, cor, chave))
    return saida[:10]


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
             item("Heróis lendários", "herois", lendario("HID_"), BORDA_LENDARIO)]
    return [i for i in itens if i[1] or i[0] == "V-Bucks"]


def resumo(grupos, data):
    itens = contagem(grupos)
    H = TOPO + len(itens) * 144 + 24
    im = fundo_azul(W, H)
    marca.sombra_quadros(im, [(30, TOPO + k * 144, W - 60, 132) for k in range(len(itens))], 26)
    cabecalho(im, "RESUMO DOS ALERTAS", DESTAQUE, data)
    d = ImageDraw.Draw(im)
    y = TOPO
    for rotulo, total, cor, chave, linha in itens:
        mitico = bool(linha and linha["mitico"])
        d.rounded_rectangle([30, y, W - 30, y + 132], 26, fill=MITICO_FUNDO if mitico else marca.CARTAO_CLARO)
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
        d.text((196, y + 66), rotulo, font=poppins("SemiBold", 40), fill="white", anchor="lm")
        d.text((W - 70, y + 66), str(total) if total else "nenhum", font=anton(76 if total else 46),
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


def enviar_foto(jpg, silencioso=False):
    b = uuid.uuid4().hex
    campos = {"chat_id": TELEGRAM_CHAT_ID, "disable_notification": "true" if silencioso else "false"}
    corpo = b""
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    corpo += (f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="alertas.jpg"\r\n'
              f'Content-Type: image/jpeg\r\n\r\n').encode() + jpg + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    abrir(req, 120)


def escolher_lote(msgs, ultimo):
    """Mensagens novas postadas ate 15 min antes da mais nova."""
    t_novo = datetime.fromisoformat(msgs[-1]["timestamp"])
    return [m for m in msgs if int(m["id"]) > ultimo and
            (t_novo - datetime.fromisoformat(m["timestamp"])).total_seconds() < 900]


def ler_lote(lote):
    return ler_missoes([e["description"] for m in lote for e in m["embeds"] if e.get("description")])


def enviar_lote(uni, marcar):
    """Desenha e envia; marcar() grava o estado logo apos o primeiro envio (evita repetir)."""
    data = datetime.now(timezone.utc).strftime("%d/%m/%y")   # mesma data que a loja usa (padrao do jogo, UTC)
    grupos = separar(uni)
    jpgs = [resumo(grupos, data)] + imagens(grupos, data)
    enviar_foto(jpgs[0])                          # so a primeira toca o celular
    marcar()
    for j in jpgs[1:]:
        try:
            enviar_foto(j, silencioso=True)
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
    for i, j in enumerate([resumo(grupos, data)] + imagens(grupos, data)):
        open(os.path.join(pasta, f"alertas_{i}.jpg"), "wb").write(j)
        print(f"alertas_{i}.jpg", Image.open(io.BytesIO(j)).size)
    print([(i[0], i[1]) for i in contagem(grupos)])


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "teste":      # teste arquivo.json [pasta]
        testar(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ".")
    elif epic.credenciais():                             # com o login da Epic, nao usa o Discord
        main_epic()
    else:
        main()
