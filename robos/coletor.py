"""Coletor de noticias do Fortnite: le canais PUBLICOS do Telegram (pagina t.me/s/<canal>, sem conta nem senha),
cruza com a Epic oficial e a loja real e entrega tudo no Drive (Lorivas/Notícias Fortnite) para o Muse revisar.
NAO posta no grupo: quem filtra, reescreve e posta e o Muse.

Regras (pacote de 17/12/2026):
  - so e "confirmado" o que a Epic oficial (noticias do jogo) ou a loja real confirma; o resto vai como NAO CONFIRMADO;
  - um canal sozinho nunca confirma; nada de data nem preco inventado (so o que o canal escreveu, citado como dele);
  - correcao de canal e marcada como correcao, nao como noticia nova;
  - assunto que ja saiu no grupo ou que ja foi coletado no dia nao entra de novo (duvida = nao entrega);
  - nao varre perto da virada da loja (20:50 a 21:15 de Brasilia).

Fontes em robos/coletor_fontes.json: {"telegram": ["nome_do_canal", ...]}  (nome publico, sem @).
Teste sem enviar:  python robos/coletor.py teste <pagina.html>   (le uma pagina salva e mostra o que entregaria)
"""
import html, json, os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone

import assuntos

AQUI = os.path.dirname(os.path.abspath(__file__))
FONTES = os.path.join(AQUI, "coletor_fontes.json")
ESTADO = "estado/coletor_estado.json"
UA = {"User-Agent": "Mozilla/5.0 (alertas-lorivas)"}
BRT = timezone(timedelta(hours=-3))
URL_NOTICIAS = "https://fortnite-api.com/v2/news/br?language=pt-BR"
URL_LOJA = "https://fortnite-api.com/v2/shop?language=pt-BR"
MAX_POR_RODADA = 6
MAX_MP4_MB = 40
CORRECAO = re.compile(r"\b(corre[cç][aã]o|corrigindo|errata|atualiza[cç][aã]o:|update:)", re.I)


def abrir(url, timeout=40):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


# ---------- leitura da pagina publica do canal ----------
def ler_pagina(pagina, canal):
    """Mensagens de uma pagina t.me/s/<canal>: [{id, data, texto, fotos[], video, link}]."""
    msgs = []
    for bloco in re.split(r'(?=<div class="tgme_widget_message_wrap)', pagina)[1:]:
        post = re.search(r'data-post="([^"]+)"', bloco)
        if not post or "service_message" in bloco[:300]:
            continue
        txt = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', bloco, re.S)
        texto = ""
        if txt:
            t = re.sub(r"<br\s*/?>", "\n", txt.group(1))
            texto = html.unescape(re.sub(r"<[^>]+>", "", t)).strip()
        fotos = re.findall(r"tgme_widget_message_photo_wrap[^>]*background-image:url\('([^']+)'\)", bloco)
        video = re.search(r'<video[^>]*src="([^"]+)"', bloco)
        quando = re.search(r'<time[^>]*datetime="([^"]+)"', bloco)
        ident = post.group(1)
        msgs.append({"id": ident, "data": quando.group(1) if quando else "", "texto": texto, "fotos": fotos,
                     "video": video.group(1) if video else "", "link": "https://t.me/" + ident})
    return msgs


ANUNCIO = re.compile(r"rainbet|casino|cassin[oò]|\bbet(ting)?\b|apostas?|scommess|\.com/?\s|use o c[oó]digo|promo code|codice sconto", re.I)
MOLDURA = re.compile(r"^[\W_]*(news|leaks?|itemshop|item shop|sezioni|sezione|loja|vazamentos?|noticias|notícias)?[\W_]*$", re.I)


def titulo_de(texto):
    """Primeira linha que diz alguma coisa: pula molduras de secao (➖🔺News🔺➖), @canais e links."""
    for linha in texto.splitlines():
        linha = re.sub(r"[\*_`#>]+", "", linha).strip()
        if MOLDURA.match(linha) or linha.startswith(("@", "http")) or len(re.findall(r"\w", linha)) < 6:
            continue
        return linha[:90]
    return ""


