import io, json, os, re, sys, time, uuid, urllib.request
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont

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


def eh_vbucks(nome):
    return bool(re.search(r"mtx|vbuck", nome, re.I))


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


def moeda_vbucks(d, x, y, t):
    d.ellipse([x, y, x + t, y + t], fill=(70, 150, 255), outline=(210, 235, 255), width=2)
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


def desenhar(uni, data, vbucks=0):
    W, pad, rh = 1000, 24, 112
    H = pad * 2 + 96 + len(uni) * (rh + 10)
    im = Image.new("RGBA", (W, H), (30, 24, 50, 255))
    d = ImageDraw.Draw(im)
    d.text((pad, pad), "ALERTAS NO SALVE O MUNDO", font=fonte(True, 32), fill="white")
    d.text((pad, pad + 46), data, font=fonte(False, 18), fill=(190, 190, 220))
    if vbucks:
        txt = f"{vbucks:,}".replace(",", ".") + " V-Bucks"
        w = int(d.textlength(txt, font=fonte(True, 24))) + 64
        d.rounded_rectangle([W - pad - w, pad, W - pad, pad + 50], 14, fill=(52, 42, 84), outline=(70, 150, 255), width=2)
        moeda_vbucks(d, W - pad - w + 10, pad + 9, 32)
        d.text((W - pad - w + 50, pad + 25), txt, font=fonte(True, 24), fill="white", anchor="lm")
    y = pad + 90
    for m in uni:
        d.rounded_rectangle([pad, y, W - pad, y + rh], 14, fill=(52, 42, 84))
        d.rounded_rectangle([pad + 10, y + 14, pad + 112, y + rh - 14], 10, fill=(255, 200, 40))
        d.text((pad + 61, y + rh // 2), str(m["power"]), font=fonte(True, 30), fill=(30, 20, 10), anchor="mm")
        x = pad + 128
        ic = icone(m["tipo_id"], 40)
        if ic:
            im.alpha_composite(ic, (x, y + 8))
        x += 50
        d.text((x, y + 12), MISSOES.get(m["nome"], m["nome"]), font=fonte(True, 26), fill="white")
        xe = W - pad - 14
        for e in reversed(m["extras"]):
            txt = ("×" + e["qtd"]) if e["qtd"] else ""
            w = d.textlength(txt, font=fonte(False, 16))
            xe -= int(w) + 30 + 8
            ie = icone(e["icone"], 28)
            if ie:
                im.alpha_composite(ie, (xe, y + 12))
            else:
                d.rounded_rectangle([xe, y + 14, xe + 24, y + 38], 5, fill=(110, 100, 150))
            d.text((xe + 32, y + 26), txt, font=fonte(False, 16), fill=(210, 210, 235), anchor="lm")
        x = pad + 128
        yc = y + 58
        for r in m["rec"]:
            if r["tipo"] == "heroi":
                t = NOMES.get(r["nome"], r["nome"]) + (f" x{r['qtd']}" if r["qtd"] > 1 else "")
                borda = cor_heroi(r)
            else:
                t = "x" + str(r["qtd"]) if r["qtd"] else ""
                borda = (100, 90, 140)
            w = int(d.textlength(t, font=fonte(False, 19))) + 58
            d.rounded_rectangle([x, yc, x + w, yc + 42], 12, fill=(88, 74, 130), outline=borda, width=2)
            ir = icone(r["icone"], 32)
            if ir:
                im.alpha_composite(ir, (x + 8, yc + 5))
            elif r["tipo"] == "recurso" and eh_vbucks(r["nome"]):
                moeda_vbucks(d, x + 8, yc + 5, 32)
            else:
                d.rounded_rectangle([x + 8, yc + 8, x + 34, yc + 34], 6, fill=borda)
            d.text((x + 46, yc + 21), t, font=fonte(False, 19), fill="white", anchor="lm")
            x += w + 10
        y += rh + 10
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "PNG")
    return buf.getvalue()


def legenda(c, data):
    return (f"⛈️ Alertas no Salve o Mundo | {data}\n"
            f"💎 V-Bucks: {c['vbucks']}\n"
            f"🧍 Sobreviventes lendários: {c['sobrev']}\n"
            f"👑 Líderes míticos: {c['miticos']}\n"
            f"🛡️ Defensores lendários: {c['defensores']}\n"
            f"🦸 Heróis lendários: {c['herois']}\n\n"
            f"Considere usar o código lorivas ao comprar, vai ajudar muito #fortnite")


def http_json(url, dados=None, cab=None):
    req = urllib.request.Request(url, data=json.dumps(dados).encode() if dados is not None else None,
                                 headers={**UA, "Content-Type": "application/json", **(cab or {})})
    return json.loads(urllib.request.urlopen(req, timeout=30).read().decode())


def enviar_foto(png, texto):
    b = uuid.uuid4().hex
    corpo = b""
    for k, v in (("chat_id", TELEGRAM_CHAT_ID), ("caption", texto)):
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    corpo += (f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="alertas.png"\r\n'
              f'Content-Type: image/png\r\n\r\n').encode() + png + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto", data=corpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    urllib.request.urlopen(req, timeout=60).read()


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
    data = datetime.now(timezone.utc).astimezone(timezone(timedelta_br())).strftime("%d/%m/%y")
    c = contar(uni)
    enviar_foto(desenhar(uni, data, c["vbucks"]), legenda(c, data))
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
        c = contar(uni)
        open("teste.png", "wb").write(desenhar(uni, "TESTE", c["vbucks"]))
        print(legenda(c, "TESTE")); print(len(uni), "missoes")
    else:
        main()
