"""Colecoes que CHEGAM na proxima loja: imagens com 3 colecoes cada (cartoes.py) e a lista com o numero de abas.
Posta 1x por dia, a partir das 19h (BRT), um album so, e guarda as imagens em qualidade total no Google Drive.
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
# Regra do dono: antes das 21h so vai skin CONFIRMADA (a previa acima, ou conjunto que sempre volta inteiro, ver
# voltam_juntas). Nada de chutar quem volta: ja anunciou skin que nao veio. Sem certeza, a colecao so vai na lista.
# Regra de 01/01/2027: faixa so com texto e fundo nunca vai ao grupo; sem arte, a colecao fica so na lista.
ULTIMA_RODADA = (20, 49)  # o robo roda a cada 5 min: se ate aqui nada saiu, avisa o dono uma vez
CARROS = "aqueca os motores"   # categoria das secoes de carro na pagina da Epic: nelas nao vem skin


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


def ja_estavam(dia):
    """Nomes (chave) das colecoes da loja no ar com algum item que entrou antes de `dia`: essas NAO sao novas.
    A pagina da Epic recria a secao de colecao que continua (data do dia), entao so a data da secao engana.
    {} se a consulta falhar (volta ao comportamento antigo)."""
    try:
        return {marca.chave(arte.secao(e)) for e in ler_json(loja.URL_LOJA)["data"]["entries"]
                if (e.get("inDate") or "9999")[:10] < dia}
    except Exception as err:
        print("sem conferir o que ja estava na loja:", repr(err))
        return set()


DE_CARRO = set()          # chaves das secoes de carro do dia (De Volta Para o Futuro veio so com o carro, sem Marty e Doc)
CONTINUAM = set()         # chaves das colecoes que ja estavam na loja e ganham item novo (vao com "itens novos")


def secoes_novas(paginas, dia):
    """Secoes que so comecam no dia da proxima loja: [(nome, abas, fundo)].
    Colecao que continua entra se o itemshop.gg mostra item dela que comeca no dia (skin nova do mesmo jeito)."""
    out = []
    com_item = set(amanha(dia=dia))
    antigas = ja_estavam(dia)
    CONTINUAM.clear()
    CONTINUAM.update(antigas & com_item)
    antigas -= com_item
    DE_CARRO.clear()
    for s in paginas:
        nome = (s.get("displayName") or "").strip()
        datas = {x for x in inicios(s, set()) if x > "2023-01-01"}     # 2023-01-01 e data de enfeite da Epic
        if (nome and nome.lower() not in GENERICAS and datas and min(datas) == dia and marca.chave(nome) not in antigas
                and nome not in [n for n, _, _ in out]):
            md = s.get("metadata") or {}
            if marca.chave(s.get("category") or "") == CARROS:
                DE_CARRO.add(marca.chave(nome))
            out.append((nome, len(md.get("offerGroups") or []), (md.get("background") or {}).get("customTexture")))
    return out


def amanha(futuras=True, dia=None):
    """{colecao (nome em portugues): secao do itemshop.gg}. futuras = as que ainda vao abrir; False = todas
    (depois das 21h). dia = tambem as colecoes que continuam mas tem item que comeca nesse dia (so esses itens).
    {} se o site falhar."""
    try:
        todas = ler_json(URL_AMANHA)["data"]["sections"]
        secoes = [s for s in todas if s.get("upcoming") or not futuras]
        if dia:
            for s in todas:
                if s in secoes:
                    continue
                novos = [i for i in s.get("items") or [] if ((i.get("availability") or {}).get("from") or "")[:10] == dia]
                if novos:
                    secoes.append(dict(s, items=novos))
        if not secoes:
            return {}
        pt, en = (ler_json(u)["shopData"]["sections"] for u in (URL_SECOES, URL_SECOES.replace("pt-BR", "en-US")))
        ingles = {s.get("sectionID"): marca.chave((s.get("displayName") or "").strip()) for s in en}
        out = {}
        for s in secoes:
            titulo = marca.chave((s.get("title") or "").strip())
            nomes = {titulo} | {marca.chave((p.get("displayName") or "").strip()) for p in pt
                                if ingles.get(p.get("sectionID")) == titulo}
            for n in nomes:
                out.setdefault(n, {"items": []})["items"] += s.get("items") or []
        return out
    except Exception as e:
        print("sem a previa do itemshop.gg:", repr(e))
        return {}


def voltam_juntas(pecas):
    """True se TODAS as pecas do conjunto estavam na loja na ultima vez: conjunto assim volta inteiro (Five Nights,
    Kingdom Hearts, Hogwarts). Se uma ficou de fora ou nunca foi vendida, nao da para saber quais vem."""
    ultimas = {max((h[:10] for h in c.get("shopHistory") or []), default="") for c in pecas}
    return len(ultimas) == 1 and "" not in ultimas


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
        return ("skins", urls) if voltam_juntas(conjunto) else ("", [])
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
    lista = "\n".join(f"• {html.escape(n)}" + (f" ({a} abas)" if a > 1 else "")
                      + (" — itens novos" if marca.chave(n) in CONTINUAM else "") for n, a, _ in novas)
    return (f"🛒 <b>Chegando na loja | {loja.MESES[data.month - 1]} {data.day}</b>\n\n{lista}\n\n"
            "A loja vira às 21h (horário de Brasília)\nCódigo de criador: <b>lorivas</b>")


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


def buscar_ate(url, extrair, falhas, rotulo):
    """Le a fonte; se cair, anota e devolve None (a previa segue com o que tiver)."""
    try:
        return extrair(ler_json(url))
    except Exception as e:
        print(f"sem {rotulo}:", repr(e))
        falhas.append(rotulo)
        return None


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
        if not teste and not forcar and (agora.hour, agora.minute) >= ULTIMA_RODADA:
            loja.avisar_dono(f"ℹ️ Chegando na loja de {dia}: a Epic não anunciou nenhuma coleção nova, então não há prévia "
                             "para postar. A loja completa sai às 21h.", f"proxima:{dia}:vazia")
        return
    previa = amanha(dia=dia)
    faltam = [n for n, _, _ in novas if marca.chave(n) not in previa]
    print("sem previa ainda:", faltam)
    # a previa sai entre 16h e 20h: espera ate 20:15 para nao postar pela metade. Dali em diante posta com o que tiver:
    # skin, carro ou item confirmado no catalogo oficial; sem arte confirmada, a colecao fica so na lista
    if faltam and not teste and not forcar and not refazer and (agora.hour, agora.minute) < (20, 15):
        return
    caiu, sem_arte = [], []
    catalogo = buscar_ate(URL_ITENS, lambda d: d["data"], caiu, "catálogo da Fortnite-API") or {}
    try:
        import cartoes
        imagens, _ = cartoes.montar(dia, novas, previa, catalogo, atual["entries"], conferir=True)
        sem_arte = list(cartoes.FALHAS)
    except Exception as e:                               # a lista escrita sai mesmo sem as imagens
        print("falha nas imagens:", repr(e))
        caiu.append(f"desenho das imagens ({type(e).__name__})")
        imagens = []
    motivos = []
    if not previa:
        motivos.append("O itemshop.gg não trouxe a loja de amanhã. Usei a página oficial da Epic e o catálogo da Fortnite-API. "
                       "Coleção que continua com item novo pode ficar de fora.")
    if sem_arte:
        motivos.append("Sem arte confirmada, ficaram só na lista escrita: " + ", ".join(sem_arte) + ".")
    if caiu:
        motivos.append("Falhou: " + ", ".join(caiu) + "." + ("" if imagens else " Saiu só a lista escrita."))
    texto = legenda(novas, dia)
    if imagens and any(marca.chave(n) in previa for n, _, _ in novas):
        texto += "\n" + CREDITO
    if teste:
        os.makedirs(teste, exist_ok=True)
        for i, b in enumerate(imagens, 1):
            open(os.path.join(teste, f"{i:02d}.jpg"), "wb").write(b)
        print(len(imagens), "imagens"); print(texto); return
    ids = []

    def anota(mid):                                      # grava a cada envio: falha no meio nao repete o que ja saiu
        ids.append(mid)
        if not forcar:
            json.dump({"date": dia, "ids": ids}, open(ESTADO, "w"))

    if refazer and imagens and not forcar:               # so apaga com as imagens novas ja prontas
        loja.apagar_mensagens(anterior.get("ids", []))
    if len(imagens) > 1:                                 # album: vira o mosaico no grupo, um toque so
        for mid in loja.enviar_album(imagens, texto):
            anota(mid)
    elif imagens:
        anota(loja.enviar_foto(imagens[0], texto))
    elif not refazer:                                    # sem imagem nenhuma: a lista escrita sai antes das 21h
        anota(loja.enviar_texto(texto))
    print("proxima loja enviada:", len(imagens), "imagens")
    if motivos and not forcar and not refazer:           # um aviso so, depois que o post saiu
        loja.avisar_dono("ℹ️ Chegando na loja de " + dia + " saiu no grupo, com ressalva:\n- " + "\n- ".join(motivos),
                         f"proxima:{dia}:ressalva")
    try:
        para_o_drive(imagens, texto, dia)
    except Exception as e:
        print("falha no Drive:", repr(e))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:                               # a rodada seguinte (5 min) tenta de novo; so a ultima avisa
        agora = datetime.now(timezone.utc) - timedelta(hours=3)
        if (20, 49) <= (agora.hour, agora.minute) <= (20, 59) and not os.environ.get("TESTE"):
            loja.avisar_dono(f"⚠️ Chegando na loja falhou até as 21h ({type(e).__name__}: {str(e)[:120]}). A loja completa "
                             "sai às 21h normalmente.", f"proxima:{agora:%Y-%m-%d}:erro")
        raise
