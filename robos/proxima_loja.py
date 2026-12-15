"""Colecoes que CHEGAM na proxima loja: uma arte 16:9 por colecao e a lista com o numero de abas.
Posta um album por dia, entre 19h40 e 21h (BRT). Teste sem enviar: TESTE=<pasta> python robos/proxima_loja.py
"""
import io, json, os, html, urllib.request
from datetime import datetime, timedelta, timezone, date

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import loja, marca
import loja_nova as arte

ESTADO = "estado/proxima_loja_estado.json"
URL_SECOES = arte.URL_SECOES
URL_ITENS = "https://fortnite-api.com/v2/cosmetics?language=pt-BR&responseFlags=4"
GENERICAS = {"clube fortnite e passes", "escolhas selecionadas", "os mais vendidos de hoje",
             "ofertas e pacotões especiais", "oferta de boas-vindas", "acessórios de veículo"}
# Colecoes que voltam sempre: a Epic nao diz antes os itens, entao cada uma tem um elenco fixo (ids).
ELENCO = {
    "lendas do inverno": ["CID_049_Athena_Commando_M_HolidayGingerbread", "CID_047_Athena_Commando_F_HolidayReindeer",
                          "CID_050_Athena_Commando_M_HolidayNutcracker", "CID_048_Athena_Commando_F_HolidayGingerbread",
                          "CID_046_Athena_Commando_F_HolidaySweater"],
    "vestiário do esquadrão das garotas": ["CID_527_Athena_Commando_F_StreetFashionRed", "CID_044_Athena_Commando_F_SciPop",
                                           "CID_069_Athena_Commando_F_PinkBear", "CID_397_Athena_Commando_F_TreasureHunterFashion",
                                           "CID_493_Athena_Commando_F_JurassicArchaeology"],
    "bombando no vestiário": ["CID_161_Athena_Commando_M_Drift", "CID_694_Athena_Commando_M_CatBurglar",
                              "CID_349_Athena_Commando_M_Banana", "CID_102_Athena_Commando_M_Raven",
                              "CID_315_Athena_Commando_M_TeriyakiFish"],
    "gestos icônicos": ["EID_TakeTheL", "EID_Floss", "EID_GoodVibes", "EID_BestMates"],
}
W, H = 1280, 720
LARGURA_NOME = 820
LIGACOES = {"DO", "DA", "DE", "DOS", "DAS", "NO", "NA"}


def ler_json(url):
    return json.loads(loja.abrir(urllib.request.Request(url, headers=loja.UA), 180).decode("utf-8"))


def inicios(o, out):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "startDate" and isinstance(v, str):
                out.add(v[:10])
            else:
                inicios(v, out)
    elif isinstance(o, list):
        for v in o:
            inicios(v, out)
    return out


def secoes_novas(paginas, dia):
    """Secoes que so comecam no dia da proxima loja: [(nome, abas, fundo)]."""
    out = []
    for s in paginas:
        nome = (s.get("displayName") or "").strip()
        datas = {x for x in inicios(s, set()) if x > "2023-01-01"}     # 2023-01-01 e data de enfeite da Epic
        if nome and nome.lower() not in GENERICAS and datas and min(datas) == dia and nome not in [n for n, _, _ in out]:
            md = s.get("metadata") or {}
            out.append((nome, len(md.get("offerGroups") or []), (md.get("background") or {}).get("customTexture")))
    return out


def figuras(nome, itens, atual):
    """Devolve (tipo, [urls]) da arte da colecao. tipo: "skins", "itens" ou "" (so o nome)."""
    br = itens.get("br") or []
    por_id = {c["id"]: c for c in br}
    alvo = marca.chave(nome)
    img = lambda c: (c.get("images") or {}).get("featured") or (c.get("images") or {}).get("icon")
    fixo = [por_id[i] for i in ELENCO.get(nome.lower(), []) if i in por_id]
    if fixo:
        return ("itens" if fixo[0]["type"]["value"] == "emote" else "skins"), [img(c) for c in fixo if img(c)]
    conjunto = sorted([c for c in br if c["type"]["value"] == "outfit" and img(c)
                       and marca.chave((c.get("set") or {}).get("value") or "") == alvo],
                      key=lambda c: c.get("added") or "", reverse=True)
    if conjunto:
        vistos, urls = set(), []
        for c in conjunto:
            if c["name"] not in vistos:
                vistos.add(c["name"])
                urls.append(img(c))
        return "skins", urls[:3]
    carros = [c for c in (itens.get("cars") or []) if marca.chave(c.get("name") or "") == alvo]
    if carros:
        im = carros[0].get("images") or {}
        return "itens", [im.get("large") or im.get("small")]
    urls = []
    for e in atual:                                    # colecao que ja esta na loja: usa o que esta nela
        if marca.chave(arte.secao(e)) != alvo:
            continue
        for i in arte.itens(e)[:1]:
            u = arte.icone(i)
            if u and u not in urls:
                urls.append(u)
    if not urls and "envelopamento" in alvo:
        urls = [(c.get("images") or {}).get("icon") for c in br if c["type"]["value"] == "wrap"][-3:]
    return ("itens", urls[:4]) if urls else ("", [])


