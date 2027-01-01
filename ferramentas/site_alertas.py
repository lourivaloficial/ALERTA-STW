"""Publica o alertas.json limpo para o site (docs/alertas/). Roda depois dos alertas do dia.

Falha aqui NUNCA derruba a entrega (Telegram, Drive, Instagram): quem chama so ve o aviso no privado.
Uso: python ferramentas/site_alertas.py --site        (no GitHub, em passo separado)
     python ferramentas/site_alertas.py --de <dados.json> [--saida pasta]   (teste local, sem Epic)
"""
import html, json, os, re, shutil, sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "robos"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "alertas")
ARTE_FOTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "arte", "stw", "fotos")
ARTE_MATERIAIS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "arte", "stw", "materiais")
GRUPOS = ("vbucks", "sobreviventes", "herois", "defensores", "materiais")
CAMPOS = ("nome", "poder", "missao", "mapa", "aventura", "mitico", "quantidade", "vbucks")   # nada alem disso vai ao ar


RARIDADES = {"c": "comum", "uc": "incomum", "r": "raro", "vr": "épico", "sr": "lendário", "ur": "mítico"}
# so o que a fonte (alertas e missoes da Epic) traz de verdade; o nome vem de twine160.ITENS e do cadastro de herois
NOMES_EXTRA = {"phoenixxp_reward": "XP de Aventura", "peoplexp": "XP de Pessoas"}   # Venture XP e People XP; confirmar o nome em PT no jogo


def _raridade(ident):
    m = re.search(r"_(c|uc|r|vr|sr|ur)(_t\d\d)?$", ident.lower())
    return RARIDADES[m[1]] if m else None


def _mid(theater, tile):
    return f"{str(theater)[:8]}-{tile}"


def _foto(r):
    """Nome do arquivo do retrato (heroi, sobrevivente, defensor); vazio se nao ha (o site mostra a inicial)."""
    f = os.path.basename(r.get("icone") or "")
    return f if f.endswith(".webp") and os.path.exists(os.path.join(ARTE_FOTOS, f)) else None


def _foto_material(chave):
    """Icone do material (ex.: reagent_c_t01.webp); vazio se nao ha."""
    f = chave + ".webp"
    return f if os.path.exists(os.path.join(ARTE_MATERIAIS, f)) else None


def copiar_fotos(publico, pasta=PASTA):
    """Leva para o site (docs/alertas/img/fotos) so os retratos que o dia usa."""
    destino = os.path.join(pasta, "img", "fotos")
    os.makedirs(destino, exist_ok=True)
    for l in publico.get("todas") or []:
        f = l.get("foto")
        if not f or os.path.exists(os.path.join(destino, f)):
            continue
        for origem in (ARTE_FOTOS, ARTE_MATERIAIS):
            if os.path.exists(os.path.join(origem, f)):
                shutil.copyfile(os.path.join(origem, f), os.path.join(destino, f))
                break


def _tipo_material(chave):
    if chave.startswith("reagent_c_"):
        return "materiais"
    if chave.startswith("reagent_alteration_"):
        return "beneficiadores"
    if chave == "campaign_event_currency":
        return "evento"
    return "outros"


