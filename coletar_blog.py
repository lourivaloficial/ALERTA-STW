import json, os, urllib.request, urllib.error
from datetime import datetime, timezone

# TESTE: descobre de onde da para pegar as secoes da loja ANTES das 21h. NAO envia nada ao grupo.
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept": "application/json, */*;q=0.8"}
FONTES = {
    "epic_shop_sections": "https://fortnitecontent-website-prod07.ol.epicgames.com/content/api/pages/fortnite-game/shop-sections",
    "epic_pagina_jogo": "https://fortnitecontent-website-prod07.ol.epicgames.com/content/api/pages/fortnite-game",
    "fortniteapi_loja": "https://fortnite-api.com/v2/shop?language=pt-BR",
    "fortniteapi_novos": "https://fortnite-api.com/v2/cosmetics/new?language=pt-BR",
}


def achar_secoes(o, acc):
    if isinstance(o, dict):
        if "sectionId" in o:
            acc.append(o)
        for v in o.values():
            achar_secoes(v, acc)
    elif isinstance(o, list):
        for v in o:
            achar_secoes(v, acc)


print("agora (UTC):", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), "| Brasilia = UTC-3")
os.makedirs("debug_blog", exist_ok=True)
for nome, url in FONTES.items():
    try:
        req = urllib.request.Request(url, headers=UA)
        corpo = urllib.request.urlopen(req, timeout=60).read()
        with open(f"debug_blog/{nome}.json", "wb") as f:
            f.write(corpo[:900000])
        print(f"\n{nome}: OK | {len(corpo)} bytes")
        dados = json.loads(corpo.decode("utf-8", "replace"))
        if isinstance(dados, dict):
            print("   chaves:", list(dados.keys())[:12])
            for k in ("_title", "_activeDate", "lastModified", "_suggestedPrefetch"):
                if k in dados:
                    print("  ", k, "=", str(dados[k])[:90])
        secs = []
        achar_secoes(dados, secs)
        if secs:
            print(f"   {len(secs)} secoes (sectionId):")
            for s in secs[:60]:
                print("     -", s.get("sectionId"), "|", s.get("sectionDisplayName") or s.get("displayName"), "| prioridade", s.get("landingPriority"))
        d = dados.get("data") if isinstance(dados, dict) else None
        if isinstance(d, dict):
            print("   data.date =", d.get("date"), "| data.hash =", d.get("hash"), "| entradas:", len(d.get("entries") or []))
            if d.get("items") is not None:
                print("   itens novos:", len(d.get("items") or []), "| build:", d.get("build"))
    except urllib.error.HTTPError as e:
        print(f"\n{nome}: ERRO HTTP {e.code}")
    except Exception as e:
        print(f"\n{nome}: ERRO {e}")
