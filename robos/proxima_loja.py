"""Colecoes que CHEGAM na proxima loja: imagens em faixas (faixas.py) e a lista com o numero de abas.
Posta 1x por dia, a partir das 19h (BRT), uma mensagem por imagem, e guarda as imagens em qualidade total no Google Drive.
Teste sem enviar: TESTE=<pasta> python robos/proxima_loja.py
"""
import json, os, re, sys, html, urllib.request
from datetime import datetime, timedelta, timezone, date

import loja, marca
import loja_nova as arte

ESTADO = "estado/proxima_loja_estado.json"
URL_SECOES = arte.URL_SECOES
URL_ITENS = "https://fortnite-api.com/v2/cosmetics?language=pt-BR&responseFlags=4"
GENERICAS = {"clube fortnite e passes", "escolhas selecionadas", "os mais vendidos de hoje",
             "ofertas e pacotões especiais", "oferta de boas-vindas", "acessórios de veículo"}
# itemshop.gg publica as secoes de amanha antes das 21h (uso livre, desde que o post mostre o link deles).
URL_AMANHA = "https://itemshop.gg/api/v1/shop/fortnite"
CREDITO = 'Prévia: <a href="https://itemshop.gg/fortnite">itemshop.gg</a>'
# Regra do dono: antes das 21h so vai skin CONFIRMADA (a previa acima, conjunto pequeno ou skin com o nome
# da colecao). Nada de chutar quem volta: ja anunciou skin que nao veio. Sem certeza, a colecao so vai na lista.
MAX_CONJUNTO = 3          # conjunto maior que isso: nao da para saber quais skins vem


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


def ids_das_skins(ofertas):
    """Ids das skins das ofertas do itemshop.gg (soltas ou dentro de pacote), sem repetir."""
    out = []
    for o in ofertas:
        soltas = [o.get("id")] if o.get("type") == "Outfit" else []
        dentro = [(c.get("itemKey") or "").split(":")[-1] for c in o.get("contents") or [] if c.get("type") == "Outfit"]
        for x in soltas + dentro:
            if x and x.lower() not in out:
                out.append(x.lower())
    return out


def amanha():
    """{colecao (nome em portugues): [ids das skins]} das secoes que ainda vao abrir. {} se a previa falhar."""
    try:
        secoes = [s for s in ler_json(URL_AMANHA)["data"]["sections"] if s.get("upcoming")]
        if not secoes:
            return {}
        pt, en = (ler_json(u)["shopData"]["sections"] for u in (URL_SECOES, URL_SECOES.replace("pt-BR", "en-US")))
        ingles = {s.get("sectionID"): marca.chave((s.get("displayName") or "").strip()) for s in en}
        out = {}
        for s in secoes:
            titulo = marca.chave((s.get("title") or "").strip())
            ids = ids_das_skins(s.get("items") or [])
            nomes = {titulo} | {marca.chave((p.get("displayName") or "").strip()) for p in pt
                                if ingles.get(p.get("sectionID")) == titulo}
            for n in nomes:
                out[n] = ids
        return out
    except Exception as e:
        print("sem a previa do itemshop.gg:", repr(e))
        return {}


def figuras(nome, itens, atual):
    """Devolve (tipo, [urls]) da arte da colecao. tipo: "skins", "itens" ou "" (so o nome)."""
    br = itens.get("br") or []
    alvo = marca.chave(nome)
    img = lambda c: (c.get("images") or {}).get("featured") or (c.get("images") or {}).get("icon")
    conjunto = sorted([c for c in br if c["type"]["value"] == "outfit" and img(c)
                       and marca.chave((c.get("set") or {}).get("value") or "") == alvo],
                      key=lambda c: c.get("added") or "", reverse=True)
    if conjunto:
        vistos, urls = set(), []
        for c in conjunto:
            if c["name"] not in vistos:
                vistos.add(c["name"])
                urls.append(img(c))
        return ("skins", urls) if len(urls) <= MAX_CONJUNTO else ("", [])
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


def legenda(novas, dia):
    data = date.fromisoformat(dia)
    lista = "\n".join(f"• {html.escape(n)}" + (f" ({a} abas)" if a > 1 else "") for n, a, _ in novas)
    return (f"🛒 <b>Chegando na loja | {loja.MESES[data.month - 1]} {data.day}</b>\n\n{lista}\n\n"
            "A loja vira às 21h (horário de Brasília)\nCódigo de criador: <b>lorivas</b>")


def legendas(novas, dia, por_imagem, credito=False):
    """Uma legenda por imagem, so com o que esta nela. O que ficou sem imagem vai na ultima."""
    data = date.fromisoformat(dia)
    abas = {n: a for n, a, _ in novas}
    item = lambda n: f"• {html.escape(n)}" + (f" ({abas[n]} abas)" if abas[n] > 1 else "")
    mostradas = {n for nomes in por_imagem for n in nomes}
    fora = [n for n, _, _ in novas if n not in mostradas]
    out = []
    for i, nomes in enumerate(por_imagem):
        partes = [f"🛒 <b>Chegando na loja | {loja.MESES[data.month - 1]} {data.day}</b>",
                  "\n".join(item(n) for n in nomes)]
        fim = "Código de criador: <b>lorivas</b>"
        if i == len(por_imagem) - 1:
            if fora:
                partes.append("Também chegam:\n" + "\n".join(item(n) for n in fora))
            fim = "A loja vira às 21h (horário de Brasília)\n" + fim
            if credito:
                fim += "\n" + CREDITO
        out.append("\n\n".join(partes + [fim]))
    return out


