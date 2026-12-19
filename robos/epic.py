"""Le as missoes do Salve o Mundo direto da Epic e entrega no formato que o alertas.py desenha.

O login vem do Secret EPIC_LOGIN (no PC: ~/.alerta-stw/epic_login.json), um JSON com client_id,
client_secret, account_id, device_id e secret. Nunca colocar esses valores no repositorio."""
import base64, json, os, re, urllib.parse, urllib.request

CONTAS = "https://account-public-service-prod.ol.epicgames.com/account/api/oauth/token"
MUNDO = "https://fortnite-public-service-prod11.ol.epicgames.com/fortnite/api/game/v2/world/info"
LOJA = "https://fortnite-public-service-prod11.ol.epicgames.com/fortnite/api/storefront/v2/catalog"
AQUI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "arte")
LOGIN_PC = os.path.join(os.path.expanduser("~"), ".alerta-stw", "epic_login.json")

# Poder recomendado de cada dificuldade (o grupo de 4 usa o mesmo valor)
PODER = {"Start_Zone1": 1, "Start_Zone2": 3, "Start_Zone3": 5, "Start_Zone4": 9, "Start_Zone5": 15,
         "Normal_Zone1": 19, "Normal_Zone2": 23, "Normal_Zone3": 28, "Normal_Zone4": 34, "Normal_Zone5": 40,
         "Hard_Zone1": 46, "Hard_Zone2": 52, "Hard_Zone3": 58, "Hard_Zone4": 64, "Hard_Zone5": 70,
         "Nightmare_Zone1": 76, "Nightmare_Zone2": 82, "Nightmare_Zone3": 88, "Nightmare_Zone4": 94,
         "Nightmare_Zone5": 100, "Endgame_Zone1": 108, "Endgame_Zone2": 116, "Endgame_Zone3": 124,
         "Endgame_Zone4": 132, "Endgame_Zone5": 140, "Endgame_Zone6": 160,
         "Phoenix_Zone02": 3, "Phoenix_Zone03": 5, "Phoenix_Zone05": 15, "Phoenix_Zone07": 23, "Phoenix_Zone09": 34,
         "Phoenix_Zone11": 46, "Phoenix_Zone13": 58, "Phoenix_Zone15": 70, "Phoenix_Zone17": 82,
         "Phoenix_Zone19": 94, "Phoenix_Zone21": 108, "Phoenix_Zone23": 124, "Phoenix_Zone25": 140}
CAMPANHA = ("Floresta Pétrea", "Plankerton", "Canny Valley", "Twine Peaks")
# pedaco do nome interno da missao -> (icone, nome em ingles usado em alertas.MISSOES); a ordem importa
TIPOS = (("4Gates", "atlas4", "Fight Category 4 Storm"), ("3Gates", "atlas3", "Fight Category 3 Storm"),
         ("2Gates", "atlas2", "Fight Category 2 Storm"), ("1Gate", "atlas1", "Fight Category 1 Storm"),
         ("Cat1FtS", "atlas1", "Fight Category 1 Storm"), ("EtSurvivors", "resgate", "Rescue the Survivors"),
         ("EtShelter", "ets", "Evacuate the Shelter"), ("RideTheLightning", "rtl", "Ride The Lightning"),
         ("RtL", "rtl", "Ride The Lightning"), ("LtB", "rtl", "Ride The Lightning"),
         ("RetrieveTheData", "rtd", "Retrieve the Data"), ("RtD", "rtd", "Retrieve the Data"),
         ("RtS", "rts", "Repair the Shelter"), ("DtB", "dtb", "Deliver The Bomb"),
         ("DtE", "destrua", "Destroy the Encampments"), ("DestroyTheEncampments", "destrua", "Destroy the Encampments"),
         ("EliminateAndCollect", "elimine", "Eliminate and Collect"), ("Radar", "radar", "Build the Radar Grid"),
         ("Refuel", "base", "Refuel the Homebase"), ("Resupply", "reabastecimento", "Resupply"),
         ("HTM", "tita", "Hunt the Titan"), ("Presents", "presentes", "Protect the Presents"),
         ("DUDEBRO", "chefe", "Mini Boss"))


def credenciais():
    texto = os.environ.get("EPIC_LOGIN", "")
    if not texto and os.path.exists(LOGIN_PC):
        texto = open(LOGIN_PC, encoding="utf-8").read()
    return json.loads(texto) if texto.strip() else None


