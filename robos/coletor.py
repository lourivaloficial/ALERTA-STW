"""Coletor de noticias do Fortnite: le canais PUBLICOS do Telegram (pagina t.me/s/<canal>, sem conta nem senha),
cruza com a Epic oficial e a loja real e entrega tudo no Drive (Lorivas/Notícias Fortnite) para o Muse revisar.
NAO posta no grupo: quem filtra, reescreve e posta e o Muse.

Regras (pacote de 17/12/2026):
  - so e "confirmado" o que a Epic oficial (noticias do jogo) ou a loja real confirma; o resto vai como NAO CONFIRMADO;
  - um canal sozinho nunca confirma; nada de data nem preco inventado (so o que o canal escreveu, citado como dele);
  - correcao de canal e marcada como correcao, nao como noticia nova;
  - assunto que ja saiu no grupo ou que ja foi coletado no dia nao entra de novo (duvida = nao entrega);
  - nao varre perto da virada da loja (20:50 a 21:15 de Brasilia).

Fontes em robos/coletor_fontes.json: {"telegram": ["nome_do_canal", ...], "rss": [{"nome", "url", "tipo"}]}.
  tipo "datamine" = feed do GitHub Fortnite-Datamining (item novo na API da Epic: nunca confirmado so por ele);
  tipo "site" = Dexerto, Fortnite Insider (so texto e link; midia NUNCA, tem marca/credito do site).
  Mesmo assunto de varias fontes = UMA pasta so, com todas as fontes no dados.json. Fonte que cair 3 ciclos
  seguidos passa a ser lida pela "alternativa" dela (Google Noticias, espelho), com 1 aviso na queda e 1 na volta.
Teste sem enviar:  python robos/coletor.py teste <pagina.html>   (le uma pagina salva e mostra o que entregaria)
"""
import aviso
import html, json, os, re, sys, urllib.request
import xml.etree.ElementTree as ET
from itertools import zip_longest
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import assuntos

AQUI = os.path.dirname(os.path.abspath(__file__))
FONTES = os.path.join(AQUI, "coletor_fontes.json")
ESTADO = "estado/coletor_estado.json"
UA = {"User-Agent": "Mozilla/5.0 (alertas-lorivas)"}
BRT = timezone(timedelta(hours=-3))
URL_NOTICIAS = "https://fortnite-api.com/v2/news/br?language=pt-BR"
URL_LOJA = "https://fortnite-api.com/v2/shop?language=pt-BR"
MAX_POR_RODADA = 8
MAX_MP4_MB = 80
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


# ---------- feeds RSS (somam as fontes de Telegram; nunca derrubam o coletor) ----------
GUIA = re.compile(r"\b(how to|guide|tutorial|tips?|tricks?|best (loadouts?|weapons?|skins?|places?|spots?)|tier list|"
                  r"top \d+|where to (find|get)|walkthrough|explained|all (the )?(fortnite )?.{0,60}"
                  r"(rewards|locations|challenges|quests|skins|codes|presents|items)|every .{0,40}(location|skin|reward)|"
                  r"cheat ?sheet|checklist|what is|what are|list of|answers?|hints?|wordle|octordle|quordle|connections|crossword|puzzle)\b", re.I)
GUIA_CATEGORIA = {"guides", "guide", "tips", "how to", "tutorials"}
VAZADORES = re.compile(r"\b(HYPEX|ShiinaBR|Shiina|iFireMonkey|FireMonkey|SosaFN|Lucas7yoshi|Wensoing|SypherPK|"
                       r"Fortnite ?Status|Hypex)\b", re.I)


def ler_rss(xml_bytes, nome):
    """[{id, data, titulo, texto, link, categorias[]}] de um feed RSS 2.0 (so o resumo curto, nunca a materia toda)."""
    raiz = ET.fromstring(xml_bytes)
    itens = []
    for it in raiz.iter("item"):
        def t(tag):
            e = it.find(tag)
            return (e.text or "").strip() if e is not None and e.text else ""
        titulo = html.unescape(t("title"))
        resumo = html.unescape(re.sub(r"<[^>]+>", " ", t("description")))
        resumo = re.sub(r"\s+", " ", resumo).strip()[:400]
        guid = t("guid") or t("link") or titulo
        itens.append({"id": f"rss:{nome}:{guid}", "data": t("pubDate"), "titulo": titulo, "texto": resumo,
                      "link": t("link"), "categorias": [html.unescape((c.text or "").strip()).lower() for c in it.findall("category")]})
    return itens


