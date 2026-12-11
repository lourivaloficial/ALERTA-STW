import json, os, re, urllib.request, urllib.error

# Testa feeds de noticias. NAO envia nada ao grupo: so mostra no log o que cada site devolve.
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept": "application/rss+xml, application/xml, text/xml, */*;q=0.8"}
FONTES = {
    "criticalhits_br": "https://criticalhits.com.br/feed/",
    "criticalhits_fortnite": "https://criticalhits.com.br/tag/fortnite/feed/",
    "fortniteinsider": "https://fortniteinsider.com/feed/",
    "beebom_fortnite": "https://beebom.com/tag/fortnite/feed/",
    "vgc": "https://www.videogameschronicle.com/feed/",
    "theclick": "https://www.theclick.gg/feed/",
    "dexerto_fortnite": "https://www.dexerto.com/fortnite/feed/",
    "reddit_fortniteleaks": "https://www.reddit.com/r/FortNiteBR/new/.rss",
}

os.makedirs("debug_blog", exist_ok=True)
for nome, url in FONTES.items():
    try:
        req = urllib.request.Request(url, headers=UA)
        resp = urllib.request.urlopen(req, timeout=60)
        corpo = resp.read()
        texto = corpo.decode("utf-8", "replace")
        with open(f"debug_blog/{nome}.xml", "wb") as f:
            f.write(corpo[:400000])
        titulos = re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", texto, re.S)[1:6]
        print(f"{nome}: OK | {len(corpo)} bytes | {texto.count('<item>') + texto.count('<entry>')} itens")
        for t in titulos:
            print("     -", t.strip()[:90])
    except urllib.error.HTTPError as e:
        print(f"{nome}: ERRO HTTP {e.code}")
    except Exception as e:
        print(f"{nome}: ERRO {e}")
