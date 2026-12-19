"""Baixa nomes (pt-BR) e fotos do Salve o Mundo para a pasta stw/. Rodar no PC so quando sair heroi novo.

Fontes: nomes de PRO100KatYT/SaveTheWorldClaimer; ligacao item -> foto e imagens de Ciensprog/Aerial-Launcher.
A arte e da Epic Games."""
import io, json, os, re, sys, urllib.request
from PIL import Image

NOMES = "https://raw.githubusercontent.com/PRO100KatYT/SaveTheWorldClaimer/main/stringlist.json"
REPO = "Ciensprog/Aerial-Launcher"
BRUTO = f"https://raw.githubusercontent.com/{REPO}/main/"
PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "arte", "stw")

DEFENSORES = {"assault": "Defensor Assalto", "pistol": "Defensor Pistola", "melee": "Defensor Corpo a Corpo",
              "sniper": "Defensor Sniper", "shotgun": "Defensor Escopeta"}
ICONES = {   # tipo de missao: (solo, grupo de 4)
    "rtl": ("T-Icon-Ride-128", "T-Icon-4Player-RideTheLightning-128"),
    "rtd": ("T-Icon-Data-Retrieval-128", "T-Icon-4Player-RetrieveTheData-128"),
    "rts": ("T-Icon-Shelter-Repair-128", "T-Icon-4Player-RepairTheShelter-128"),
    "ets": ("T-Icon-Shelter-Rescue-128", "T-Icon-4Player-EvacuateTheShelter-128"),
    "dtb": ("T-Icon-Deliver-128", "T-Icon-4Player-DeliverTheBomb-128"),
    "atlas1": ("T-Icon-Single-128", "T-Icon-4Player-FightTheStorm-Lvl1-128"),
    "atlas2": ("T-Icon-Double-128", "T-Icon-4Player-FightTheStorm-Lvl2-128"),
    "atlas3": ("T-Icon-Triple-128", "T-Icon-4Player-FightTheStorm-Lvl3-128"),
    "atlas4": ("T-Icon-Quadruple-128", "T-Icon-4Player-FightTheStorm-Lvl4-128"),
    "resgate": ("Icon-Mission-RescueSurvivors-XL", None),
    "radar": ("Icon-Mission-RadarTower-128", None),
    "destrua": ("Icon-Mission-DestroyEncampments-128", None),
    "elimine": ("T-Icon-EliminateAndCollect-128", None),
    "reabastecimento": ("T-Icon-Resupply-128", None),
    "base": ("T-Icon-BluGloSiphon-128", None),
    "tita": ("T_Icon_HuntTheTitan_128", "T_Icon_4Player_HuntTheTitan_128"),
    "presentes": ("T_Icon_ProtectThePresent_128", None),
    "chefe": ("T-Icon-Miniboss-128", None),
}


def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "alertas-stw"})
    return urllib.request.urlopen(req, timeout=60).read()


# lider mitico sem retrato na fonte: arquivos postos a mao em arte/stw/fotos (pacote Fortnite Wiki/PennyDB, 17/12/2026)
FOTOS_MANUAIS = {
    "managerdoctor_sr_kingsly_t01": "marlin_kingsly.webp",
    "managerdoctor_sr_noctor_t01": "gregson_noctor_holmes.webp",
    "managerengineer_sr_countess_t01": "lacey_countess_ads.webp",
    "managerengineer_sr_sobs_t01": "jeev_sobs.webp",
    "managerexplorer_sr_birdie_t01": "saka_birdie_gale.webp",
    "managerexplorer_sr_eagle_t01": "amy_eagle_deerhart.webp",
    "managerinventor_sr_square_t01": "alfred_square_winestein.webp",
    "managermartialartist_sr_samurai_t01": "mishiro_samurai_tofune.webp",
    "managermartialartist_sr_tiger_t01": "misha_tiger_yu.webp",
    "managersoldier_sr_princess_t01": "lacy_princess_luw.webp",
    "managersoldier_sr_ramsie_t01": "joe_ramsie_bo.webp",
    "managertrainer_sr_jumpy_t01": "damon_sprawl_fitch.webp",
    "managertrainer_sr_raider_t01": "cara_indiana_loft.webp",
    "managerexplorer_sr_spacebound_t01": "ned_spacebound_legstrong.webp"
}