ESCOPOS_DATAMINE = ("BR Cosmetics", "News", "Playlists", "Cars", "Jam Tracks")      # "Item Shop" sozinho e coberto pelo robo da loja


def titulo_datamine(titulo):
    """Titulo do commit do Datamining -> frase legivel, ou '' quando nao traz item novo de verdade
    (so Item Shop, Epic Content Pages, AES Keys ou Build update nao viram noticia)."""
    m = re.match(r"^(.*?)\s+-\s+\+(\d+) new \((.*)\)(?:\s+-\s+-\d+ removed)?\s*$", titulo)
    if not m or not any(e in m.group(1) for e in ESCOPOS_DATAMINE):
        return ""
    lista = m.group(3)
    mais = re.search(r",?\s*\+(\d+) more\s*$", lista)
    nomes = [n.strip() for n in re.sub(r",?\s*\+\d+ more\s*$", "", lista).split(",") if n.strip()]
    resto = f" (+{mais.group(1)} outros)" if mais else ""
    return f"Itens novos achados na API da Epic: {', '.join(nomes[:5])}{resto}"


def decidir_rss(it, fonte, tipo, fatos, estado, hoje):
    """(dict da entrega ou None, motivo). Guia/tutorial/lista nao e noticia. Duvida = nao entrega."""
    titulo = it["titulo"]
    if tipo == "datamine":
        titulo = titulo_datamine(titulo)
        if not titulo:
            return None, "commit do datamining sem cosmetico novo"
    else:
        if GUIA.search(titulo) or GUIA_CATEGORIA & set(it["categorias"]):
            return None, "guia/tutorial/lista nao e noticia"
    chave = " ".join(assuntos.palavras(titulo))
    if not chave:
        return None, "titulo sem palavras que identifiquem o assunto"
    texto = titulo + ("\n" + it["texto"] if it["texto"] and tipo != "datamine" else "")
    achou = VAZADORES.search(texto)
    leaker = {"hypex": "HYPEX", "shiina": "ShiinaBR", "shiinabr": "ShiinaBR", "ifiremonkey": "FireMonkey",
              "firemonkey": "FireMonkey"}.get(achou.group(1).lower(), achou.group(1)) if achou else ""
    repetido = achar_assunto(estado, hoje, titulo)
    if not repetido and assuntos.ja_saiu(titulo):
        return None, "assunto ja saiu no grupo"
    if not repetido and ja_postado(titulo):
        return None, "assunto ja postado no grupo nas ultimas 48h (sem fato novo)"
    confirmado, prova = cruzar(texto, fatos)
    return {"titulo": titulo, "chave": chave, "confirmado": confirmado, "prova": prova, "correcao": False,
            "fonte": fonte, "repetido": repetido, "leaker": leaker, "tipo": tipo, "texto": texto, "link": it["link"]}, ""


def parecido(meus, outras):
    """Mesmo assunto: 2+ palavras que identificam em comum, ou 1 quando um dos titulos e curtinho (<=2 palavras)."""
    comuns = set(meus) & set(outras)
    return len(comuns) >= 2 or (bool(comuns) and min(len(meus), len(outras)) <= 2)


def achar_assunto(estado, hoje, titulo):
    """Entrada (hoje ou ontem) de estado['pastas'] que trata do mesmo assunto. Compara assunto, nao so link."""
    meus = set(assuntos.palavras(titulo))
    for dia in sorted(estado.get("pastas", {}), reverse=True):
        for ent in estado["pastas"][dia]:
            if parecido(meus, ent["p"]):
                return ent
    return None


def ja_postado(titulo, horas=48, arquivo="estado/postador_estado.json"):
    """Titulo do que o postador JA POSTOU no grupo nas ultimas `horas` que trata do mesmo assunto (ou '').
    Nao cria pasta de assunto repetido: cada pasta repetida e leitura e conferencia a toa."""
    meus = set(assuntos.palavras(titulo))
    try:
        postados = json.load(open(arquivo, encoding="utf-8")).get("postados", {})
    except Exception:
        return ""
    limite = datetime.now(timezone.utc) - timedelta(hours=horas)
    for info in postados.values():
        try:
            if datetime.fromisoformat(info["quando"]) < limite:
                continue
        except Exception:
            continue
        assunto = re.sub(r"^.*?/\d{1,2}h\d{2}\s*-\s*", "", info.get("nome", ""))
        if parecido(meus, assuntos.palavras(assunto)):
            return assunto
    return ""