def consultar(url):
    """GET autenticado na Epic com o login salvo."""
    c = credenciais()
    basico = base64.b64encode(f"{c['client_id']}:{c['client_secret']}".encode()).decode()
    form = urllib.parse.urlencode({"grant_type": "device_auth", "account_id": c["account_id"],
                                   "device_id": c["device_id"], "secret": c["secret"]}).encode()
    req = urllib.request.Request(CONTAS, data=form, headers={
        "Authorization": f"Basic {basico}", "Content-Type": "application/x-www-form-urlencoded"})
    token = json.loads(urllib.request.urlopen(req, timeout=60).read())["access_token"]
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept-Language": "pt-BR"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def baixar_mundo():
    return consultar(MUNDO)


def lhamas_gratis(catalogo=None):
    """Ofertas de Lhama por preco zero na loja do jogo. A fixa ("Always...") nao conta."""
    catalogo = catalogo or consultar(LOJA)
    def fim(e):                     # "9999-..." quer dizer sem data de termino
        data = e["prices"][0].get("saleExpiration", "")
        return "" if not data or data.startswith("9999") else data
    return [{"id": e["offerId"], "titulo": e.get("title") or "Lhama", "fim": fim(e)}
            for loja in catalogo["storefronts"] if loja["name"] == "CardPackStorePreroll"
            for e in loja["catalogEntries"]
            if e.get("prices") and e["prices"][0].get("finalPrice") == 0 and "always" not in e.get("devName", "").lower()]


def fim_da_loja_do_evento():
    """Data ISO em que a loja do evento do Salve o Mundo acaba, pelo calendario do jogo ("" se nao houver)."""
    canais = consultar(LOJA.split("/fortnite/api/")[0] + "/fortnite/api/calendar/v1/timeline")["channels"]
    return canais["client-events"]["states"][-1]["state"].get("stwEventStoreEnd") or ""


def validade(mundo):
    """Ate quando valem os alertas (muda uma vez por dia): serve para nao repetir o envio."""
    datas = [a["availableUntil"] for t in mundo["missionAlerts"] for a in t["availableMissionAlerts"]
             if a.get("availableUntil")]
    return min(datas) if datas else ""


def variante(ident):
    """'workerbasic_sr_t01' -> 'WorkerBasic_SR_T01', do jeito que o alertas.py reconhece."""
    v = ident.upper()
    for de, para in (("WORKERBASIC", "WorkerBasic"), ("MANAGER", "Manager"), ("WORKER", "Worker")):
        if v.startswith(de):
            return para + v[len(de):]
    return v


PROJETOS_SEM_CADASTRO = []          # projetos lendarios do alerta que nao estao em projetos.json (o alertas.py avisa o dono)


def base_projeto(ident):
    """'sid_assault_auto_sr_ore_t05' -> 'sid_assault_auto_sr' (mesma regra de ferramentas/gerar_dados_stw.py)."""
    return re.sub(r"(_(ore|crystal))?_t\d\d$", "", ident.lower())


def projeto(ident, qtd, projetos):
    """Projeto (arma ou armadilha) LENDARIO ou MITICO do alerta; None para raro/epico ou o que nao e projeto.
    Nome so do cadastro (arte/stw/projetos.json): sem cadastro nao inventa nome, so avisa."""
    base = base_projeto(ident)
    info = (projetos or {}).get(base)
    if info is None:
        if re.search(r"_(sr|ur)$", base) and base.startswith("sid_"):
            PROJETOS_SEM_CADASTRO.append(base)
        return None
    arquivo = info.get("foto") or ""
    foto = os.path.join(AQUI, "stw", "projetos", arquivo) if arquivo else ""
    return {"tipo": "projeto", "nome": info["nome"], "variant": base, "categoria": info["categoria"],
            "icone": foto or "projeto:" + info["categoria"], "qtd": qtd, "mitico": bool(info.get("mitico"))}


def recompensa(item, itens, projetos=None):
    tipo, _, ident = item["itemType"].partition(":")
    ident = ident.lower()
    qtd = item.get("quantity", 1)
    if tipo == "Schematic":
        return projeto(ident, qtd, projetos)
    if tipo == "AccountResource" and "currency_mtx" in ident:
        return {"tipo": "recurso", "nome": "currency_mtxswap", "icone": "", "qtd": str(qtd)}
    if tipo not in ("Hero", "Defender", "Worker"):
        return None                                   # demais materiais nao aparecem nos alertas
    info = itens.get(ident, {})
    v = variante(ident)
    if info.get("mitico"):
        v = v.replace("_SR_", "_UR_")
    padrao = {"Hero": "Herói", "Defender": "Defensor", "Worker": "Sobrevivente"}[tipo]
    nome = "Sobrevivente" if v.startswith("WorkerBasic") else info.get("nome", padrao)
    arquivo = info.get("foto") or ""
    foto = os.path.join(AQUI, "stw", "fotos", arquivo) if arquivo else ""
    if not foto and v.startswith("Manager"):          # lider sem retrato: nunca a silhueta, o alertas.py avisa o dono
        foto = "lider:" + nome
    return {"tipo": "heroi", "nome": nome, "variant": v, "icone": foto, "qtd": qtd}


