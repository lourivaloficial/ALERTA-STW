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
    "Eliminate and Collect": "Elimine e Colete", "Destroy the Encampments": "Destrua Agrupamentos",
}
NOMES = {
    "Survivor": "Sobrevivente", "Lead Explorer": "Explorador Líder", "Lead Soldier": "Soldado Líder",
    "Assault Defender": "Defensor Assalto", "Pistol Defender": "Defensor Pistola",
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
             for m in uni for r in m["rec"] if r["tipo"] == "recurso" and re.search(r"mtx|vbuck", r["nome"], re.I))
    return {
        "vbucks": vb,
        "sobrev": soma(lambda r: "WorkerBasic_SR" in r["variant"] or ("Worker" in r["variant"] and "_SR_" in r["variant"])),
        "miticos": soma(lambda r: "Manager" in r["variant"] and "_UR_" in r["variant"]),
        "defensores": soma(lambda r: r["variant"].startswith("DID_") and "_SR_" in r["variant"]),
        "herois": soma(lambda r: r["variant"].startswith("HID_")