def lembrar_assunto(estado, hoje, titulo, entrega_ret, fonte):
    estado.setdefault("pastas", {}).setdefault(hoje, []).append(
        {"p": assuntos.palavras(titulo), "dia": entrega_ret[0] if entrega_ret else "",
         "pasta": entrega_ret[1] if entrega_ret else "", "fontes": [fonte], "titulo": titulo})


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
    corrige = bool(CORRECAO.search(texto))
    repetido = None if corrige else achar_assunto(estado, hoje, titulo)
    # Video de skin/gesto nunca e descartado por assunto repetido: cai no Drive com midia_limpa=false e o Muse confere
    if chave in estado["assuntos_do_dia"].get(hoje, []) and not corrige and not repetido and not m["video"]:
        return None, "assunto ja coletado hoje"
    if not repetido and assuntos.ja_saiu(titulo) and not corrige and not m["video"]:
        return None, "assunto ja saiu no grupo"
    if not repetido and not corrige and not m["video"] and ja_postado(titulo):      # video novo pode completar o post
        return None, "assunto ja postado no grupo nas ultimas 48h (sem fato novo)"
    confirmado, prova = cruzar(texto, fatos)
    return {"titulo": titulo, "chave": chave, "confirmado": confirmado, "prova": prova,
            "correcao": corrige, "fonte": f"Canal {canal} (Telegram)", "repetido": repetido, "leaker": "",
            "link": m["link"], "texto": texto}, ""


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


def entregar(m, d, idioma="", usa_midia=True, outras=()):
    """Entrega no Drive. outras = [{"nome","link"}] das demais fontes do mesmo assunto. Devolve (ok, retorno do Drive)."""
    import entrega
    jpgs, extras = baixar_midia(m) if usa_midia else ([], [])
    if usa_midia and not jpgs and not extras:
        print("midia nao baixou, tento na proxima rodada:", m["id"])
        return False, None
    marca_tipo = "CORREÇÃO de canal (não é notícia nova)" if d["correcao"] else (
        "CONFIRMADO" if d["confirmado"] else "NÃO CONFIRMADO (vazamento ou informação de canal)")
    corpo = (f"{marca_tipo}\nFonte: {d['fonte']}\n"
             + (f"Confirmação: {d['prova']} (cobre só a existência do assunto; preço, data e detalhes do texto o Muse confere)\n" if d["confirmado"] else "Confirmação: nenhuma (só o canal diz)\n")
             + ("MÍDIA DO CANAL NÃO FOI COPIADA: as imagens e vídeos dele têm a marca do canal. Não usar; "
                "buscar arte oficial da Epic ou da loja para ilustrar.\n" if not usa_midia else "")
             + ("MÍDIA DO CANAL: NÃO é considerada limpa (midia_limpa=false). Conferir se tem marca do canal "
                "ou trocar por arte oficial antes de postar.\n" if usa_midia else "")
             + (f"Idioma do canal: {idioma} (o Muse traduz e reescreve)\n" if idioma else "")
             + f"\nO canal escreveu:\n{m['texto']}\n")
    ret = entrega.noticia(d["titulo"], corpo, d["fonte"], d["confirmado"], jpgs, m["link"], bool(extras), extras=extras,
                          sem_midia=not usa_midia, fontes=list(outras), leaker=d.get("leaker", ""),
                          limpa=False, motivo_midia="midia copiada de canal que republica dataminer: pode ter marca "
                          "do canal (ex.: iannzits); nao e limpa ate o Nikito conferir ou trocar por arte oficial")
    return ret is not None, ret          # None = o Drive nao gravou: volta na proxima rodada


