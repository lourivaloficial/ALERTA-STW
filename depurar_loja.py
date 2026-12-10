import json, os, urllib.request

URL = "https://fortnite-api.com/v2/shop?language=pt-BR"

os.makedirs("debug", exist_ok=True)
try:
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (alertas-lorivas)"})
    bruto = urllib.request.urlopen(req, timeout=60).read().decode()
    open("debug/loja.json", "w", encoding="utf-8").write(bruto)
    d = json.loads(bruto)
    dados = d.get("data", {})
    entradas = dados.get("entries", [])
    print("loja ok | data:", dados.get("date"), "| entradas:", len(entradas))
    if entradas:
        print("campos da 1a entrada:", sorted(entradas[0].keys()))
except Exception as e:
    print("loja falhou:", e)