# ---------- cruzamento com o que a Epic e a loja confirmam ----------
def fatos_oficiais():
    """[(origem, texto)] da Epic (noticias do jogo) e da loja real de hoje (nomes de colecoes e itens)."""
    fatos = []
    try:
        for n in json.loads(abrir(URL_NOTICIAS))["data"].get("motds") or []:
            fatos.append(("Epic oficial (notícias do jogo)", f"{n.get('title', '')} {n.get('body', '')}"))
    except Exception as e:
        print("sem as noticias da Epic (nada sera confirmado por elas):", repr(e))
    try:
        entradas = json.loads(abrir(URL_LOJA, 60))["data"]["entries"]
        nomes = {}
        for e in entradas:
            sec = (e.get("layout") or {}).get("name") or ""
            itens = [i.get("name", "") for k in ("brItems", "cars", "tracks") for i in (e.get(k) or [])]
            nomes.setdefault(sec, set()).update(itens)
        for sec, itens in nomes.items():
            fatos.append(("Loja real de hoje", f"{sec} {' '.join(sorted(itens))}"))
    except Exception as e:
        print("sem a loja real (nada sera confirmado por ela):", repr(e))
    return fatos


COMUNS = set("""jogo jogos mais ainda ficar fica ficou sera serao tudo todo todos toda todas outro outra outros
sobre depois antes desde ate durante apos entre pela pelas pelo pelos esta estao esse essa isso aqui ali pode podem
vai vao tem tinha teve foram desse dessa deste desta quando onde qual quais muito muita muitos muitas agora ainda
disponivel disponiveis dispon\u00edvel dispon\u00edveis loja itens item novo nova novos novas""".split())
MIN_PALAVRAS = 3          # confirmar exige 3 palavras que identificam o assunto na mesma fonte oficial


def distintas(texto):
    return {p for p in assuntos.palavras(texto) if len(p) >= 5 and p not in COMUNS}


def cruzar(texto, fatos):
    """(confirmado, prova). Confirma so com 3+ palavras distintivas presentes na mesma fonte oficial (Epic ou loja).
    A confirmacao cobre a EXISTENCIA do assunto; os detalhes do texto (preco, data, promessa) o Muse confere."""
    meus = distintas(texto)
    melhor = (0, "")
    for origem, base in fatos:
        comuns = meus & distintas(base)
        if len(comuns) > melhor[0]:
            melhor = (len(comuns), f"{origem}: {', '.join(sorted(comuns)[:5])}")
    ok = melhor[0] >= MIN_PALAVRAS
    return ok, melhor[1] if ok else ""


# ---------- estado ----------
def ler_estado():
    try:
        return json.load(open(ESTADO, encoding="utf-8"))
    except Exception:
        return {"ids": [], "assuntos_do_dia": {}}


def gravar_estado(e):
    os.makedirs("estado", exist_ok=True)
    json.dump(e, open(ESTADO, "w", encoding="utf-8"), ensure_ascii=False)


def na_virada_da_loja(agora=None):
    a = (agora or datetime.now(BRT)).hour * 60 + (agora or datetime.now(BRT)).minute
    return 20 * 60 + 50 <= a <= 21 * 60 + 15


# ---------- decisao e entrega ----------
def decidir(m, canal, fatos, estado, hoje, usa_midia=True):
    """Devolve dict da entrega ou (None, motivo). Duvida = nao entrega."""
    texto = m["texto"]
    linhas = [l for l in texto.splitlines() if not ANUNCIO.search(l)]       # rodape de patrocinio sai; a noticia fica
    texto = m["texto"] = "\n".join(linhas).strip()
    if usa_midia and not (m["fotos"] or m["video"]):
        return None, "sem midia (noticia sem imagem ou video nao entra)"
    titulo = titulo_de(texto)
    if not titulo:
        return None, "sem titulo legivel"
    chave = " ".join(assuntos.palavras(titulo))
    if not chave:
        return None, "titulo sem palavras que identifiquem o assunto"
    if chave in estado["assuntos_do_dia"].get(hoje, []) and not CORRECAO.search(texto):
        return None, "assunto ja coletado hoje"
    if assuntos.ja_saiu(titulo) and not CORRECAO.search(texto):
        return None, "assunto ja saiu no grupo"
    confirmado, prova = cruzar(texto, fatos)
    return {"titulo": titulo, "chave": chave, "confirmado": confirmado, "prova": prova,
            "correcao": bool(CORRECAO.search(texto)), "fonte": f"Canal {canal} (Telegram)"}, ""


def baixar_midia(m):
    jpgs, extras = [], []
    for u in m["fotos"][:5]:
        try:
            jpgs.append(abrir(u))
        except Exception as e:
            print("foto nao baixou:", repr(e))
    if m["video"]:
        try:
            dados = abrir(m["video"], 120)
            if len(dados) <= MAX_MP4_MB * 1024 * 1024:
                extras.append(("01.mp4", dados))
        except Exception as e:
            print("video nao baixou:", repr(e))
    return jpgs, extras


