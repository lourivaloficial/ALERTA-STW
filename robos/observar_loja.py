"""Observador silencioso (nao posta nada): anota quando mudam as secoes da loja na pagina publica da Epic
e quais secoes entraram de verdade na loja, para saber se da para anunciar a loja antes das 21h."""
import json, os, urllib.request
from datetime import datetime, timedelta, timezone

PAGINA = "https://fortnitecontent-website-prod07.ol.epicgames.com/content/api/pages/fortnite-game/mp-item-shop?lang=pt-BR"
LOJA = "https://fortnite-api.com/v2/shop?language=pt-BR"
ESTADO = "estado/observador_loja.json"


def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "alertas-stw"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def secoes_da_pagina(pagina):
    """nome da secao -> quantidade de fileiras ("abas")."""
    saida = {}
    for s in pagina["shopData"]["sections"]:
        nome = s.get("displayName") or "(sem nome)"
        saida[nome] = saida.get(nome, 0) + len(s.get("metadata", {}).get("offerGroups", []))
    return saida


def diferenca(antes, agora):
    return {"novas": {n: q for n, q in agora.items() if n not in antes},
            "sairam": [n for n in antes if n not in agora],
            "abas": {n: [antes[n], q] for n, q in agora.items() if n in antes and antes[n] != q}}


def main():
    estado = json.load(open(ESTADO, encoding="utf-8")) if os.path.exists(ESTADO) else {}
    hora = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m %H:%M")
    historico = estado.setdefault("historico", [])

    pagina = baixar(PAGINA)
    secoes = secoes_da_pagina(pagina)
    antes = estado.get("pagina")
    if antes is not None and antes != secoes:
        historico.append({"visto": hora, "onde": "pagina", "alterada": pagina.get("lastModified"),
                          **diferenca(antes, secoes)})
    estado["pagina"] = secoes

    loja = baixar(LOJA)["data"]
    if loja["date"] != estado.get("loja_data"):
        nomes = sorted({(e.get("layout") or {}).get("name") or "" for e in loja["entries"]} - {""})
        if estado.get("loja_secoes") is not None:
            historico.append({"visto": hora, "onde": "loja", "data": loja["date"][:10],
                              "entraram": [n for n in nomes if n not in estado["loja_secoes"]],
                              "sairam": [n for n in estado["loja_secoes"] if n not in nomes]})
        estado["loja_data"], estado["loja_secoes"] = loja["date"], nomes

    estado["historico"] = historico[-200:]
    with open(ESTADO, "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(len(secoes), "secoes na pagina;", len(estado["loja_secoes"]), "na loja;", len(historico), "mudancas anotadas")


if __name__ == "__main__":
    main()
