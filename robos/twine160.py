"""Imagem com as missoes de Poder 160 de Twine Peaks: o 5x de cada missao e o que o alerta da.
Vai junto com os alertas (grupo e artes do Instagram). Para ver sem enviar: python robos/twine160.py [arquivo.jpg]"""
import io, os, sys
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(RAIZ, "robos"), os.path.join(RAIZ, "ferramentas")]
import json
import alertas as a, epic, gerar_dados_stw as dados
from PIL import Image, ImageDraw

PASTA = os.path.join(a.PASTA, "stw", "materiais")
# nome interno da recompensa -> (nome em portugues, arte no repositorio de origem)
ITENS = {
    "reagent_c_t01": ("Gota Pura de Chuva", "T-Items-Reagent-C-T01-L"),
    "reagent_c_t02": ("Relâmpago Engarrafado", "T-Items-Reagent-C-T02-L"),
    "reagent_c_t03": ("Olho da Tempestade", "T-Items-Reagent-C-T03-L"),
    "reagent_c_t04": ("Estilha de Tempestade", "T-Items-Reagent-C-T04-L"),
    "reagent_alteration_generic": ("Rebeneficiador", "T-Items-WeaponPerkUp-Generic-L"),
    "reagent_alteration_upgrade_uc": ("Beneficiador Incomum", "T-Items-WeaponPerkUp-Uncommon-L"),
    "reagent_alteration_upgrade_r": ("Beneficiador Raro", "T-Items-WeaponPerkUp-Rare-L"),
    "reagent_alteration_upgrade_vr": ("Beneficiador Épico", "T-Items-WeaponPerkup-Epic-L"),
    "reagent_alteration_upgrade_sr": ("Beneficiador Lendário", "T-Items-WeaponPerkup-Legendary-L"),
    "reagent_alteration_ele_water": ("Congelador", "T-Items-WeaponPerkUp-Water-L"),
    "reagent_alteration_ele_fire": ("Incinerador", "T-Items-WeaponPerkUp-Fire-L"),
    "reagent_alteration_ele_nature": ("Amplificador", "T-Items-WeaponPerkUp-Nature-L"),
    "campaign_event_currency": ("Vales Floco de Neve", "T-Items-EventCurrency-Snowballs-L"),   # muda com o evento da temporada
}


def arte(chave, tam):
    """chave = nome interno de ITENS ou o caminho de um retrato (sobrevivente, heroi, V-Bucks)."""
    caminho = chave if os.path.isabs(chave) else os.path.join(PASTA, chave + ".webp")
    if not os.path.exists(caminho):
        arq = ITENS[chave][1]
        dados.salvar(dados.BRUTO + f"assets/images/stw-assets/materials/{arq}.webp", caminho, 128)
    return Image.open(caminho).convert("RGBA").resize((tam, tam), Image.LANCZOS)


def nome_interno(item):
    """'AccountResource:reagent_c_t04' ou 'CardPack:zcp_reagent_c_t04_veryhigh' -> 'reagent_c_t04'."""
    ident = item["itemType"].split(":", 1)[1].lower()
    return next((k for k in sorted(ITENS, key=len, reverse=True) if k in ident), None)


def premio(item, itens):
    """(chave da arte, quantidade, nome) de uma recompensa de alerta; None se nao souber desenhar."""
    chave = nome_interno(item)
    if chave:
        return chave, item.get("quantity", 1), ITENS[chave][0]
    r = epic.recompensa(item, itens)
    if not r:
        print("recompensa sem desenho:", item["itemType"])
        return None
    if r["tipo"] == "recurso":
        return os.path.join(a.PASTA, "vbuck.png"), item.get("quantity", 1), "V-Bucks"
    foto = r["icone"] or os.path.join(a.PASTA, "sobrevivente.png")
    return foto, item.get("quantity", 1), r["nome"]


def missoes_160(mundo):
    with open(os.path.join(a.PASTA, "stw", "itens.json"), encoding="utf-8") as f:
        itens = json.load(f)
    mapas = epic.mapas_validos(mundo)
    tid = next(k for k, v in mapas.items() if v[0] == "Twine Peaks")
    alertas = {x["tileIndex"]: x for t in mundo["missionAlerts"] if t["theaterId"] == tid
               for x in t["availableMissionAlerts"]}
    saida = []
    for t in mundo["missions"]:
        if t["theaterId"] != tid:
            continue
        for m in t["availableMissions"]:
            if not m["missionDifficultyInfo"]["rowName"].endswith("Endgame_Group_Zone6"):
                continue
            missao = epic.montar_missao(m, mapas[tid], [])
            if not missao:
                continue
            recompensas = alertas.get(m["tileIndex"], {}).get("missionAlertRewards", {}).get("items", [])
            premios = [p for p in (premio(i, itens) for i in recompensas) if p]
            base = next((nome_interno(i) for i in m["missionRewards"]["items"] if nome_interno(i)), None)
            saida.append((missao, premios, base))
    return saida


