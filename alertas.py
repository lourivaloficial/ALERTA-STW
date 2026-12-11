import urllib.error, io, json, os, re, sys, time, uuid, urllib.request
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps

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
        if not os.environ.get("SEM_ICONES"):
            try:
                req = urllib.request.Request(f"https://cdn.discordapp.com/emojis/{id_}.png?size=64", headers=UA)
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


S = 1.28  # escala: imagem final com 1280 px de largura


def k(v):
    return int(round(v * S))


def moeda_vbucks(d, x, y, t):
    d.ellipse([x, y, x + t, y + t], fill=(70, 150, 255), outline=(210, 235, 255), width=k(2))
    d.text((x + t / 2, y + t / 2), "V", font=fonte(True, int(t * 0.6)), fill="white", anchor="mm")


def cor_heroi(r):
    v = r.get("variant", "")
    if "_UR_" in v:
        return (255, 215, 60)
    if "Manager" in v:
        return (170, 110, 235)
    if "_SR_" in v:
        return (245, 150, 40)
    return (90, 160, 235)


def carregar_logo(altura):
    try:
        lg = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")).convert("RGBA")
        return lg.resize((int(lg.width * altura / lg.height), altura), Image.LANCZOS)
    except Exception:
        return None


def fundo_roxo(W, H):
    g = Image.radial_gradient("L").resize((W, H), Image.BICUBIC)
    return ImageOps.colorize(g, (88, 50, 165), (24, 14, 48)).convert("RGBA")