def entregar_rss(d, outras=()):
    """Materia de feed: so titulo, resumo curto e link; midia nunca (midia_limpa=false, o Nikito decide)."""
    import entrega
    tipo_txt = ("Achado nos arquivos da API da Epic (datamine): NÃO CONFIRMADO até a loja real ou a Epic mostrarem"
                if d["tipo"] == "datamine" else
                ("CONFIRMADO" if d["confirmado"] else "NÃO CONFIRMADO (site republicando informação de terceiros)"))
    corpo = (f"{tipo_txt}\nFonte: {d['fonte']}\n"
             + (f"Confirmação: {d['prova']} (cobre só a existência do assunto)\n" if d["confirmado"] else "Confirmação: nenhuma\n")
             + (f"Vazamento atribuído a: {d['leaker']}\n" if d["leaker"] else "")
             + "SEM MÍDIA: imagens e vídeos de site têm marca/crédito deles. Não usar; buscar arte oficial.\n"
             + f"\nResumo da fonte (idioma original: inglês; o Muse traduz e reescreve):\n{d['texto']}\n")
    ret = entrega.noticia(d["titulo"], corpo, d["fonte"], d["confirmado"], [], d["link"], False, sem_midia=True,
                          fontes=list(outras), leaker=d["leaker"])
    return ret is not None, ret


FALHAS_PARA_ROTA = 3          # leituras seguidas com erro (~1h): tenta a rota alternativa da fonte e avisa 1 vez
IDADE_MAX_H = 24              # na rota alternativa e na volta da fonte so entra o que saiu nas ultimas 24h


def avisar_dono(texto, chave=None):
    """Aviso no privado do dono (nunca no grupo); sem as chaves do Telegram so registra no log."""
    if aviso.ja_foi(texto, chave):
        print("aviso ja mandado hoje:", texto); return
    token, chat = os.environ.get("TELEGRAM_TOKEN", ""), os.environ.get("TELEGRAM_CHAT_ID", "")
    if not (token and chat):
        print("aviso (sem chave do Telegram):", texto); return
    try:
        def chamar(metodo, corpo):
            req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{metodo}", data=json.dumps(corpo).encode(),
                                         headers={"Content-Type": "application/json"})
            return json.loads(urllib.request.urlopen(req, timeout=30).read().decode())["result"]
        dono = next(a["user"]["id"] for a in chamar("getChatAdministrators", {"chat_id": chat}) if a["status"] == "creator")
        chamar("sendMessage", {"chat_id": dono, "text": texto})
        aviso.anotar(texto, chave)
    except Exception as e:
        print("nao consegui avisar o dono:", repr(e))


def causa_da_falha(e):
    """A falha em portugues, para o aviso e para o log."""
    codigo = getattr(e, "code", None)
    if codigo and (getattr(e, "headers", None) or {}).get("cf-mitigated"):
        return f"o site ligou a verificação anti-robô da Cloudflare (erro {codigo})"
    if codigo:
        return {403: "o site recusou o acesso (erro 403)", 404: "a página saiu do ar (erro 404)",
                429: "o site limitou as leituras (erro 429)"}.get(codigo, f"o site respondeu erro {codigo}")
    if isinstance(e, ET.ParseError):
        return "a página veio num formato que não dá para ler"
    return f"sem resposta do site ({type(e).__name__})"


def tempo_fora(info):
    try:
        h = (datetime.now(BRT) - datetime.fromisoformat(info["desde"])).total_seconds() / 3600
        return f"{h * 60:.0f} min" if h < 1 else f"{h:.0f} h"
    except (KeyError, ValueError):
        return "tempo não anotado"