def desenhar(lista, data, ate):
    """Tabela: missao | 5x da missao | alerta. O que todas dao no alerta aparece uma vez so, no topo."""
    W, H = a.W, 1350
    comuns = set.intersection(*[set(p) for _, p, _ in lista])
    if any(len(p) == len(comuns) for _, p, _ in lista):          # sem nada de diferente: nao ha o que separar
        comuns = set()
    linhas = [(m, next((x for x in p if x not in comuns), None), b) for m, p, b in lista]
    comuns = [x for x in lista[0][1] if x in comuns]
    im = a.fundo_azul(W, H)
    a.cabecalho(im, f"{len(lista)} " + ("MISSÃO" if len(lista) == 1 else "MISSÕES") + " 160 DE TWINE", a.DESTAQUE, data)

    def cabe(d, texto, larg, tam, peso="SemiBold"):
        while d.textlength(texto, font=a.letra(peso, tam)) > larg and tam > 15:
            tam -= 1
        return a.letra(peso, tam)

    a.quadros_vidro(im, [(30, 228, W - 60, 92)], 22)
    d = ImageDraw.Draw(im)
    d.text((54, 274), "Todas dão:", font=a.letra("SemiBold", 26), fill=a.DESTAQUE, anchor="lm")
    x, f = 225, a.letra("Medium", 25)
    for chave, qtd, nome in comuns:
        im.alpha_composite(arte(chave, 56), (int(x), 246))
        d = ImageDraw.Draw(im)
        texto = f"{qtd} {nome}"
        d.text((x + 66, 274), texto, font=f, fill="white", anchor="lm")
        x += 102 + d.textlength(texto, font=f)
    for x, titulo in ((60, "MISSÃO"), (585, "5x DA MISSÃO"), (875, "ALERTA")):
        d.text((x, 354), titulo, font=a.letra("SemiBold", 24), fill=a.DESTAQUE, anchor="lm" if x == 60 else "mm")

    passo = min(180, (H - 382 - 60) // len(linhas))
    topos = [382 + n * passo for n in range(len(linhas))]
    a.quadros_vidro(im, [(30, y, W - 60, passo - 12) for y in topos], 22)
    for (m, alerta, base), y in zip(linhas, topos):
        meio = y + (passo - 12) // 2
        simbolo = a.icone(m["tipo_id"], 92)
        if simbolo:
            im.alpha_composite(simbolo, (50, meio - 46))
        d = ImageDraw.Draw(im)
        partes = a.MISSOES.get(m["nome"], m["nome"]).split(" ")      # nome em duas linhas
        corte = (len(partes) + 1) // 2
        for n, linha in enumerate((" ".join(partes[:corte]), " ".join(partes[corte:]))):
            d.text((162, meio - 20 + n * 40), linha, font=cabe(d, linha, 262, 34), fill="white", anchor="lm")
        celulas = [(585, base, "5x", ITENS[base][0])] if base else []
        if alerta:
            celulas.append((875, alerta[0], str(alerta[1]), alerta[2]))
        for cx, chave, valor, nome in celulas:
            d = ImageDraw.Draw(im)
            x = cx - (96 + d.textlength(valor, font=a.anton(52))) / 2
            im.alpha_composite(arte(chave, 84), (int(x), meio - 62))
            d = ImageDraw.Draw(im)
            a.texto_leve(d, x + 96, meio - 20, valor, a.anton(52), a.DESTAQUE)
            d.text((cx, meio + 52), nome, font=cabe(d, nome, 270, 23, "Medium"),
                   fill="white", anchor="mm")
        d = ImageDraw.Draw(im)
        for x in (432, 735):
            d.line([(x, meio - 58), (x, meio + 58)], fill=(255, 255, 255, 60), width=2)
    d = ImageDraw.Draw(im)
    f = a.letra("Medium", 27)
    partes = (("4 jogadores  •  ", a.marca.GELO), (f"vale até {ate} às 21h", a.DESTAQUE),
              ("  •  Ouro e 5x EXP de Plano em todas", a.marca.GELO))
    x = (W - sum(d.textlength(p, font=f) for p, _ in partes)) / 2
    for texto, cor in partes:
        d.text((x, H - 34), texto, font=f, fill=cor, anchor="lm")
        x += d.textlength(texto, font=f)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=94)
    return buf.getvalue()


def imagem(mundo, data):
    """O jpg do dia, ou None se nao houver missao 160."""
    lista = missoes_160(mundo)
    if not lista:
        return None
    fim = datetime.fromisoformat(epic.validade(mundo).replace("Z", "+00:00")) - timedelta(hours=3)   # BRT
    return desenhar(lista, data, fim.strftime("%d/%m"))


def legenda(data):
    return f"<b>Missão 160 Twine {data[:5]}</b>"


def main():
    mundo = epic.baixar_mundo()
    data = datetime.now(timezone.utc).strftime("%d/%m/%y")
    a.usar_heroi(data)
    a.usar_fundo(data)
    destino = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, "previas", "twine160.jpg")
    with open(destino, "wb") as f:
        f.write(imagem(mundo, data))
    print("salvo em", destino)


if __name__ == "__main__":
    main()
