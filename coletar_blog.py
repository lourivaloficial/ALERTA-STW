import json, os, re, urllib.request, urllib.error

# Testa fontes de jogos gratis da Epic. NAO envia nada ao grupo: so mostra no log o que cada fonte devolve.
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept": "application/json, */*;q=0.8"}
FONTES = {
    "epic_gratis_br": "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=pt-BR&country=BR&allowCountries=BR",
    "epic_gratis_us": "https://store-site-backend-static-ipv4.ak.epicgames.com/freeGamesPromotions?locale=en-US&country=US&allowCountries=US",
    "gamerpower_epic": "https://www.gamerpower.com/api/giveaways?platform=epic-games-store&type=game",
}

os.makedirs("debug_blog", exist_ok=True)
for nome, url in FONTES.items():
    try:
        req = urllib.request.Request(url, headers=UA)
        resp = urllib.request.urlopen(req, timeout=60)
        corpo = resp.read()
        with open(f"debug_blog/{nome}.json", "wb") as f:
            f.write(corpo[:600000])
        print(f"{nome}: OK | {len(corpo)} bytes")
        dados = json.loads(corpo.decode("utf-8", "replace"))
        if isinstance(dados, list):                                   # gamerpower
            for g in dados[:6]:
                print("     -", (g.get("title") or "")[:70], "|", g.get("end_date"), "|", g.get("worth"))
        else:                                                         # epic
            for e in (((dados.get("data") or {}).get("Catalog") or {}).get("searchStore") or {}).get("elements", [])[:12]:
                promo = (e.get("promotions") or {})
                atual = promo.get("promotionalOffers") or []
                prox = promo.get("upcomingPromotionalOffers") or []
                tipo = "GRATIS AGORA" if atual else "PROXIMO" if prox else "-"
                preco = ((e.get("price") or {}).get("totalPrice") or {}).get("discountPrice")
                print("     -", tipo, "|", (e.get("title") or "")[:50], "| preco:", preco)
    except urllib.error.HTTPError as e:
        print(f"{nome}: ERRO HTTP {e.code}")
    except Exception as e:
        print(f"{nome}: ERRO {e}")