def lista_completa(mundo):
    """TODAS as missoes de alerta do dia, uma linha por recompensa, mais os materiais das missoes (qualquer quantidade).
    So para o site: o dados.json e as artes continuam como eram."""
    import alertas, epic, twine160
    with open(os.path.join(epic.AQUI, "stw", "itens.json"), encoding="utf-8") as f:
        itens = json.load(f)
    mapas = epic.mapas_validos(mundo)
    por_mapa = {t["theaterId"]: {m["tileIndex"]: m for m in t["availableMissions"]} for t in mundo["missions"]}
    linhas = []

    def base(missao, origem, mid=""):
        # mid = id da missao (mapa + casa): o site junta por ele tudo que a missao da
        return {"poder": missao["power"], "missao": alertas.texto_missao(missao["nome"]), "mapa": missao["mapa"],
                "aventura": missao["aventura"], "origem": origem, "mid": mid}

    for t in mundo["missionAlerts"]:
        if t["theaterId"] not in mapas:
            continue
        for a in t["availableMissionAlerts"]:
            m = por_mapa.get(t["theaterId"], {}).get(a["tileIndex"])
            missao = m and epic.montar_missao(m, mapas[t["theaterId"]], [])
            if not missao:
                continue
            mid = _mid(t["theaterId"], a["tileIndex"])
            juntos = {}
            for it in a["missionAlertRewards"]["items"]:
                ident = it["itemType"].partition(":")[2].lower()
                qtd = it.get("quantity", 1)
                chave = twine160.nome_interno(it)
                if "currency_mtx" in ident:
                    linha = {"tipo": "vbucks", "nome": "V-Bucks", "vbucks": str(qtd), "quantidade": 1}
                elif chave:
                    nome = twine160.ITENS[chave][0]
                    linha = {"tipo": _tipo_material(chave), "nome": nome, "quantidade": qtd, "foto": _foto_material(chave)}
                    if chave.startswith("reagent_alteration_upgrade_"):
                        linha["raridade"] = _raridade(chave)
                elif it["itemType"].startswith(("Hero:", "Defender:", "Worker:")):
                    r = epic.recompensa(it, itens)
                    if not r:
                        continue
                    v = r["variant"]
                    tipo = "sobreviventes" if v.startswith(("Worker", "Manager")) else "defensores" if v.startswith("DID_") else "herois"
                    linha = {"tipo": tipo, "nome": r["nome"], "quantidade": qtd, "raridade": _raridade(v),
                             "foto": _foto(r) or ("GenericWorker.webp" if tipo == "sobreviventes" else None)}
                    if "_UR_" in v:
                        linha["raridade"] = "mítico"
                    chave_j = (tipo, r["nome"], v)
                    if chave_j in juntos:                  # a mesma coisa duas vezes na missao: soma a quantidade
                        juntos[chave_j]["quantidade"] += qtd
                        continue
                    linha.update(base(missao, "alerta", mid))
                    juntos[chave_j] = linha
                    linhas.append(linha)
                    continue
                elif ident in NOMES_EXTRA:
                    linha = {"tipo": "xp", "nome": NOMES_EXTRA[ident], "quantidade": qtd}
                else:
                    print("recompensa sem nome (vai como 'outros'):", it["itemType"])
                    linha = {"tipo": "outros", "nome": ident, "quantidade": qtd}
                linhas.append({**linha, **base(missao, "alerta", mid)})
    for t in mundo["missions"]:                          # materiais que a missao ja da (com ou sem alerta), qualquer quantidade
        if t["theaterId"] not in mapas:
            continue
        for m in t["availableMissions"]:
            soma = {}
            for i in m["missionRewards"]["items"]:
                xp = i["itemType"].partition(":")[2].lower() if i["itemType"].startswith("AccountResource:") else ""
                if xp in NOMES_EXTRA:                    # XP que a propria missao da (nao e pacote anonimo)
                    missao = epic.montar_missao(m, mapas[t["theaterId"]], [])
                    if missao:
                        linhas.append({"tipo": "xp", "nome": NOMES_EXTRA[xp], "quantidade": i.get("quantity", 1),
                                       **base(missao, "missao", _mid(t["theaterId"], m["tileIndex"]))})
                    continue
                achado = re.search(r"reagent_c_t0\d", i["itemType"].lower())
                if achado and achado[0] in epic.MATERIAIS:
                    soma[achado[0]] = soma.get(achado[0], 0) + i.get("quantity", 1)
            if soma:
                missao = epic.montar_missao(m, mapas[t["theaterId"]], [])
                for k, q in soma.items():
                    if missao:
                        linhas.append({"tipo": "materiais", "nome": epic.MATERIAIS[k], "quantidade": q, "foto": _foto_material(k),
                                       **base(missao, "missao", _mid(t["theaterId"], m["tileIndex"]))})
    linhas.sort(key=lambda l: (-l["poder"], l["tipo"], l["nome"]))
    for l in linhas:
        for k in [k for k, v in l.items() if v is None]:
            del l[k]
    return linhas


