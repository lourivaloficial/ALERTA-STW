import json, os, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; alertas-stw/1.0)"}
canal = os.environ.get("DISCORD_CHANNEL_ID", "")
token = os.environ.get("DISCORD_TOKEN", "")

os.makedirs("debug", exist_ok=True)

# 1) Mensagens do Discord, inteiras (o token NAO e salvo)
try:
    req = urllib.request.Request(
        f"https://discord.com/api/v10/channels/{canal}/messages?limit=10",
        headers={"User-Agent": "DiscordBot (alertas-stw, 1.0)", "Authorization": f"Bot {token}"})
    msgs = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
    json.dump(msgs, open("debug/discord.json", "w"), ensure_ascii=False, indent=1)
    print("discord ok:", len(msgs), "mensagens")
except Exception as e:
    print("discord falhou:", e)

# 2) Pagina do SlurpDB
try:
    req = urllib.request.Request("https://slurpdb.com/fortnite/stw/world-info", headers=UA)
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    open("debug/slurpdb.html", "w", encoding="utf-8").write(html)
    print("slurpdb ok:", len(html), "caracteres")
except Exception as e:
    print("slurpdb falhou:", e)