MATERIAIS = {"reagent_c_t01": "Gota Pura de Chuva", "reagent_c_t02": "Relâmpago Engarrafado",
             "reagent_c_t04": "Estilha de Tempestade"}
MINIMO = 4                                  # so missoes que dao 4 ou mais


def mapas_validos(mundo):
    """theaterId -> (nome do mapa, se e Area de Aventura)."""
    total = {t["theaterId"]: len(t["availableMissions"]) for t in mundo["missions"]}
    mapas = {}
    for t in mundo["theaters"]:
        nome = t.get("displayName", "")
        if isinstance(nome, dict):
            nome = nome.get("pt-BR") or nome.get("en", "")
        aventura = t.get("missionRewardNamedWeightsRowName") == "Theater.Phoenix"
        if aventura or (nome in CAMPANHA and total.get(t["uniqueId"], 0) > 1):
            mapas[t["uniqueId"]] = (nome.replace("Área de Aventura ", ""), aventura)
    return mapas


def montar_missao(m, mapa, recs):
    """Uma missao no formato do alertas.py (None se a dificuldade for desconhecida)."""
    linha = m["missionDifficultyInfo"]["rowName"].replace("Theater_", "").replace("_Group", "")
    poder = PODER.get(re.sub(r"_Dudebro$", "", linha))
    if poder is None:
        print("dificuldade desconhecida:", linha)
        return None
    gerador = m["missionGenerator"].split(".")[-1]
    icone, nome = next(((i, n) for p, i, n in TIPOS if p in gerador), ("", "Missão"))
    arquivo = os.path.join(AQUI, "stw", "missoes", icone + ("_grupo" if "Group" in gerador else "") + ".webp")
    if not os.path.exists(arquivo):
        arquivo = os.path.join(AQUI, "stw", "missoes", icone + ".webp")
    return {"power": poder, "nome": nome, "tipo_id": arquivo, "mapa": mapa[0], "aventura": mapa[1],
            "rec": recs, "extras": []}


def materiais(mundo, mapas):
    """Missoes (com ou sem alerta) que dao 4x ou mais de um material de evolucao."""
    saida = []
    for t in mundo["missions"]:
        if t["theaterId"] not in mapas:
            continue
        for m in t["availableMissions"]:
            soma = {}
            for i in m["missionRewards"]["items"]:
                achado = re.search(r"reagent_c_t0\d", i["itemType"].lower())
                if achado and achado[0] in MATERIAIS:
                    soma[achado[0]] = soma.get(achado[0], 0) + i.get("quantity", 1)
            recs = [{"tipo": "material", "ordem": list(MATERIAIS).index(k), "nome": f"{q}x {MATERIAIS[k]}",
                     "icone": os.path.join(AQUI, "stw", "materiais", k + ".webp"), "qtd": 1}
                    for k, q in soma.items() if q >= MINIMO]
            if recs:
                missao = montar_missao(m, mapas[t["theaterId"]], recs)
                if missao:
                    saida.append(missao)
    return saida


def missoes(mundo):
    with open(os.path.join(AQUI, "stw", "itens.json"), encoding="utf-8") as f:
        itens = json.load(f)
    try:
        with open(os.path.join(AQUI, "stw", "projetos.json"), encoding="utf-8") as f:
            projetos = json.load(f)
    except OSError:
        projetos = {}
    por_mapa = {t["theaterId"]: {m["tileIndex"]: m for m in t["availableMissions"]} for t in mundo["missions"]}
    mapas = mapas_validos(mundo)
    saida = []
    for t in mundo["missionAlerts"]:
        if t["theaterId"] not in mapas:
            continue
        for a in t["availableMissionAlerts"]:
            m = por_mapa.get(t["theaterId"], {}).get(a["tileIndex"])
            if not m:
                continue
            recs = [r for r in (recompensa(i, itens, projetos) for i in a["missionAlertRewards"]["items"]) if r]
            missao = montar_missao(m, mapas[t["theaterId"]], recs)
            if missao:
                saida.append(missao)
    saida += materiais(mundo, mapas)
    saida.sort(key=lambda m: -m["power"])
    return saida