# tema do mapa da Epic -> zona que o site usa nas diarias. Tema fora daqui (inverno, deserto, cidade fantasma...)
# fica sem zona: o site nao promete o que nao sabe
ZONAS = (("thecity", "urbana"), ("suburb", "suburbana"), ("industrialpark", "industrial"),
         ("forest", "floresta"), ("grasslands", "pradaria"))


def zonas_das_missoes(mundo, linhas):
    """{mid: zona} das missoes que estao no site. A zona vem da casa do mapa onde a missao esta."""
    usadas = {l.get("mid") for l in linhas}
    casas = {t.get("uniqueId"): t.get("tiles") or [] for t in mundo["theaters"]}
    saida = {}
    for t in mundo["missions"]:
        for m in t["availableMissions"]:
            i, mid = m["tileIndex"], _mid(t["theaterId"], m["tileIndex"])
            tiles = casas.get(t["theaterId"], [])
            if mid not in usadas or not 0 <= i < len(tiles):
                continue
            tema = str(tiles[i].get("zoneTheme") or "").rsplit(".", 1)[-1].lower()
            zona = next((z for parte, z in ZONAS if parte in tema), None)
            if zona:
                saida[mid] = zona
    return saida


def limpar(dados, agora=None, todas=None):
    """dados.json do robo -> alertas.json publico: so os campos combinados, sem nada interno."""
    agora = agora or datetime.now(timezone.utc)
    saida = {"data": dados["data"], "atualizado": agora.strftime("%Y-%m-%dT%H:%M:%SZ")}
    saida["resumo"] = {str(k): int(v) for k, v in dados.get("resumo", {}).items()
                       if not str(k).startswith("Projetos")}
    for g in GRUPOS:
        saida[g] = [{c: l[c] for c in CAMPOS if c in l} for l in dados.get(g, [])]
    if todas is not None:
        saida["todas"] = todas
    return saida


