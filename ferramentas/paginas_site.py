"""Monta as 3 paginas do Radar STW: /alertas/, /diarias/ e /loja/. Cada uma com titulo, descricao e resumo proprios
em texto no HTML (o Google le sem rodar a pagina).

O molde e docs/alertas/index.html: e SO ele que se edita a mao. Este programa troca nele o que fica entre marcadores
e gera docs/diarias/index.html e docs/loja/index.html (nunca editar esses dois), docs/alertas/resumos.json e docs/sitemap.xml.
Roda depois dos alertas do dia (site_alertas.py), a cada rodada do Salve o Mundo (stw.yml) e no gerar_diarias.py.
Uso: python ferramentas/paginas_site.py"""
import html, json, os, re, sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_alertas

RAIZ = "https://lourivaloficial.github.io/ALERTA-STW/"
BRASILIA = timezone(timedelta(hours=-3))
GRUPOS = {"destruicao": "Destruição", "vigilancia": "Vigilância", "exterminio": "Extermínio",
          "especialista": "Especialista", "outras": "Outras"}
MAPAS_PT = {"Canny Valley": "Vale Cinzento", "Twine Peaks": "Picos Tortuosos"}      # como a aba Diarias escreve

# titulo e h1 tambem estao no texto do index.html (tit_h/tit_loja/tit_dia e sub/sub_loja/sub_dia): mudar nos dois
PAGINAS = {
    "alertas": {
        "titulo": "Alertas de V-Bucks do Salve o Mundo hoje | Radar STW", "h1": ("sub", "Alertas de V-Bucks do Salve o Mundo de hoje"),
        "descricao": "Veja os alertas do Salve o Mundo de hoje: tem V-Bucks? Missões 4x, heróis e sobreviventes lendários, com filtro por mapa, categoria e poder. Atualiza todo dia às 21h, horário de Brasília.",
        "pt": ("Alertas do Salve o Mundo",
               "O Radar STW mostra os alertas de V-Bucks do Salve o Mundo, o modo de missões do Fortnite, em português: se tem V-Bucks no dia ou não, as missões 4x de materiais, os heróis lendários, os sobreviventes e os defensores, com os nomes usados no jogo.",
               "Os alertas mudam todo dia às 21h (horário de Brasília). Dá para filtrar por mapa, categoria e poder e instalar no celular."),
        "en": ("Save the World alerts",
               "Radar STW shows Fortnite Save the World mission alerts: V-Bucks, 4x material missions, legendary heroes, survivors and defenders.",
               "Alerts change every day at 9 PM (Brasília time). Filter by map, category and power, and install it on your phone.")},
    "diarias": {
        "titulo": "Diárias do Salve o Mundo: onde fazer cada uma | Radar STW", "h1": ("sub_dia", "Diárias do Salve o Mundo: ache a missão de hoje para fazer a sua"),
        "descricao": "As 38 diárias do Salve o Mundo em português: onde achar ursos, gnomos, TVs, servidores e cofres, e qual missão do dia fecha a sua mais rápido. Sugestões novas todo dia às 21h.",
        "pt": ("Diárias do Salve o Mundo",
               "Cada conta recebe uma diária por dia no Salve o Mundo, sorteada entre 38. Aqui você acha a sua, vê o que ela pede, em que zona procurar e qual missão do dia serve.",
               "As sugestões de missão mudam todo dia às 21h (horário de Brasília), junto com as missões do jogo."),
        "en": ("Save the World daily quests",
               "Each account gets one daily quest per day, drawn from 38. Find yours, see what it asks for, which zone to search and which of the day's missions works.",
               "Mission suggestions change every day at 9 PM (Brasília time), along with the in-game missions.")},
    "loja": {
        "titulo": "Loja do Salve o Mundo: itens da semana, heróis e armas | Radar STW", "h1": ("sub_loja", "Loja do Salve o Mundo: itens semanais, heróis e armas"),
        "descricao": "O que tem na loja do Salve o Mundo: itens da semana, heróis, armas e materiais, com o preço em ouro e até quando cada parte vale. Em português.",
        "pt": ("Loja do Salve o Mundo",
               "A loja do Salve o Mundo vende heróis, armas, armadilhas e materiais em troca de ouro, a moeda que você ganha jogando as missões.",
               "Os itens mudam às 21h (horário de Brasília) do dia em que cada parte vence. A data de cada uma aparece junto dos itens."),
        "en": ("Save the World shop",
               "The Save the World shop sells heroes, weapons, traps and materials for gold, the currency you earn by playing missions.",
               "Items change at 9 PM (Brasília time) on the day each section ends. Each section shows its own end date.")}}