def desenhar(uni, data, vbucks=0, titulo="ALERTAS NO SALVE O MUNDO"):
    W, pad, rh = k(1000), k(24), k(112)
    logo = carregar_logo(k(140))
    cab = k(160) if logo else k(136)
    H = pad * 2 + cab + len(uni) * (rh + k(10))
    im = fundo_roxo(W, H)
    d = ImageDraw.Draw(im)
    if logo:
        im.alpha_composite(logo, (pad, pad))
        tx = pad + logo.width + k(26)
        d.text((tx, pad + k(10)), titulo, font=fonte(True, k(30)), fill="white")
        d.text((tx, pad + k(56)), data, font=fonte(False, k(18)), fill=(200, 195, 235))
        d.text((tx, pad + k(86)), "USE O CÓDIGO LORIVAS", font=fonte(True, k(20)), fill=(255, 200, 40))
        vy = pad + k(100)
    else:
        d.text((pad, pad), "USE O CÓDIGO LORIVAS", font=fonte(True, k(22)), fill=(255, 200, 40))
        d.text((pad, pad + k(40)), titulo, font=fonte(True, k(32)), fill="white")
        d.text((pad, pad + k(86)), data, font=fonte(False, k(18)), fill=(200, 195, 235))
        vy = pad + k(40)
    if vbucks:
        txt = f"{vbucks:,}".replace(",", ".") + " V-Bucks"
        w = int(d.textlength(txt, font=fonte(True, k(24)))) + k(64)
        d.rounded_rectangle([W - pad - w, vy, W - pad, vy + k(50)], k(14), fill=(58, 38, 126),
                            outline=(70, 150, 255), width=k(2))
        moeda_vbucks(d, W - pad - w + k(10), vy + k(9), k(32))
        d.text((W - pad - w + k(50), vy + k(25)), txt, font=fonte(True, k(24)), fill="white", anchor="lm")
    y = pad + cab
    for m in uni:
        tem_vb = any(r["tipo"] == "recurso" and eh_vbucks(r["nome"]) for r in m["rec"])
        if tem_vb:
            d.rounded_rectangle([pad, y, W - pad, y + rh], k(14), fill=(58, 38, 126), outline=(70, 150, 255), width=k(3))
            d.rounded_rectangle([pad, y + k(10), pad + k(7), y + rh - k(10)], k(3), fill=(70, 150, 255))
        else:
            d.rounded_rectangle([pad, y, W - pad, y + rh], k(14), fill=(58, 38, 126))
        d.rounded_rectangle([pad + k(10), y + k(14), pad + k(112), y + rh - k(14)], k(10), fill=(255, 200, 40))
        d.text((pad + k(61), y + rh // 2), str(m["power"]), font=fonte(True, k(30)), fill=(30, 20, 10), anchor="mm")
        x = pad + k(128)
        ic = icone(m["tipo_id"], k(40))
        if ic:
            im.alpha_composite(ic, (x, y + k(8)))
        x += k(50)
        d.text((x, y + k(12)), MISSOES.get(m["nome"], m["nome"]), font=fonte(True, k(26)), fill="white")
        xe = W - pad - k(14)
        for e in reversed(m["extras"]):
            txt = ("×" + e["qtd"]) if e["qtd"] else ""
            w = d.textlength(txt, font=fonte(False, k(16)))
            xe -= int(w) + k(30) + k(8)
            ie = icone(e["icone"], k(28))
            if ie:
                im.alpha_composite(ie, (xe, y + k(12)))
            else:
                d.rounded_rectangle([xe, y + k(14), xe + k(24), y + k(38)], k(5), fill=(110, 100, 150))
            d.text((xe + k(32), y + k(26)), txt, font=fonte(False, k(16)), fill=(210, 210, 235), anchor="lm")
        x = pad + k(128)
        yc = y + k(58)
        for r in m["rec"]:
            if r["tipo"] == "heroi":
                t = NOMES.get(r["nome"], r["nome"]) + (f" x{r['qtd']}" if r["qtd"] > 1 else "")
                borda = cor_heroi(r)
            else:
                t = "x" + str(r["qtd"]) if r["qtd"] else ""
                borda = (120, 100, 185)
            w = int(d.textlength(t, font=fonte(False, k(19)))) + k(58)
            d.rounded_rectangle([x, yc, x + w, yc + k(42)], k(12), fill=(92, 66, 168), outline=borda, width=k(2))
            ir = icone(r["icone"], k(32))
            if ir:
                im.alpha_composite(ir, (x + k(8), yc + k(5)))
            elif r["tipo"] == "recurso" and eh_vbucks(r["nome"]):
                moeda_vbucks(d, x + k(8), yc + k(5), k(32))
            else:
                d.rounded_rectangle([x + k(8), yc + k(8), x + k(34), yc + k(34)], k(6), fill=borda)
            d.text((x + k(46), yc + k(21)), t, font=fonte(False, k(19)), fill="white", anchor="lm")
            x += w + k(10)
        y += rh + k(10)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "PNG")
    return buf.getvalue()


def legenda(c, data):
    return (f"⛈️ Alertas no Salve o Mundo | {data}\n"
            f"💎 V-Bucks: {c['vbucks']}\n"
            f"🧍 Sobreviventes lendários: {c['sobrev']}\n"
            f"👑 Líderes míticos: {c['miticos']}\n"
            f"🛡️ Defensores lendários: {c['defensores']}\n"
            f"🦸 Heróis lendários: {c['herois']}")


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


def enviar_foto(png, texto):
    b = uuid.uuid4().hex
    corpo = b""
    for k, v in (("chat_id", TELEGRAM_CHAT_ID), ("caption", texto)):
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    corpo += (f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="alertas.png"\r\n'
              f'Content-Type: image/png\r\n\r\n').encode() + png + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    abrir(req, 60)


def main():
    ultimo = int(open(ESTADO).read().strip() or 0) if os.path.exists(ESTADO) else 0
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
    # lote = mensagens postadas até 15 min antes da mais nova
    t_novo = datetime.fromisoformat(novo["timestamp"])
    lote = [m for m in msgs if int(m["id"]) > ultimo and
            (t_novo - datetime.fromisoformat(m["timestamp"])).total_seconds() < 900]
    descr = [e["description"] for m in lote for e in m["embeds"] if e.get("description")]
    uni = ler_missoes(descr)
    if not uni:
        print("nenhuma missao encontrada"); return
    data = datetime.now(timezone.utc).strftime("%d/%m/%y")   # mesma data que a loja usa (padrao do jogo, UTC)
    c = contar(uni)
    enviar_foto(desenhar(uni, data, c["vbucks"]), legenda(c, data))
    open(ESTADO, "w").write(novo["id"])          # salva logo apos o primeiro envio (evita repetir se algo falhar depois)
    so_vb = [m for m in uni if any(r["tipo"] == "recurso" and eh_vbucks(r["nome"]) for r in m["rec"])]
    if so_vb:
        try:
            enviar_foto(desenhar(so_vb, data, c["vbucks"], "ALERTAS DE V-BUCKS"),
                        f"💎 Alertas de V-Bucks | {data}\nTotal de hoje: {c['vbucks']} V-Bucks")
        except Exception as e:
            print("nao consegui enviar a imagem de V-Bucks:", e)
    open(ESTADO, "w").write(novo["id"])
    print("enviado:", len(uni), "missoes")


def timedelta_br():
    from datetime import timedelta
    return timedelta(hours=-3)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "teste":
        os.environ["SEM_ICONES"] = "1"
        txt = open(sys.argv[2]).read()
        uni = ler_missoes([txt])
        open("teste.png", "wb").write(desenhar(uni, "TESTE"))
        print(legenda(contar(uni), "TESTE")); print(len(uni), "missoes")
    else:
        main()