def salvar(url, destino, tam):
    if not os.path.exists(destino):
        img = Image.open(io.BytesIO(baixar(url))).convert("RGBA")
        img.thumbnail((tam, tam), Image.LANCZOS)
        img.save(destino, "WEBP", quality=88)


def chave_nome(texto):
    """'Marty "Doc" Kingsly' e 'T-SR-MartyKingsly-L' viram 'martykingsly'."""
    texto = re.sub(r'["\u201c].*?["\u201d]', "", texto)
    return re.sub(r"[^a-z]", "", re.sub(r"^T[-_]SR[-_]|[-_]L$", "", texto).lower())


def main():
    os.makedirs(os.path.join(PASTA, "fotos"), exist_ok=True)
    os.makedirs(os.path.join(PASTA, "missoes"), exist_ok=True)
    nomes = json.loads(baixar(NOMES).decode("utf-8-sig"))["Items"]
    fotos = json.loads(baixar(BRUTO + "assets/data/stw-items.json"))
    arvore = json.loads(baixar(f"https://api.github.com/repos/{REPO}/git/trees/main?recursive=1"))["tree"]
    caminhos = {x["path"].split("/")[-1][:-5]: x["path"] for x in arvore if x["path"].endswith(".webp")}
    lideres = {chave_nome(n): n for n in caminhos if re.match(r"T[-_]SR[-_]", n)}
    itens, faltou = {}, 0
    for chave, v in nomes.items():
        tipo, _, ident = chave.partition(":")
        if tipo not in ("Hero", "Defender", "Worker") or v.get("rarity") not in ("legendary", "mythic"):
            continue
        ident = ident.lower()
        nome = v["name"].get("pt-BR") or v["name"].get("en")
        if tipo == "Defender":
            nome = next((n for k, n in DEFENSORES.items() if k in ident), nome)
        item = {"nome": nome, "mitico": v["rarity"] == "mythic"}
        icone = fotos.get(re.sub(r"^(hid|did)_", "", ident.rsplit("_t", 1)[0]), {}).get("icon")
        if ident.startswith("manager") and item["mitico"]:          # lider mitico: retrato pelo nome
            icone = lideres.get(chave_nome(v["name"].get("en", "")), icone)
        if icone in caminhos and icone != "GenericWorker":
            try:
                salvar(BRUTO + caminhos[icone], os.path.join(PASTA, "fotos", icone + ".webp"), 192)
                item["foto"] = icone + ".webp"
            except Exception as e:
                print("sem foto:", ident, e)
        manual = FOTOS_MANUAIS.get(ident)                    # retrato que a Epic/fonte nao tem, posto a mao
        if manual and os.path.exists(os.path.join(PASTA, "fotos", manual)):
            item["foto"] = manual
        if "foto" not in item:
            faltou += 1
        itens[ident] = item
    salvar(BRUTO + caminhos["GenericWorker"], os.path.join(PASTA, "fotos", "GenericWorker.webp"), 192)
    for tipo, par in ICONES.items():
        for sufixo, icone in zip(("", "_grupo"), par):
            if not icone:
                continue
            if icone in caminhos:
                salvar(BRUTO + caminhos[icone], os.path.join(PASTA, "missoes", tipo + sufixo + ".webp"), 128)
            else:
                print("icone de missao nao encontrado:", icone)
    os.makedirs(os.path.join(PASTA, "materiais"), exist_ok=True)
    for t in ("t01", "t02", "t03", "t04"):          # materiais de evolucao
        salvar(BRUTO + caminhos[f"T-Items-Reagent-C-{t.upper()}-L"],
               os.path.join(PASTA, "materiais", f"reagent_c_{t}.webp"), 128)
    with open(os.path.join(PASTA, "itens.json"), "w", encoding="utf-8") as f:
        json.dump(itens, f, ensure_ascii=False, indent=0, sort_keys=True)
    print(len(itens), "itens;", faltou, "sem foto propria")


