"""Banners das colecoes que CHEGAM na proxima loja. Posta um album por dia, entre 19h40 e 21h (BRT)."""
import io, json, os, re, html, hashlib, urllib.request
from datetime import datetime, timedelta, timezone, date
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageOps, ImageFilter
import loja, marca

ESTADO = "estado/proxima_loja_estado.json"
URL_SECOES = "https://fortnitecontent-website-prod07.ol.epicgames.com/content/api/pages/fortnite-game/mp-item-shop?lang=pt-BR"
URL_ITENS = "https://fortnite-api.com/v2/cosmetics/br?language=pt-BR&responseFlags=4"
GENERICAS = {"clube fortnite e passes", "escolhas selecionadas", "os mais vendidos de hoje",
             "ofertas e pacotões especiais", "oferta de boas-vindas", "acessórios de veículo"}
W, H = 1280, 720
PREFERIDAS = {"Os Simpsons": ["Homer de Cuequinha", "Krusty, o Palhaço", "Moe Szyslak", "Coçadinha", "Bart Simpson"],
              "Family Guy": ["Lois Griffin", "Cleveland Brown", "O Frango Gigante"]}
CORES = {"Os Simpsons": ((150, 215, 255), (45, 140, 230)), "Typical Gamer": ((255, 170, 30), (215, 20, 30)),
         "Family Guy": ((0, 225, 255), (0, 75, 215)), "Loserfruit": ((255, 70, 170), (105, 20, 200))}
OUTRAS = [((0, 178, 250), (0, 62, 216)), ((255, 170, 30), (215, 20, 30)),
          ((255, 70, 170), (105, 20, 200)), ((60, 220, 150), (0, 110, 110))]


def ler_json(url):
    return json.loads(loja.abrir(urllib.request.Request(url, headers=loja.UA), 120).decode("utf-8"))


def secoes_novas(paginas, atuais, dia):
    """Secoes com inicio no dia da proxima loja que nao estao na loja atual."""
    nomes = []
    for s in paginas:
        nome = (s.get("displayName") or "").strip()
        if (nome and nome.lower() not in GENERICAS and nome not in atuais and nome not in [n for n, _ in nomes]
                and f'"startDate": "{dia}' in json.dumps(s)):
            fundo = ((s.get("metadata") or {}).get("background") or {}).get("customTexture")
            nomes.append((nome, fundo))
    return nomes


def skins(itens, nome):
    """Skins do conjunto que ja foram vendidas na loja (as de passe ficam de fora).
    Colecao sem skin (ex.: Bob Esponja): usa os ajudantes; sem eles, os outros itens."""
    quer = PREFERIDAS.get(nome, [])
    conjunto = [c for c in itens if ((c.get("set") or {}).get("value") or "").strip() == nome
                and c["images"].get("featured") and c.get("shopHistory")]
    for tipos in (("outfit",), ("sidekick",), ("pickaxe", "backpack", "shoe")):
        trajes = [c for c in conjunto if c["type"]["value"] in tipos]
        if trajes:
            break
    trajes.sort(key=lambda c: (quer.index(c["name"]) if c["name"] in quer else 99, -len(c["shopHistory"])))
    vistos, urls = set(), []
    for c in trajes:
        if c["name"] not in vistos:
            vistos.add(c["name"]); urls.append(c["images"]["featured"])
    return urls[:5]


