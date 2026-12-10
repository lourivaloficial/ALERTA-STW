import json, os, urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0 (alertas-lorivas)"}
ENDPOINTS = {
    "noticias": "https://fortnite-api.com/v2/news?language=pt-BR",
    "noticias_br": "https://fortnite-api.com/v2/news/br?language=pt-BR",
    "cosmeticos_novos": "https://fortnite-api.com/v2/cosmetics/new?language=pt-BR",
    "mapa": "https://fortnite-api.com/v1/map?language=pt-BR",
    "playlists": "https://fortnite-api.com/v1/playlists?language=pt-BR",
}

os.makedirs("debug", exist_ok=True)
for nome, url in ENDPOINTS.items():
    try:
        req = urllib.request.Request(url, headers=UA)
        corpo = urllib.request.urlopen(req, timeout=60).read().decode()
        dados = json.loads(corpo)
        with open(f"debug/{nome}.json", "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
        print(f"{nome}: ok | {len(corpo)} bytes")
    except urllib.error.HTTPError as e:
        print(f"{nome}: ERRO HTTP {e.code} em {url}")
    except Exception as e:
        print(f"{nome}: ERRO {e}")