def base_projeto(ident):
    """'sid_assault_auto_sr_ore_t05' e 'sid_floor_launcher_sr_t01' -> 'sid_assault_auto_sr' / 'sid_floor_launcher_sr'
    (tira o material e o nivel: o alerta da Epic traz so uma variante do projeto)."""
    return re.sub(r"(_(ore|crystal))?_t\d\d$", "", ident.lower())


# projeto cujo id na fonte de nomes e diferente do id na fonte de figuras
ALIAS_FIGURA = {"sid_launcher_grenade_winter_sr": "launcher_wintergrenade_sr",
                "sid_pistol_vacuumtube_auto_sr": "pistol_auto_vacuumtube_sr"}


# projetos reais que a fonte de nomes ainda nao tem (pesquisa de 19/12/2026). nome_reserva = nome pt-BR do Battle Royale,
# nao confirmado no Salve o Mundo; troca por o da fonte de nomes quando ela tiver
EXTRAS = {"sid_assault_chaosexploder_rifle_sr": {"nome": "Explosivo do Caos", "categoria": "arma",
                                                 "mitico": False, "so_loja": True,    # nome confirmado pelo dono (19/12)
                                                 "figura": "assault_chaosexploder_rifle_sr"},
          # entrada defensiva: so UMA fonte lista como projeto do STW (pode ser arma do Battle Royale); provavelmente nunca cai
          "sid_pistol_dual_sr": {"nome": "Pistolas Duplas", "categoria": "arma", "mitico": False,
                                 "nome_reserva": True, "nao_confirmado": True, "figura": "pistol_dual_sr"}}


def projetos():
    """Projetos (armas e armadilhas) lendarios e miticos: nome pt-BR, tipo e figura -> arte/stw/projetos.json
    e arte/stw/projetos/*.webp. Rodar no PC quando sair projeto novo:  python ferramentas/gerar_dados_stw.py projetos"""
    nomes = json.loads(baixar(NOMES).decode("utf-8-sig"))["Items"]
    fotos = json.loads(baixar(BRUTO + "assets/data/stw-items.json"))
    arvore = json.loads(baixar(f"https://api.github.com/repos/{REPO}/git/trees/main?recursive=1"))["tree"]
    caminhos = {x["path"].split("/")[-1][:-5]: x["path"] for x in arvore if x["path"].endswith(".webp")}
    os.makedirs(os.path.join(PASTA, "projetos"), exist_ok=True)
    saida, sem_foto = {}, []
    for chave, v in nomes.items():
        tipo, _, ident = chave.partition(":")
        if tipo != "Schematic" or v.get("rarity") not in ("legendary", "mythic") \
                or v.get("type") not in ("weapon", "trap"):
            continue
        base = base_projeto(ident)
        if base in saida:
            continue
        item = {"nome": (v["name"].get("pt-BR") or v["name"].get("en") or "").strip(),
                "categoria": "armadilha" if v["type"] == "trap" else "arma",
                "mitico": v["rarity"] == "mythic"}
        icone = fotos.get(ALIAS_FIGURA.get(base) or re.sub(r"^sid_", "", base), {}).get("icon")
        if icone in caminhos:
            try:
                salvar(BRUTO + caminhos[icone], os.path.join(PASTA, "projetos", base + ".webp"), 256)
                item["foto"] = base + ".webp"
            except Exception as e:
                print("sem foto:", base, e)
        if "foto" not in item:
            sem_foto.append(base)
        saida[base] = item
    for base, extra in EXTRAS.items():
        if base in saida:                                   # a fonte de nomes ja passou a ter: vale a dela
            continue
        item = {k: v for k, v in extra.items() if k != "figura"}
        icone = fotos.get(extra["figura"], {}).get("icon")
        if icone in caminhos:
            salvar(BRUTO + caminhos[icone], os.path.join(PASTA, "projetos", base + ".webp"), 256)
            item["foto"] = base + ".webp"
        else:
            print("sem figura para", base)
        saida[base] = item
    with open(os.path.join(PASTA, "projetos.json"), "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=0, sort_keys=True)
    print(len(saida), "projetos;", len(sem_foto), "sem foto:", sem_foto[:15])


if __name__ == "__main__":
    projetos() if sys.argv[1:] == ["projetos"] else main()