def t(s):
    return html.escape(str(s), quote=False)


def ddmm(iso):
    return f"{iso[8:10]}/{iso[5:7]}"


def ler(pasta, nome):
    try:
        with open(os.path.join(pasta, nome), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def resumo_diarias(dia):
    """As missoes do dia que servem para as diarias, por zona. So campanha (a aba nunca sugere aventura)."""
    zonas, missoes = dia.get("zonas") or {}, {}
    for l in dia.get("todas") or []:
        if not l.get("aventura") and l.get("mid"):
            missoes[l["mid"]] = l
    partes = []
    for chave, nome in (("urbana", "urbana"), ("suburbana", "suburbana"), ("industrial", "industrial"),
                        ("floresta", "de floresta"), ("pradaria", "de pradaria")):
        L = [m for mid, m in missoes.items() if zonas.get(mid) == chave]
        if L:
            menor = min(L, key=lambda m: m["poder"])
            partes.append(f"{len(L)} em zona {nome} (a mais fácil tem poder {menor['poder']}, em {MAPAS_PT.get(menor['mapa'], menor['mapa'])})")
    if not partes:
        return ""
    data = ddmm(dia["data"])
    frase = f"Missões de {data} que servem para as diárias: " + "; ".join(partes) + "."
    n = sum(m["missao"] == "resgate os sobreviventes" for m in missoes.values())
    if n:
        frase += f" Para salvar sobreviventes, tem {n} Resgate os Sobreviventes."
    return f'<p class="hojeres">{t(frase)} Valem até às 21h de {data} (Brasília).</p>'


def resumo_loja(loja, agora):
    """Os itens que valem agora, com preco em ouro. Parte vencida nao aparece (a pagina tambem nao mostra)."""
    h = ""
    for chave, nome in (("semanal", "Itens da semana"), ("herois", "Heróis"), ("armas", "Armas")):
        sec = ((loja or {}).get("secoes") or {}).get(chave)
        fim = sec and sec.get("fim") and datetime.fromisoformat(sec["fim"]).astimezone(BRASILIA)
        if not sec or not sec.get("itens") or (fim and fim <= agora):
            continue
        itens = []
        for i in sorted(sec["itens"], key=lambda i: -i["preco"]):
            q = f" x{i['quantidade']}" if (i.get("quantidade") or 1) > 1 else ""
            x = f"{i['nome']}{q} ({i['preco']:,} de ouro)".replace(",", ".")
            if x not in itens:
                itens.append(x)
        hora = fim and (f"{fim.hour}h" + (f"{fim.minute:02d}" if fim.minute else ""))
        h += f'<p class="hojeres"><b>{nome}</b>' + (f", até {fim:%d/%m} às {hora} (Brasília)" if fim else "") + f": {t(', '.join(itens))}.</p>"
    return h


def sobre(p, lingua, resumo=""):
    titulo, um, dois = PAGINAS[p][lingua]
    return f"<h2>{t(titulo)}</h2>{resumo}<p>{t(um)}</p><p>{t(dois)}</p>"


def cabeca(p):
    d, url = PAGINAS[p], RAIZ + p + "/"
    a = lambda s: html.escape(s, quote=True)
    ld = {"@context": "https://schema.org", "@type": "WebApplication" if p == "alertas" else "WebPage", "name": "Radar STW" if p == "alertas" else d["titulo"],
          "url": url, "description": d["descricao"], "inLanguage": "pt-BR"}
    if p == "alertas":
        ld.update(applicationCategory="GameApplication", operatingSystem="Web", offers={"@type": "Offer", "price": "0", "priceCurrency": "BRL"})
    else:
        ld["isPartOf"] = {"@type": "WebSite", "name": "Radar STW", "url": RAIZ + "alertas/"}
    img = RAIZ + "alertas/img/og.jpg"
    return "\n".join([
        f"<title>{t(d['titulo'])}</title>", f'<meta name="description" content="{a(d["descricao"])}">',
        f'<link rel="canonical" id="canonica" href="{url}">',
        '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False, separators=(",", ":")) + "</script>",
        f'<meta property="og:type" content="website"><meta property="og:site_name" content="Radar STW"><meta property="og:title" content="{a(d["titulo"])}"><meta property="og:description" content="{a(d["descricao"])}"><meta property="og:url" content="{url}"><meta property="og:image" content="{img}">',
        f'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{a(d["titulo"])}"><meta name="twitter:description" content="{a(d["descricao"])}"><meta name="twitter:image" content="{img}">'])


def guia(lista):
    return "".join(f"<h4>{nome}</h4>" + "".join(
        f'<p><b>{t(d["nome_pt"])}</b>: {t(d["pede"])}. {t(d["onde"])} {t(d.get("dica", ""))}</p>' for d in lista if d["grupo"] == g)
        for g, nome in GRUPOS.items())


def trocar(texto, padrao, novo):
    saida, n = re.subn(padrao, lambda m: m[1] + novo + m[2], texto, flags=re.S)
    if n != 1:
        raise RuntimeError(f"molde do site: esperava 1 lugar para {padrao!r}, achei {n}")
    return saida


def montar(molde, p, sobre_pt, lista):
    """A pagina p a partir do molde. Vale para qualquer pagina como entrada do proprio molde (pode repetir)."""
    x = trocar(molde, r"(<!--cabeca:ini-->).*?(<!--cabeca:fim-->)", "\n" + cabeca(p) + "\n")
    x = trocar(x, r"(<!--sobre:ini-->).*?(<!--sobre:fim-->)", sobre_pt)
    x = trocar(x, r"(<!--diarias:ini-->).*?(<!--diarias:fim-->)", guia(lista) if p == "diarias" else "")
    chave, h1 = PAGINAS[p]["h1"]
    x = trocar(x, r'(<h1 class="sub" )data-t="\w+">[^<]*(</h1>)', f'data-t="{chave}">{t(h1)}')
    for k, ident in (("alertas", "alertas"), ("loja", "lojaTab"), ("diarias", "diariasTab")):
        x = trocar(x, rf'(<div id="{ident}")(?: hidden)?(>)', "" if k == p else " hidden")
        x = trocar(x, rf'(<a class="aba)(?: on)?(" data-a="{k}")', " on" if k == p else "")
    x = trocar(x, r"(<!--base:ini-->).*?(<!--base:fim-->)", "" if p == "alertas" else '<base href="../alertas/">')
    return x


def escrever(caminho, texto):
    try:
        with open(caminho, encoding="utf-8", newline="") as f:
            if f.read() == texto:
                return
    except OSError:
        pass
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho + ".tmp", "w", encoding="utf-8", newline="") as f:
        f.write(texto)
    os.replace(caminho + ".tmp", caminho)
    print("pagina:", os.path.relpath(caminho))