def linha(texto, arquivo, tam, peso=None, espaco=0):
    """Mascara de uma linha do titulo; diminui a letra ate caber na largura."""
    while True:
        f = ImageFont.truetype(os.path.join(loja.PASTA, arquivo), tam)
        if peso:
            f.set_variation_by_name(peso)
        largura = f.getlength(texto) + espaco * (len(texto) - 1)
        if largura <= LARGURA_NOME or tam <= 24:
            break
        tam -= 2
    topo, base = f.getbbox("ÁÇ")[1], f.getbbox("AÇ")[3]
    m = Image.new("L", (int(largura) + 40, base - topo + 40))
    d = ImageDraw.Draw(m)
    x = 20
    for c in texto:
        d.text((x, 20 - topo), c, font=f, fill=255)
        x += f.getlength(c) + espaco
    return m


def escrito(nome, tom=(255, 255, 255)):
    """O nome da colecao, para quando nao ha logo: comeco fino e espacado, resto grande e grosso, em branco."""
    p = nome.upper().split()
    k = next((i + 1 for i, x in enumerate(p[:-1]) if x in LIGACOES), len(p) - 1)
    fino = [linha(" ".join(p[:k]), "Poppins-Medium.ttf", 30, espaco=7)] if k else []
    mascaras = fino + [linha(" ".join(p[k:]), "Figtree.ttf", 68, peso="Black")]
    vao = 10
    w = max(m.width for m in mascaras)
    h = sum(m.height - 40 for m in mascaras) + vao * (len(mascaras) - 1) + 40
    tudo = Image.new("L", (w, h))
    y = 0
    for m in mascaras:
        camada = Image.new("L", (w, h))
        if m in fino:
            m = m.point(lambda v: v)                           # linha fina
        camada.paste(m, ((w - m.width) // 2, y))
        tudo = ImageChops.lighter(tudo, camada)
        y += m.height - 40 + vao
    out = Image.new("RGBA", (w, h))
    sombra = arte.pinta(tudo.point(lambda v: v * 110 // 255), (0, 0, 0)).filter(ImageFilter.GaussianBlur(8))
    out.alpha_composite(sombra, (0, 4))
    out.alpha_composite(arte.pinta(tudo.point(lambda v: v * 94 // 100), tom))
    return out.crop(out.getbbox())


def cabecalho(base, nome, sozinha=False):
    """Uma faixa no alto: FORTNITE | logo da parceria (ou o nome desenhado). Os personagens passam na frente."""
    fn = arte.abre("fn_logo.png")
    branco = lambda im: arte.pinta(im.getchannel("A"), (255, 255, 255))
    arq = marca.arquivo_da_parceria(nome)
    logo = arte.apara(Image.open(arq).convert("RGBA")) if arq and os.path.exists(arq) else None
    if logo is not None and sozinha:                       # nada para mostrar: a logo grande no meio
        f1 = branco(arte.cabe(fn, 340, 90))
        arte.poe(base, f1, W / 2, 110, 150)
        arte.poe(base, arte.cabe(logo, 900, 380), W / 2, H / 2 + 50, 150)
        return
    if logo is not None:
        direita = arte.cabe(logo, 280, 120)
    else:
        media = base.crop((0, 0, W, H // 2)).resize((1, 1), Image.BOX).getpixel((0, 0))[:3]
        forte = max(media) or 1
        tom = tuple(int(255 * 0.9 + c * 255 / forte * 0.1) for c in media)      # branco com um toque da cor do fundo
        direita = escrito(nome, tom)
    f1 = branco(arte.cabe(fn, 260, 62))
    x, cy = (W - f1.width - 52 - direita.width) // 2, 78
    arte.poe(base, f1, x + f1.width / 2, cy, 150)
    ImageDraw.Draw(base).rectangle([x + f1.width + 24, cy - 40, x + f1.width + 27, cy + 40], fill="white")
    arte.poe(base, direita, x + f1.width + 52 + direita.width / 2, cy, 110)


def cortada_a_direita(u):
    im = arte.baixa(u)
    caixa = im.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox()
    return bool(caixa) and caixa[2] >= im.width - 2


def banner(nome, fundo, tipo, urls):
    bg = arte.baixa(fundo) if fundo else None
    if bg is not None and bg.width > 100:
        base = bg.resize((W, H), Image.LANCZOS)
    else:
        base = arte.azul(W, H)
    figs = [arte.apara(arte.baixa(u)) for u in urls if u]
    n = len(figs)
    cabecalho(base, nome, sozinha=not n)                 # antes das figuras: elas ficam por cima
    if tipo == "skins" and n:
        passo = 1100 // n if n > 3 else (340 if n == 3 else 380)
        meio = (n - 1) / 2
        for i in sorted(range(n), key=lambda i: -abs(i - meio)):      # os do meio por cima
            topo = 108 + int(34 * abs(i - meio))
            im = arte.busto(figs[i], 0.56)
            k = min((H - topo + 8) / im.height, (900 if n == 1 else 640) / im.width)
            im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
            arte.personagem(base, im, W / 2 + (i - meio) * passo, H - im.height / 2 + 8)
    elif n == 1 and cortada_a_direita(urls[0]):       # o carro vem cortado: o corte encosta na borda
        im = arte.cabe(figs[0], 800, 500)
        arte.personagem(base, im, W - im.width / 2, 450)
    elif n:
        larg = 1150 // n
        for i, f in enumerate(figs):
            im = arte.cabe(f, min(larg - 10, 760), 540)
            arte.personagem(base, im, W / 2 + (i - (n - 1) / 2) * larg, 440)
    lv = arte.cabe(arte.abre("logo.png"), 200, 96)
    arte.poe(base, lv, 24 + lv.width / 2, H - 20 - lv.height / 2, 160)
    ImageDraw.Draw(base).text((W - 18, H - 14), "#EpicPartner", font=arte.F(18), fill="white", anchor="rm",
                              stroke_width=2, stroke_fill=(0, 0, 0))
    return arte.jpg(base, 93)


def mosaico(imagens):
    """Junta os banners numa imagem so, em grade (o Telegram empilha albuns de fotos largas)."""
    n = len(imagens)
    colunas = 3 if n >= 5 else 2
    tw, th, vao = 800, 450, 6
    linhas = -(-n // colunas)
    tela = Image.new("RGB", (colunas * tw + (colunas - 1) * vao, linhas * th + (linhas - 1) * vao), (14, 22, 33))
    for i, jpg in enumerate(imagens):
        im = Image.open(io.BytesIO(jpg)).convert("RGB").resize((tw, th), Image.LANCZOS)
        l, c = divmod(i, colunas)
        sobra = n - l * colunas
        deslocamento = (colunas - sobra) * (tw + vao) // 2 if sobra < colunas else 0     # ultima linha curta fica centralizada
        tela.paste(im, (c * (tw + vao) + deslocamento, l * (th + vao)))
    return arte.jpg(tela, 92)


def legenda(novas, dia):
    data = date.fromisoformat(dia)
    lista = "\n".join(f"• {html.escape(n)}" + (f" ({a} abas)" if a > 1 else "") for n, a, _ in novas)
    return (f"🛒 <b>Chegando na loja | {loja.MESES[data.month - 1]} {data.day}</b>\n\n{lista}\n\n"
            "A loja vira às 21h (horário de Brasília)\nCódigo de criador: <b>lorivas</b>")


def main():
    teste = os.environ.get("TESTE")                      # TESTE=pasta: so gera, nao envia
    agora = datetime.now(timezone.utc) - timedelta(hours=3)
    forcar = os.environ.get("FORCAR")                    # FORCAR=1: manda agora, sem horario e sem gravar estado (teste no grupo)
    if not teste and not forcar and not (19, 40) <= (agora.hour, agora.minute) <= (20, 59):
        print("fora do horario da proxima loja"); return
    atual = ler_json(loja.URL_LOJA)["data"]
    dia = (date.fromisoformat(atual["date"][:10]) + timedelta(days=1)).isoformat()
    try:
        if not teste and not forcar and json.load(open(ESTADO)).get("date") == dia:
            print("proxima loja ja enviada"); return
    except (OSError, ValueError):
        pass
    novas = secoes_novas(ler_json(URL_SECOES)["shopData"]["sections"], dia)
    print("novas:", [n for n, _, _ in novas])
    if not novas:
        return
    itens = ler_json(URL_ITENS)["data"]
    artes = []
    for nome, abas, fundo in novas:
        try:
            tipo, urls = figuras(nome, itens, atual["entries"])
            if not urls:                                   # sem skins nem itens: sem banner, fica so na lista
                continue
            artes.append((0 if tipo == "skins" else 1, nome, banner(nome, fundo, tipo, urls)))
        except Exception as e:
            print("falha na arte de", nome, ":", repr(e))
    artes.sort(key=lambda a: a[0])                       # as com personagens primeiro
    imagens = [a[2] for a in artes][:10]
    texto = legenda(novas, dia)
    if teste:
        os.makedirs(teste, exist_ok=True)
        for i, (_, nome, b) in enumerate(artes, 1):
            open(os.path.join(teste, f"{i:02d}_{marca.chave(nome).replace(' ', '_')}.jpg"), "wb").write(b)
        if len(imagens) > 1:
            open(os.path.join(teste, "mosaico.jpg"), "wb").write(mosaico(imagens))
        print(texto); return
    if len(imagens) > 1:
        ids = [loja.enviar_foto(mosaico(imagens), texto)]     # uma imagem so, ja em grade
    elif imagens:
        ids = [loja.enviar_foto(imagens[0], texto)]
    else:
        ids = [loja.enviar_texto(texto)]
    if not forcar:
        json.dump({"date": dia, "ids": ids}, open(ESTADO, "w"))
    print("proxima loja enviada:", len(imagens), "artes")


if __name__ == "__main__":
    main()