def ler_com_rota(estado, fonte, principal, alternativa=None):
    """Le a fonte pela rota normal; com FALHAS_PARA_ROTA falhas seguidas, pela alternativa.
    Devolve (o que leu ou None, "normal" | "volta" | "alternativa" | ""). Avisa 1 vez quando cai, 1 vez se a alternativa
    tambem parar e 1 vez quando a fonte volta. Tudo fica no log."""
    falhas, quedas = estado.setdefault("falhas_feed", {}), estado.setdefault("quedas", {})
    try:
        lido = principal()
    except Exception as e:
        causa = causa_da_falha(e)
    else:
        info = quedas.pop(fonte, {})
        n = falhas.pop(fonte, 0)
        if n:
            print(f"FONTE VOLTOU: {fonte} | fora por {tempo_fora(info)}, {n} ciclos | destravou: a leitura normal voltou a responder")
        if info.get("avisado"):
            avisar_dono(f"✅ A fonte “{fonte}” voltou a ser lida pelo caminho normal. Ficou {tempo_fora(info)} fora.",
                        f"fonte-voltou:{fonte}:{info.get('desde')}")
        return lido, "volta" if n >= FALHAS_PARA_ROTA else "normal"
    falhas[fonte] = falhas.get(fonte, 0) + 1
    info = quedas.setdefault(fonte, {"desde": datetime.now(BRT).isoformat(timespec="minutes")})
    info["causa"] = causa
    print(f"FONTE FALHOU: {fonte} | {causa} | {falhas[fonte]} ciclos seguidos, desde {info['desde']}")
    if falhas[fonte] < FALHAS_PARA_ROTA:
        return None, ""
    lido = None
    if alternativa:
        try:
            lido = alternativa()
            info["rota_falhas"] = 0
            print(f"ROTA ALTERNATIVA ok: {fonte}")
        except Exception as e:
            info["rota_falhas"] = info.get("rota_falhas", 0) + 1
            print(f"ROTA ALTERNATIVA falhou: {fonte} | {causa_da_falha(e)}")
    if not info.get("avisado"):
        fim = ("Já estou lendo as notícias dela por outro caminho, sem parar o coletor." if lido is not None else
               "O outro caminho também não respondeu; tento de novo a cada ciclo. As outras fontes seguem normais.")
        avisar_dono(f"⚠️ O coletor não consegue ler a fonte “{fonte}”: {causa}. {fim} Só aviso de novo se isso mudar.",
                    f"fonte-caiu:{fonte}:{info['desde']}")
        info["avisado"] = "rota" if lido is not None else "sem rota"
    elif info["avisado"] == "rota" and info.get("rota_falhas", 0) >= FALHAS_PARA_ROTA:
        avisar_dono(f"⚠️ A fonte “{fonte}” ficou sem leitura: o outro caminho também parou de responder.",
                    f"fonte-sem-rota:{fonte}:{info['desde']}")
        info["avisado"] = "sem rota"
    elif info["avisado"] == "sem rota" and lido is not None:
        avisar_dono(f"✅ A fonte “{fonte}” voltou a ser lida, pelo outro caminho.", f"fonte-rota:{fonte}:{info['desde']}")
        info["avisado"] = "rota"
    return lido, "alternativa" if lido is not None else ""


def recente(it, horas=IDADE_MAX_H):
    """Item de feed publicado nas ultimas `horas` (sem data legivel = nao)."""
    try:
        d = parsedate_to_datetime(it["data"])
        d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - d <= timedelta(hours=horas)
    except (TypeError, ValueError):
        return False


def ler_rss_da_busca(xml_bytes, nome):
    """Feed do Google Noticias: tira o ' - Nome do site' do titulo e a descricao (e so o mesmo titulo de novo)."""
    itens = ler_rss(xml_bytes, nome)
    for it in itens:
        it["titulo"] = re.sub(r"\s+-\s+[^-]{2,40}$", "", it["titulo"])
        it["texto"] = ""
    return itens


def avisar_falha_entrega(estado, falhas, feitos):
    """Aviso no privado quando noticia nao entrou no Drive (ou a midia nao baixou). 1 aviso por parada: so avisa
    de novo depois que alguma entrega voltar a funcionar."""
    if falhas and not estado.get("avisei_entrega"):
        avisar_dono(f"⚠️ O coletor leu {len(falhas)} notícia(s), mas não conseguiu gravar no Drive (ou baixar a mídia). "
                    f"Não se perderam: ele tenta de novo nas próximas rodadas. Ex.: {falhas[0][:80]}")
        estado["avisei_entrega"] = True
    elif feitos and not falhas:
        estado.pop("avisei_entrega", None)