def banner(nome, figs, textura, baixo=False):
    """baixo=True: ajudantes e itens (largos) ficam abaixo do nome, para ele aparecer inteiro."""
    cor1, cor2 = CORES.get(nome) or OUTRAS[int(hashlib.md5(nome.encode()).hexdigest(), 16) % len(OUTRAS)]
    g = Image.radial_gradient("L").resize((W * 2, H * 2)).crop((W // 2, H // 2, W // 2 + W, H // 2 + H))
    im = ImageOps.colorize(g, cor1, cor2).convert("RGBA")
    if nome == "Os Simpsons" and textura is not None:
        im = ImageOps.fit(textura.convert("RGBA"), (W, H), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    parceria = marca.logo_parceria(nome, 560, 230) if baixo else marca.logo_parceria(nome, 330, 190)
    tam = 200
    while d.textlength(nome.upper(), font=loja.fonte_titulo(tam)) > W - 620 and tam > 60:
        tam -= 4
    letras = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(letras).text((W // 2, 115), nome.upper(), font=loja.fonte_titulo(tam),
                                fill=(255, 255, 255, 255 if baixo else 140), anchor="mm")
    if parceria is None:
        im.alpha_composite(letras)

    figs = [f.crop(f.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()) for f in figs]
    base = {1: [1080], 2: [900, 975], 3: [850, 770, 770], 4: [820, 730, 730, 660],
            5: [800, 710, 710, 640, 640]}[len(figs)]
    comeco = 260 if baixo and parceria is not None else 215       # onde comecam as figuras largas
    if baixo:
        base = [H - comeco] * len(figs)
    pecas = []
    for f, a in zip(figs, base):
        larg = int(f.width * a / f.height)
        if larg > 620:                                  # personagem muito largo: limita
            a, larg = int(a * 620 / larg), 620
        pecas.append(f.resize((larg, a), Image.LANCZOS))
    xs, esq, dirr = [0], -pecas[0].width / 2, pecas[0].width / 2
    for i, p in enumerate(pecas[1:], 1):
        if i % 2:
            xs.append(dirr + p.width * 0.12); dirr += p.width * 0.55
        else:
            xs.append(esq - p.width * 0.12); esq -= p.width * 0.55
    ini = min(x - p.width / 2 for x, p in zip(xs, pecas))
    fim = max(x + p.width / 2 for x, p in zip(xs, pecas))
    aperto = min(1.0, (W + 40) / (fim - ini))
    meio = (ini + fim) / 2
    t = 80
    topos = [t, t if len(pecas) == 2 else t + 45, t + 45, t + 90, t + 90]
    grupo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for i in reversed(range(len(pecas))):
        p = pecas[i]
        y0 = comeco if baixo else topos[i] if len(pecas) > 1 else 40
        if y0 + p.height < H:                           # faltou altura: aumenta ate a borda de baixo
            p = p.resize((int(p.width * (H - y0) / p.height), H - y0), Image.LANCZOS)
        x0 = int(W // 2 + (xs[i] - meio) * aperto - p.width / 2)
        camada = Image.new("RGBA", (W, H), (0, 0, 0, 0)); camada.paste(p, (x0, y0))
        sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sombra.paste((0, 0, 25, 170), (0, 6), camada.getchannel("A"))
        grupo.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(16)))
        grupo.alpha_composite(camada)
    caixa = grupo.getchannel("A").point(lambda v: 255 if v > 200 else 0).getbbox()     # centraliza o que aparece
    deslocado = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    deslocado.paste(grupo, (W // 2 - (caixa[0] + caixa[2]) // 2, 0))
    im.alpha_composite(deslocado)

    if parceria is not None:                        # logo da colaboracao: no alto ao meio, ou no canto com skins
        x, y = ((W - parceria.width) // 2, 20) if baixo else (26, 22)
        marca.sombra_de(im, parceria, x, y)
        im.alpha_composite(parceria, (x, y))
    lg = marca.logo(230, 130)
    marca.sombra_de(im, lg, 22, H - lg.height - 22)
    im.alpha_composite(lg, (22, H - lg.height - 22))
    fn = Image.open(os.path.join(loja.PASTA, "fn_logo.png")).convert("RGBA")
    fn = fn.crop(fn.getbbox())
    fn = fn.resize((150, int(fn.height * 150 / fn.width)), Image.LANCZOS)
    preto = Image.new("RGBA", fn.size, (10, 10, 12, 255)); preto.putalpha(fn.getchannel("A"))
    im.alpha_composite(preto, (W - preto.width - 24, 22))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=92)
    return buf.getvalue()


def legenda(nomes, dia):
    data = date.fromisoformat(dia)
    lista = "\n".join(f"• {html.escape(n)}" for n in nomes)
    return (f"🛒 <b>Chegando na loja | {loja.MESES[data.month - 1]} {data.day}</b>\n\n{lista}\n\n"
            "A loja vira às 21h (horário de Brasília)\nCódigo de criador: <b>lorivas</b>")


def main():
    teste = os.environ.get("TESTE")                      # TESTE=pasta: so gera, nao envia
    agora = datetime.now(timezone.utc) - timedelta(hours=3)
    if not teste and not (19, 40) <= (agora.hour, agora.minute) <= (20, 59):
        print("fora do horario da proxima loja"); return
    atual = ler_json(loja.URL_LOJA)["data"]
    dia = (date.fromisoformat(atual["date"][:10]) + timedelta(days=1)).isoformat()
    try:
        if not teste and json.load(open(ESTADO)).get("date") == dia:
            print("proxima loja ja enviada"); return
    except (OSError, ValueError):
        pass
    atuais = {((e.get("layout") or {}).get("name") or "").strip() for e in atual["entries"]}
    novas = secoes_novas(ler_json(URL_SECOES)["shopData"]["sections"], atuais, dia)
    print("novas:", [n for n, _ in novas])
    if not novas:
        return
    itens = ler_json(URL_ITENS)["data"]
    imagens = []
    for nome, textura in novas:
        urls = skins(itens, nome)
        if not urls:
            continue
        with ThreadPoolExecutor(8) as ex:
            fundo, *figs = ex.map(loja.baixar, [textura] + urls)
        figs = [f for f in figs if f is not None]
        if figs:
            tem_skin = any(((c.get("set") or {}).get("value") or "").strip() == nome and c["type"]["value"] == "outfit"
                           for c in itens)
            imagens.append(banner(nome, figs, fundo, baixo=not tem_skin))
    imagens = imagens[:10]
    if not imagens:
        print("nenhuma colecao nova com skins"); return
    texto = legenda([n for n, _ in novas], dia)
    if teste:
        for i, b in enumerate(imagens, 1):
            open(os.path.join(teste, f"prox_{i}.jpg"), "wb").write(b)
        print(texto); return
    if len(imagens) > 1:
        ids = loja.enviar_album(imagens, texto)
    else:
        ids = [loja.enviar_foto(imagens[0], texto)]
    json.dump({"date": dia, "ids": ids}, open(ESTADO, "w"))
    print("proxima loja enviada:", len(imagens), "banners")


if __name__ == "__main__":
    main()
