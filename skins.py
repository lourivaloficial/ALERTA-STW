def renderizar(skins):
    logo = logo_pequena()
    imagens = {}
    for s in skins:
        im = s.get("images") or {}
        imagens[s["id"]] = baixar(im.get("icon") or im.get("featured") or im.get("smallIcon"))
    jpgs = []
    n = (len(skins) + POR_IMAGEM - 1) // POR_IMAGEM
    for i in range(n):
        titulo = "VAZOU! SKINS NOVAS" + (f"  ({i + 1}/{n})" if n > 1 else "")
        jpgs.append(pagina(skins[i * POR_IMAGEM:(i + 1) * POR_IMAGEM], imagens, logo, titulo))
    # depois da grade: uma imagem grande (corpo inteiro) por skin, as mais raras primeiro
    ordem = ["icon", "marvel", "dc", "starwars", "gaminglegends", "frozen", "lava", "dark", "shadow", "slurp",
             "mythic", "legendary", "epic", "rare", "uncommon", "common"]
    def peso(s):
        r = (s.get("rarity") or {}).get("value")
        return ordem.index(r) if r in ordem else len(ordem)
    for s in sorted(skins, key=peso)[:max(0, 10 - len(jpgs))]:
        im = s.get("images") or {}
        jpgs.append(destaque(s, baixar(im.get("featured") or im.get("icon")), logo))
    return jpgs