def ler_candidatos(cfg, estado, hoje, fatos_fn):
    """Le todas as fontes e devolve (candidatos, contagem por fonte, fatos). Fonte que cai so registra no log."""
    cands, contagem = [], {}
    fatos = None
    for entrada in cfg.get("telegram") or []:
        canal, nome, idioma = (entrada, entrada, "") if isinstance(entrada, str) else (
            entrada["canal"], entrada.get("nome") or entrada["canal"], entrada.get("idioma", ""))
        usa_midia = True if isinstance(entrada, str) else entrada.get("midia", True)
        rotulo = f"Canal {nome} (Telegram)"
        contagem.setdefault(rotulo, {"novos": 0, "entregues": 0, "somados": 0})
        pagina = lambda site: ler_pagina(abrir(f"https://{site}/s/{canal}").decode("utf-8", "replace"), canal)
        msgs, _ = ler_com_rota(estado, rotulo, lambda: pagina("t.me"), lambda: pagina("telegram.me"))
        if msgs is None:
            continue
        prefixo = (msgs[0]["id"].split("/")[0] if msgs else canal).lower() + "/"
        if not any(i.lower().startswith(prefixo) for i in estado["ids"]):
            estado["ids"] += [m["id"] for m in msgs]          # primeira vez: marca o que ja existe, nao entrega o passado
            print(f"{canal}: primeira leitura, {len(msgs)} mensagens marcadas como ja vistas")
            continue
        for m in msgs:
            if m["id"] in estado["ids"]:
                continue
            fatos = fatos if fatos is not None else fatos_fn()
            contagem[rotulo]["novos"] += 1
            usa = usa_midia or bool(m["video"])               # canal sem midia: o VIDEO ainda vai (midia_limpa=false)
            d, motivo = decidir(m, nome, fatos, estado, hoje, usa)
            estado["ids"].append(m["id"])
            if not d:
                print("pulei", m["id"], "-", motivo); continue
            cands.append({"d": d, "m": m, "idioma": idioma, "usa_midia": usa, "origem": "telegram", "rotulo": rotulo})
    for f in cfg.get("rss") or []:
        nome, url, tipo = f["nome"], f["url"], f.get("tipo", "site")
        contagem.setdefault(nome, {"novos": 0, "entregues": 0, "somados": 0})
        outra = f.get("alternativa")
        le_outra = ler_rss_da_busca if "news.google.com" in (outra or "") else ler_rss
        itens, rota = ler_com_rota(estado, nome, lambda: ler_rss(abrir(url, 40), nome),
                                   (lambda: le_outra(abrir(outra, 40), nome)) if outra else None)
        if itens is None:
            continue
        if not any(i.startswith(f"rss:{nome}:") for i in estado["ids"]):
            estado["ids"] += [i["id"] for i in itens]
            print(f"{nome}: primeira leitura, {len(itens)} itens marcados como ja vistos")
            continue
        if rota in ("alternativa", "volta"):                  # endereco dos itens muda de uma rota para a outra
            velhos = [i for i in itens if not recente(i)]
            if rota == "volta":
                estado["ids"] += [i["id"] for i in velhos if i["id"] not in estado["ids"]]
            itens = [i for i in itens if recente(i)]
        for it in itens:
            if it["id"] in estado["ids"]:
                continue
            fatos = fatos if fatos is not None else fatos_fn()
            contagem[nome]["novos"] += 1
            d, motivo = decidir_rss(it, nome, tipo, fatos, estado, hoje)
            estado["ids"].append(it["id"])
            if not d:
                print("pulei", nome, "-", it["titulo"][:70], "-", motivo); continue
            cands.append({"d": d, "m": it, "idioma": "inglês", "usa_midia": False, "origem": "rss", "rotulo": nome})
    return cands, contagem


def agrupar(cands):
    """Junta candidatos do mesmo assunto (entre fontes) numa lista so: [[cand, cand], ...]."""
    grupos = []
    for c in cands:
        meus = set(assuntos.palavras(c["d"]["titulo"]))
        for g in grupos:
            if parecido(meus, assuntos.palavras(g[0]["d"]["titulo"])):
                g.append(c)
                break
        else:
            grupos.append([c])
    por_fonte = {}                         # revezamento: cada fonte tem a vez antes de a mesma repetir (Dexerto e Insider
    for g in grupos:                       # nao ficam de fora quando os canais de Telegram trazem muita coisa)
        por_fonte.setdefault(g[0]["rotulo"], []).append(g)
    grupos = [g for rodada in zip_longest(*por_fonte.values()) for g in rodada if g]
    for g in grupos:                       # principal = quem traz midia dos canais com midia; depois a ordem de leitura
        g.sort(key=lambda c: not (c["origem"] == "telegram" and c["usa_midia"]))
    return grupos