def para_o_drive(imagens, texto, dia):
    """Copia sem a compressao do Telegram, na mesma pasta do dia usada pelas artes das 21h."""
    login = os.environ.get("GDRIVE_LOGIN")
    if not login or not imagens:
        return
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
    import drive_nuvem
    nuvem = drive_nuvem.Drive(login)
    destino = nuvem.pasta("Lorivas", "Loja Fortnite", date.fromisoformat(dia).strftime("%d-%m-%Y"))
    for i, jpg in enumerate(imagens, 1):
        nuvem.enviar(destino, f"Chegando {i}.jpg", jpg)
    texto = re.sub(r'<a href="([^"]+)">[^<]*</a>', r"\1", texto)     # no arquivo o link fica por extenso
    limpo = html.unescape(re.sub(r"<[^>]+>", "", texto)) + "\n\n#fortnite #fortnitebr #lojafortnite #EpicPartner\n"
    nuvem.enviar(destino, "Chegando - legenda.txt", limpo.encode("utf-8-sig"))
    print("no Google Drive:", len(imagens), "imagens")


def main():
    teste = os.environ.get("TESTE")                      # TESTE=pasta: so gera, nao envia
    agora = datetime.now(timezone.utc) - timedelta(hours=3)
    forcar = os.environ.get("FORCAR")                    # FORCAR=1: manda agora, sem horario e sem gravar estado (teste no grupo)
    if not teste and not forcar and not 19 <= agora.hour <= 20:
        print("fora do horario da proxima loja"); return
    atual = ler_json(loja.URL_LOJA)["data"]
    dia = (date.fromisoformat(atual["date"][:10]) + timedelta(days=1)).isoformat()
    try:
        anterior = json.load(open(ESTADO))
    except (OSError, ValueError):
        anterior = {}
    # "refazer": true no estado = apaga o que foi postado para este dia e manda de novo
    refazer = bool(anterior.get("refazer")) and anterior.get("date") == dia
    if not teste and not forcar and not refazer and anterior.get("date") == dia:
        print("proxima loja ja enviada"); return
    novas = secoes_novas(ler_json(URL_SECOES)["shopData"]["sections"], dia)
    print("novas:", [n for n, _, _ in novas])
    if not novas:
        return
    certas = amanha()
    faltam = [n for n, _, _ in novas if marca.chave(n) not in certas]
    print("sem previa ainda:", faltam)
    # a previa sai entre 16h e 20h: espera ate 20:15 para nao postar pela metade
    if faltam and not teste and not forcar and not refazer and (agora.hour, agora.minute) < (20, 15):
        return
    por_imagem = []                                      # colecoes de cada imagem, para a legenda dela
    try:
        import faixas
        imagens = faixas.montar(dia, novas, atual["entries"], ler_json(URL_ITENS)["data"], cedo=True,
                                nomes=por_imagem, certas=certas)[:10]
    except Exception as e:                               # a lista escrita sai mesmo sem as imagens
        print("falha nas imagens:", repr(e))
        imagens = []
    texto = legenda(novas, dia)                          # lista completa: reserva sem imagem e Drive
    usou = any(certas.get(marca.chave(n)) for n, _, _ in novas)
    textos = legendas(novas, dia, por_imagem[:len(imagens)], usou) if imagens else []
    if teste:
        os.makedirs(teste, exist_ok=True)
        for i, b in enumerate(imagens, 1):
            open(os.path.join(teste, f"{i:02d}.jpg"), "wb").write(b)
        print(("\n\n-----\n\n").join(textos) or texto); return
    ids = []

    def anota(mid):                                      # grava a cada envio: falha no meio nao repete o que ja saiu
        ids.append(mid)
        if not forcar:
            json.dump({"date": dia, "ids": ids}, open(ESTADO, "w"))

    if refazer and imagens and not forcar:               # so apaga com as imagens novas ja prontas
        loja.apagar_mensagens(anterior.get("ids", []))
    for i, (jpg, leg) in enumerate(zip(imagens, textos)):
        anota(loja.enviar_foto(jpg, leg, mudo=i > 0))    # so a primeira toca o celular
    if not imagens and not refazer:
        anota(loja.enviar_texto(texto))
    print("proxima loja enviada:", len(imagens), "imagens")
    try:
        para_o_drive(imagens, texto + ("\n" + CREDITO if usou and imagens else ""), dia)
    except Exception as e:
        print("falha no Drive:", repr(e))


if __name__ == "__main__":
    main()