def gerar(pasta=site_alertas.PASTA, agora=None):
    agora = agora or datetime.now(BRASILIA)
    arq = os.path.join(pasta, "index.html")
    if not os.path.exists(arq):
        return
    with open(arq, encoding="utf-8", newline="") as f:
        molde = f.read()
    nl = "\r\n" if "\r\n" in molde else "\n"
    molde = molde.replace("\r\n", "\n")
    dia, loja, lista = ler(pasta, "alertas.json"), ler(pasta, "loja.json"), ler(pasta, "diarias.json") or []
    if not dia:
        raise RuntimeError("alertas.json nao abriu: paginas ficam como estavam")
    resumos = {"alertas": f'<p class="hojeres">{t(site_alertas.frase_do_dia(dia))}</p>',
               "diarias": resumo_diarias(dia), "loja": resumo_loja(loja, agora)}
    textos = {p: {"pt": sobre(p, "pt", resumos[p]), "en": sobre(p, "en")} for p in PAGINAS}
    prontas = {p: montar(molde, p, textos[p]["pt"], lista).replace("\n", nl) for p in PAGINAS}   # monta tudo antes de gravar
    docs = os.path.dirname(os.path.abspath(pasta))
    for p, x in prontas.items():
        escrever(os.path.join(docs, p, "index.html") if p != "alertas" else arq, x)
        if p != "alertas":
            escrever(os.path.join(docs, p, "sw.js"), '// gerado por ferramentas/paginas_site.py: abre esta pagina sem internet\nimportScripts("../alertas/sw.js");\n')
    escrever(os.path.join(pasta, "resumos.json"), json.dumps(textos, ensure_ascii=False, indent=1) + "\n")
    mod = {"alertas": dia["data"], "diarias": dia["data"], "loja": str((loja or {}).get("atualizado") or dia["data"])[:10]}
    mapa = lambda ps: ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        f"  <url><loc>{RAIZ}{p}/</loc><lastmod>{mod[p]}</lastmod></url>\n" for p in ps) + "</urlset>\n")
    escrever(os.path.join(docs, "sitemap.xml"), mapa(PAGINAS))
    escrever(os.path.join(pasta, "sitemap.xml"), mapa(["alertas"]))      # o que ja foi enviado ao Google: so pode listar /alertas/


if __name__ == "__main__":
    gerar()
