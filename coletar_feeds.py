import os, re, urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept": "application/rss+xml, application/xml, text/html;q=0.9, */*;q=0.8"}
FONTES = {
    "fortnitenews_feed": "https://fortnitenews.com/feed",
    "fortniteintel_feed": "https://www.fortniteintel.com/feed/",
    "fortnite_site_news": "https://www.fortnite.com/news",
    "sportskeeda_upcoming": "https://sportskeeda.com/fortnite-item-shop/upcoming",
    "reddit_fortnitebr": "https://www.reddit.com/r/FortNiteBR/new/.rss",
}

os.makedirs("debug_feeds", exist_ok=True)
for nome, url in FONTES.items():
    try:
        req = urllib.request.Request(url, headers=UA)
        resp = urllib.request.urlopen(req, timeout=60)
        corpo = resp.read().decode("utf-8", errors="replace")
        with open(f"debug_feeds/{nome}.txt", "w", encoding="utf-8") as f:
            f.write(corpo[:400000])
        titulos = re.findall(r"<title[^>]*>(.*?)</title>", corpo, flags=re.S)[:4]
        print(f"{nome}: ok | HTTP {resp.status} | {len(corpo)} bytes | titulos: {[t.strip()[:70] for t in titulos]}")
    except urllib.error.HTTPError as e:
        print(f"{nome}: ERRO HTTP {e.code}")
    except Exception as e:
        print(f"{nome}: ERRO {e}")
