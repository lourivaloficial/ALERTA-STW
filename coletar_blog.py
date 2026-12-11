import json, os, urllib.request, urllib.error

# Testa fontes de noticias oficiais. NAO envia nada ao grupo: so salva o que cada site devolve.
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept": "application/json, text/html, application/xml;q=0.9, */*;q=0.8"}
FONTES = {
    "fortnite_blog_api_pt": "https://www.fortnite.com/api/blog/getPosts?category=&postsPerPage=20&offset=0&locale=pt-BR",
    "fortnite_blog_api_en": "https://www.fortnite.com/api/blog/getPosts?category=&postsPerPage=20&offset=0&locale=en-US",
    "fortnite_news_pagina": "https://www.fortnite.com/news?lang=pt-BR",
    "epic_blog_api": "https://www.epicgames.com/fortnite/api/blog/getPosts?category=&postsPerPage=20&offset=0&rootPageSlug=blog&locale=pt-BR",
    "epic_store_news": "https://store.epicgames.com/pt-BR/news",
    "epic_site_news": "https://www.epicgames.com/site/pt-BR/news",
    "epic_status": "https://status.epicgames.com/api/v2/summary.json",
}

os.makedirs("debug_blog", exist_ok=True)
for nome, url in FONTES.items():
    try:
        req = urllib.request.Request(url, headers=UA)
        resp = urllib.request.urlopen(req, timeout=60)
        corpo = resp.read()
        ext = "json" if "json" in (resp.headers.get("Content-Type") or "") else "html"
        with open(f"debug_blog/{nome}.{ext}", "wb") as f:
            f.write(corpo[:400000])
        print(f"{nome}: ok | HTTP {resp.status} | {len(corpo)} bytes | {resp.headers.get('Content-Type')}")
    except urllib.error.HTTPError as e:
        print(f"{nome}: ERRO HTTP {e.code} em {url}")
    except Exception as e:
        print(f"{nome}: ERRO {e}")