def entregar(m, d, idioma="", usa_midia=True):
    import entrega
    jpgs, extras = baixar_midia(m) if usa_midia else ([], [])
    if usa_midia and not jpgs and not extras:
        print("midia nao baixou, tento na proxima rodada:", m["id"])
        return False
    marca_tipo = "CORREÇÃO de canal (não é notícia nova)" if d["correcao"] else (
        "CONFIRMADO" if d["confirmado"] else "NÃO CONFIRMADO (vazamento ou informação de canal)")
    corpo = (f"{marca_tipo}\nFonte: {d['fonte']}\n"
             + (f"Confirmação: {d['prova']} (cobre só a existência do assunto; preço, data e detalhes do texto o Muse confere)\n" if d["confirmado"] else "Confirmação: nenhuma (só o canal diz)\n")
             + ("MÍDIA DO CANAL NÃO FOI COPIADA: as imagens e vídeos dele têm a marca do canal. Não usar; "
                "buscar arte oficial da Epic ou da loja para ilustrar.\n" if not usa_midia else "")
             + (f"Idioma do canal: {idioma} (o Muse traduz e reescreve)\n" if idioma else "")
             + f"\nO canal escreveu:\n{m['texto']}\n")
    entrega.noticia(d["titulo"], corpo, d["fonte"], d["confirmado"], jpgs, m["link"], bool(extras), extras=extras,
                    sem_midia=not usa_midia)
    return True


def main():
    cfg = json.load(open(FONTES, encoding="utf-8"))
    canais = cfg.get("telegram") or []
    if not canais:
        print("nenhum canal configurado em coletor_fontes.json; nada a coletar"); return
    if na_virada_da_loja() and not os.environ.get("FORCAR"):
        print("virada da loja (20:50-21:15): nao varro agora"); return
    sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "ferramentas"))
    estado, hoje = ler_estado(), f"{datetime.now(BRT):%Y-%m-%d}"
    estado["assuntos_do_dia"] = {hoje: estado["assuntos_do_dia"].get(hoje, [])}      # so o dia de hoje
    fatos = None
    feitos = 0
    for entrada in canais:
        canal, nome, idioma = (entrada, entrada, "") if isinstance(entrada, str) else (
            entrada["canal"], entrada.get("nome") or entrada["canal"], entrada.get("idioma", ""))
        usa_midia = True if isinstance(entrada, str) else entrada.get("midia", True)
        try:
            msgs = ler_pagina(abrir(f"https://t.me/s/{canal}").decode("utf-8", "replace"), canal)
        except Exception as e:
            print(f"ATENCAO: nao consegui ler o canal {canal}:", repr(e)); continue
        prefixo = (msgs[0]["id"].split("/")[0] if msgs else canal).lower() + "/"
        if not any(i.lower().startswith(prefixo) for i in estado["ids"]):
            estado["ids"] += [m["id"] for m in msgs]          # primeira vez: marca o que ja existe, nao entrega o passado
            print(f"{canal}: primeira leitura, {len(msgs)} mensagens marcadas como ja vistas")
            continue
        for m in msgs:
            if m["id"] in estado["ids"] or feitos >= MAX_POR_RODADA:
                continue
            fatos = fatos if fatos is not None else fatos_oficiais()
            d, motivo = decidir(m, nome, fatos, estado, hoje, usa_midia)
            estado["ids"].append(m["id"])
            if not d:
                print("pulei", m["id"], "-", motivo); continue
            if entregar(m, d, idioma, usa_midia):
                estado["assuntos_do_dia"][hoje].append(d["chave"])
                feitos += 1
                print("coletado:", d["titulo"], "|", "confirmado" if d["confirmado"] else "NAO confirmado")
            else:
                estado["ids"].remove(m["id"])
    estado["ids"] = estado["ids"][-600:]
    gravar_estado(estado)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "teste":
        sys.stdout.reconfigure(encoding="utf-8")
        pagina = open(sys.argv[2], encoding="utf-8").read()
        msgs = ler_pagina(pagina, "teste")
        fatos = fatos_oficiais()
        est = {"assuntos_do_dia": {}}
        for m in msgs:
            d, motivo = decidir(m, "teste", fatos, est, "hoje")
            print(m["id"], "|", (d["titulo"], "confirmado" if d["confirmado"] else "NAO confirmado", d["prova"]) if d else ("pulado: " + motivo))
    else:
        main()