def main():
    cfg = json.load(open(FONTES, encoding="utf-8"))
    if not (cfg.get("telegram") or cfg.get("rss")):
        print("nenhuma fonte configurada em coletor_fontes.json; nada a coletar"); return
    if na_virada_da_loja() and not os.environ.get("FORCAR"):
        print("virada da loja (20:50-21:15): nao varro agora"); return
    sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "ferramentas"))
    estado, hoje = ler_estado(), f"{datetime.now(BRT):%Y-%m-%d}"
    estado["assuntos_do_dia"] = {hoje: estado["assuntos_do_dia"].get(hoje, [])}      # so o dia de hoje
    ontem = f"{datetime.now(BRT) - timedelta(days=1):%Y-%m-%d}"
    estado["pastas"] = {d: v for d, v in estado.get("pastas", {}).items() if d in (hoje, ontem)}
    estado["pastas"].setdefault(hoje, [])
    cands, contagem = ler_candidatos(cfg, estado, hoje, fatos_oficiais)
    feitos = 0
    falhou_drive = []
    exemplos = []
    for g in agrupar(cands):
        c = g[0]
        d = c["d"]
        outras = list({o["d"]["fonte"]: {"nome": o["d"]["fonte"], "link": o["d"]["link"]}
                       for o in g[1:] if o["d"]["fonte"] != d["fonte"]}.values())
        leaker = next((o["d"]["leaker"] for o in g if o["d"].get("leaker")), "")
        d["leaker"] = leaker
        existente = next((o["d"]["repetido"] for o in g if o["d"].get("repetido")), None)
        if existente:                                       # assunto ja esta no Drive: soma as fontes novas na pasta
            for o in g:
                nome_f = o["d"]["fonte"]
                if nome_f in existente["fontes"]:
                    print("assunto ja coletado e a fonte ja esta na pasta:", nome_f, "-", o["d"]["titulo"][:60])
                    continue
                if existente.get("pasta"):
                    import entrega
                    if not entrega.acrescentar_fonte(existente["dia"], existente["pasta"], nome_f, o["d"]["link"], leaker):
                        estado["ids"].remove(o["m"]["id"])          # tenta de novo na proxima rodada
                        falhou_drive.append(o["d"]["titulo"])
                        continue
                existente["fontes"].append(nome_f)
                contagem[o["rotulo"]]["somados"] += 1
                print("somei a fonte", nome_f, "na pasta de", existente["titulo"][:60])
            continue
        if feitos >= MAX_POR_RODADA:
            for o in g:                                      # fica para a proxima rodada
                estado["ids"].remove(o["m"]["id"])
            continue
        if c["origem"] == "telegram":
            ok, ret = entregar(c["m"], d, c["idioma"], c["usa_midia"], outras)
        else:
            ok, ret = entregar_rss(d, outras)
        if not ok:
            falhou_drive.append(d["titulo"])
            for o in g:
                estado["ids"].remove(o["m"]["id"])
            continue
        fontes_nomes = [d["fonte"]] + [x["nome"] for x in outras]
        estado["assuntos_do_dia"][hoje].append(d["chave"])
        lembrar_assunto(estado, hoje, d["titulo"], ret, d["fonte"])
        estado["pastas"][hoje][-1]["fontes"] = fontes_nomes
        for o in g:
            contagem[o["rotulo"]]["entregues" if o is c else "somados"] += 1
        feitos += 1
        if not any(o["origem"] == "telegram" for o in g) and len(exemplos) < 3:
            exemplos.append(f"{d['fonte']}: {d['titulo'][:90]}")
        print("coletado:", d["titulo"], "|", "confirmado" if d["confirmado"] else "NAO confirmado",
              "|", " + ".join(fontes_nomes))
    avisar_falha_entrega(estado, falhou_drive, feitos)
    estado["ids"] = estado["ids"][-900:]
    gravar_estado(estado)
    print("\nRESUMO DO CICLO (itens novos lidos por fonte):")
    for nome, n in contagem.items():
        print(f"  {nome}: {n['novos']} novos, {n['entregues']} entregues como pasta, {n['somados']} somados em pasta de outra fonte")
    print("EXEMPLOS que os canais de Telegram nao tinham:", exemplos or "nenhum neste ciclo")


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