def gravar(publico, pasta=PASTA, nome="alertas.json"):
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, nome)
    try:                                                # mesmo conteudo de antes: nao mexe (evita commit a toa)
        antigo = json.load(open(caminho, encoding="utf-8"))
        if {k: v for k, v in antigo.items() if k != "atualizado"} == {k: v for k, v in publico.items() if k != "atualizado"}:
            return caminho
    except (OSError, ValueError):
        pass
    with open(caminho + ".tmp", "w", encoding="utf-8") as f:
        json.dump(publico, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(caminho + ".tmp", caminho)               # troca inteira: nunca fica arquivo pela metade
    return caminho


HISTORICO = "historico"
DIAS_GUARDADOS = 30


def guardar_historico(publico, pasta=PASTA):
    """Cada dia fica em historico/AAAA-MM-DD.json (a ultima versao do dia vale) e indice.json lista os dias, do mais
    novo ao mais antigo. Guarda os ultimos 30. So o que o robo ja publicou: nunca inventa dia."""
    hist = os.path.join(pasta, HISTORICO)
    os.makedirs(hist, exist_ok=True)
    gravar(publico, hist, f"{publico['data']}.json")
    dias = {}
    for nome in os.listdir(hist):
        if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", nome):
            try:
                d = json.load(open(os.path.join(hist, nome), encoding="utf-8"))
                dias[d["data"]] = len(d.get("todas") or [])
            except (OSError, ValueError, KeyError):
                pass
    ordem = sorted(dias, reverse=True)
    for velho in ordem[DIAS_GUARDADOS:]:
        os.remove(os.path.join(hist, f"{velho}.json"))
    indice = {"dias": [{"data": dia, "total": dias[dia]} for dia in ordem[:DIAS_GUARDADOS]]}
    atual = os.path.join(hist, "indice.json")
    try:
        if json.load(open(atual, encoding="utf-8")) == indice:
            return
    except (OSError, ValueError):
        pass
    with open(atual + ".tmp", "w", encoding="utf-8") as f:
        json.dump(indice, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(atual + ".tmp", atual)


CONTADOR = "vbucks.json"


def vbucks_do_dia(publico):
    return sum(int(x.get("vbucks") or 0) for x in publico.get("vbucks") or [])


def alertas_do_dia(publico):
    """Quantos alertas de V-Bucks o dia teve (um por missao de minichefe; hoje cada um paga 50)."""
    return sum(int(x.get("quantidade") or 1) for x in publico.get("vbucks") or [])


ANO_INICIAL = 2027      # primeiro ano somado inteiro pelo robo; 2026 e levantamento da comunidade (texto fixo no site)


def somar_anos(dias, alertas):
    """{"2027": {inicio, ultimo, dias, alertas, total}}: sempre refeito a partir dos dias, nunca somado por cima.
    Por isso rodar a coleta de novo nao dobra, e corrigir um dia corrige o ano."""
    anos = {}
    for dia in sorted(dias):
        if int(dia[:4]) < ANO_INICIAL:
            continue
        a = anos.setdefault(dia[:4], {"inicio": f"{dia[:4]}-01-01", "ultimo": dia, "dias": 0, "alertas": 0, "total": 0})
        a["ultimo"] = dia
        a["dias"] += 1
        a["alertas"] += alertas.get(dia, 0)
        a["total"] += dias[dia]
    return anos


def atualizar_contador(publico, pasta=PASTA):
    """Livro-caixa dos V-Bucks que os alertas deram: vbucks.json
    {"inicio", "dias": {AAAA-MM-DD: total}, "alertas": {AAAA-MM-DD: quantidade}, "anos": {...}}.
    Nunca e apagado (o historico guarda so 30 dias). O dia vale pela ultima versao publicada; dia que nao
    passou pelo robo nao entra (nada inventado)."""
    caminho = os.path.join(pasta, CONTADOR)
    led = {}
    if os.path.exists(caminho):                          # arquivo estragado: para aqui (erro), nunca recomeca do zero
        with open(caminho, encoding="utf-8") as f:
            led = json.load(f)
    dias, alertas = dict(led.get("dias") or {}), dict(led.get("alertas") or {})
    hist = os.path.join(pasta, HISTORICO)
    if os.path.isdir(hist):                              # dia que falta no livro e ainda esta guardado entra
        for nome in os.listdir(hist):
            dia = nome[:-5]
            if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", nome) and (dia not in dias or dia not in alertas):
                try:
                    with open(os.path.join(hist, nome), encoding="utf-8") as f:
                        d = json.load(f)
                    dias[dia], alertas[dia] = vbucks_do_dia(d), alertas_do_dia(d)
                except (OSError, ValueError, KeyError):
                    pass
    dias[publico["data"]], alertas[publico["data"]] = vbucks_do_dia(publico), alertas_do_dia(publico)
    novo = {"inicio": min(dias), "dias": dict(sorted(dias.items())), "alertas": dict(sorted(alertas.items())),
            "anos": somar_anos(dias, alertas)}
    if led == novo:
        return
    with open(caminho + ".tmp", "w", encoding="utf-8") as f:
        json.dump(novo, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(caminho + ".tmp", caminho)


def frase_do_dia(publico):
    """Uma frase com os numeros do dia, gravada no proprio HTML para o Google ler sem rodar a pagina.
    Usa a data (e nao "hoje") porque o texto continua no ar se o robo atrasar."""
    _, mes, dia = publico["data"].split("-")
    r = publico.get("resumo") or {}
    vb = vbucks_do_dia(publico)
    if vb:
        mapas = " e ".join(dict.fromkeys(l["mapa"] for l in publico["vbucks"] if l.get("mapa")))
        frase = f"Alertas de {dia}/{mes}: tem {vb} V-Bucks" + (f" em {mapas}." if mapas else ".")
    else:
        frase = f"Alertas de {dia}/{mes}: não tem V-Bucks."
    partes = []
    for chave, um, varios in (("Líderes míticos", "líder mítico", "líderes míticos"),
                              ("Heróis míticos", "herói mítico", "heróis míticos"),
                              ("Sobreviventes lendários", "sobrevivente lendário", "sobreviventes lendários"),
                              ("Heróis lendários", "herói lendário", "heróis lendários"),
                              ("Defensores lendários", "defensor lendário", "defensores lendários"),
                              ("Missões 4x materiais", "missão 4x de materiais", "missões 4x de materiais")):
        n = r.get(chave) or 0
        if n:
            partes.append(f"{n} {um if n == 1 else varios}")
    if partes:
        lista = partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " e " + partes[-1]
        frase += f" Também tem {lista}."
    return frase + f" Valem até às 21h de {dia}/{mes} (Brasília)."


def atualizar_pagina(publico, pasta=PASTA):
    """Troca a frase do dia entre os marcadores do index.html. Sem marcador, nao mexe."""
    caminho = os.path.join(pasta, "index.html")
    if not os.path.exists(caminho):
        return
    with open(caminho, encoding="utf-8", newline="") as f:
        antigo = f.read()
    frase = html.escape(frase_do_dia(publico), quote=False)
    novo = re.sub(r"(<!--resumo:ini-->).*?(<!--resumo:fim-->)", lambda m: m[1] + frase + m[2], antigo, flags=re.S)
    if novo == antigo:
        return
    with open(caminho + ".tmp", "w", encoding="utf-8", newline="") as f:
        f.write(novo)
    os.replace(caminho + ".tmp", caminho)


def publicar(mundo, agora):
    import instagram_alertas as ig, alertas, epic
    grupos = alertas.separar(epic.missoes(mundo))
    try:                                                # a lista completa e um extra: se falhar, os destaques seguem
        todas = lista_completa(mundo)
    except Exception as e:
        print("lista completa falhou (so destaques):", repr(e)); todas = None
    publico = limpar(json.loads(ig.dados_json(grupos, agora)), agora, todas)
    try:                                                # zona de cada missao (aba Diarias): outro extra
        if todas:
            publico["zonas"] = zonas_das_missoes(mundo, todas)
    except Exception as e:
        print("zonas das missoes falharam (diarias sem sugestao por zona):", repr(e))
    total = sum(len(publico[g]) for g in GRUPOS)
    if total == 0:                                      # dia sem nada e estranho: nao troca um dia bom por vazio
        raise RuntimeError("alertas do dia vieram vazios; mantenho o ultimo dia bom no site")
    try:
        copiar_fotos(publico)
    except Exception as e:
        print("retratos nao copiados (site mostra a inicial):", repr(e))
    print("site:", gravar(publico), {g: len(publico[g]) for g in GRUPOS})
    try:                                                 # o historico e um extra: nunca derruba o dia de hoje
        guardar_historico(publico)
    except Exception as e:
        print("historico falhou (o dia de hoje ja foi publicado):", repr(e))
    try:                                                 # contador de V-Bucks: tambem um extra isolado
        atualizar_contador(publico)
    except Exception as e:
        print("contador de V-Bucks falhou:", repr(e))
    try:                                                 # frase do dia na pagina (para o Google): outro extra
        atualizar_pagina(publico)
    except Exception as e:
        print("frase do dia falhou:", repr(e))


def main():
    if "--de" in sys.argv:
        dados = json.load(open(sys.argv[sys.argv.index("--de") + 1], encoding="utf-8-sig"))
        pasta = sys.argv[sys.argv.index("--saida") + 1] if "--saida" in sys.argv else PASTA
        publico = limpar(dados)
        print(gravar(publico, pasta)); guardar_historico(publico, pasta); atualizar_contador(publico, pasta); atualizar_pagina(publico, pasta); return
    import epic, alertas
    try:
        mundo = epic.baixar_mundo()
        ate = epic.validade(mundo)
        agora = datetime.now(timezone.utc)
        if not ate or datetime.fromisoformat(ate.replace("Z", "+00:00")) <= agora:
            print("alertas novos ainda nao sairam: site fica com o ultimo dia"); return
        publicar(mundo, agora)
    except Exception as e:                               # a entrega atual nao depende disto
        print("SITE FALHOU:", repr(e))
        try:
            alertas.avisar_dono(f"⚠️ Site de alertas: não consegui atualizar ({type(e).__name__}). "
                                "Telegram, Drive e Instagram seguem normais; o site mostra o último dia bom.")
        except Exception as e2:
            print("nao consegui avisar o dono:", repr(e2))


if __name__ == "__main__":
    main()
