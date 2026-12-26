"""Salve o Mundo: Hora do Poder, loja semanal e noticias (atualizacoes, eventos e recompensas).

Uso normal:   python stw.py
Previa local: python stw.py previa <pasta>   (nao envia nada e nao grava estado)
"""
import html, io, json, os, re, sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from PIL import Image, ImageDraw, ImageFont, ImageOps

import alertas
import epic
import estudio
import fortnews as fn
import marca

URL_AGENDA = "https://fortnitedb.com/"
URL_FEED = "https://www.theclick.gg/category/games/fortnite-save-the-world/feed/"
URL_LOJA = "https://fortnitedb.com/save-the-world-store"
ESTADO = "estado/stw_estado.json"
SEM_FOTO = "https://b2.fortnitedb.com/file/peepoT/T-Icon-Schematic-CARD.png"  # quando o site nao tem a imagem
PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "arte")   # imagens e fontes
BRT = timezone(timedelta(hours=-3))
AVISAR_ANTES = 60        # minutos antes do inicio em que o aviso ja pode sair
AVISAR_DEPOIS = 30       # se o robo atrasar, ainda avisa ate tantos minutos depois do inicio
HORAS_NOTICIA = 72       # noticias mais velhas que isso sao ignoradas
NOTICIAS_POR_DIA = 2
# Loja do evento (herois e armas): o site nao informa quando acaba. Se souber (o jogo mostra),
# escreva aqui como "30/12/2026". Vazio = o post so diz desde quando esta na loja.
EVENTO_ATE = ""
VEZES_EVENTO = 3         # quantas vezes o mesmo quadro sai, no maximo
DIAS_ENTRE = 6           # dias entre uma repeticao e outra
# So entra noticia com uma destas palavras no titulo...
QUERO = ("patch notes", "update", "hotfix", "event", "reward", "season", "ventures", "twitch drops", "free")
# ...e nenhuma destas (guias).
NAO_QUERO = ("how to", "where to", "how do", "guide", "best ", "why ")
CLASSES = {"outlanders": "FORASTEIROS", "ninjas": "NINJAS", "soldiers": "SOLDADOS", "constructors": "CONSTRUTORES"}

BRANCO, AZUL, CONTORNO = marca.BRANCO, marca.CIANO, marca.MARINHO
DESTAQUE = marca.DESTAQUE
RODAPE = "\n\n💜 Use o código <b>lorivas</b>"


def baixar_texto(url):
    req = fn.urllib.request.Request(url, headers=fn.UA)
    return fn.abrir(req, 60).decode("utf-8", errors="replace")


# ---------- imagem ----------
def anton(tam):
    return ImageFont.truetype(os.path.join(PASTA, "Anton-Regular.ttf"), tam)


def _centro(im, y, texto, tam, cor, inicio=0):
    """Titulo inclinado, com contorno e sombra, centralizado entre `inicio` e a borda direita."""
    d = ImageDraw.Draw(im)
    f = anton(tam)
    while d.textlength(texto, font=f) > 1080 - inicio - 80 and tam > 30:
        tam -= 4
        f = anton(tam)
    borda, sombra = max(3, round(tam * 0.06)), max(3, round(tam * 0.07))
    alto = int(tam * 1.6) + 2 * borda + sombra
    camada = Image.new("RGBA", (im.width, alto))
    c = ImageDraw.Draw(camada)
    x = (inicio + im.width) / 2
    for desce, enche in ((sombra, CONTORNO), (0, cor)):
        c.text((x, borda + desce), texto, font=f, fill=enche, anchor="ma", stroke_width=borda, stroke_fill=CONTORNO)
    inclina = 0.18
    camada = camada.transform(camada.size, Image.AFFINE, (1, inclina, -inclina * alto / 2, 0, 1, 0), Image.BICUBIC)
    im.alpha_composite(camada, (0, max(0, y - borda)))


def por_logo(im, altura=250):
    """Logo grande no canto de cima; devolve onde o texto ao lado pode comecar."""
    lg = marca.logo(450, altura)
    if lg is None:
        return 0
    y = 20 + (altura - lg.height) // 2
    marca.sombra_de(im, lg, 28, y)
    im.alpha_composite(lg, (28, y))
    return 28 + lg.width


def banner(linhas, arte=None):
    """Banner 1080x1080. `linhas` = lista de (texto, tamanho, cor)."""
    im = fn.fundo(1080).resize((1080, 1080))
    x = por_logo(im)
    d = ImageDraw.Draw(im)
    _centro(im, 95, "SALVE O MUNDO", 100, BRANCO, x)
    y = 280
    loribo = marca.mascote("alerta", 440, 340)
    arte = loribo or arte
    if arte is not None:
        arte = arte.copy()
        arte.thumbnail((440, 340), Image.LANCZOS)
        marca.sombra_de(im, arte, (1080 - arte.width) // 2, y)
        im.alpha_composite(arte, ((1080 - arte.width) // 2, y))
        y += arte.height + 20
    else:
        y += 130
    for texto, tam, cor in linhas:
        _centro(im, y, texto, tam, cor)
        y += int(tam * 1.35)
    _centro(im, 1000, "CÓDIGO DE CRIADOR: LORIVAS", 40, DESTAQUE)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=92)
    return buf.getvalue()


# ---------- arte nova (robos/estudio.py), com as cores e o heroi dos alertas ----------
def tema_do_dia():
    """(cores do fundo, heroi, funcao que desenha o cenario), como nos alertas."""
    data = datetime.now(BRT).strftime("%d/%m/%y")
    if alertas.TEMA["heroi"] is None:
        try:
            alertas.usar_heroi(data)
        except Exception as e:
            print("sem heroi do dia:", e)
    if alertas.TEMA["fundo"] is None:
        return (marca.AZUL_CLARO, (8, 30, 100)), None, None
    return alertas.TEMA["fundo"], alertas.TEMA["heroi"], lambda im: alertas.cenario(im, data)


def heroi_da_classe(classe):
    """Heroi da classe em destaque, entre os que a loja do evento vende. None se nao houver."""
    try:
        for h in so_herois(ler_loja(baixar_texto(URL_LOJA), "Event Shop")):
            if classe.startswith(h["classe"]):
                arte = alertas.arte_do_heroi(h["nome"])
                if arte is not None:
                    return arte, alertas.CORES_HEROI.get(alertas.apelido(h["nome"]))
    except Exception as e:
        print("sem heroi da classe:", e)
    return None, None


def aviso(titulo_linhas, destaque_, detalhe, chip, linhas_antigas, arte_antiga=None, classe="", lhama=False):
    """Arte nova; se falhar, o banner antigo. ARTE_ANTIGA=1 forca o antigo."""
    if not os.environ.get("ARTE_ANTIGA"):
        try:
            cores, heroi, cenario = tema_do_dia()
            if classe:                                     # Hora do Poder: so heroi da classe certa
                heroi, proprias = heroi_da_classe(classe)
                cores = proprias or cores
            alto = 940
            if lhama:                                      # aviso de Lhama mostra a Lhama, nao um heroi
                figura = Image.open(os.path.join(PASTA, "stw", "lhama.png")).convert("RGBA")
                heroi, alto = figura.crop(figura.getchannel("A").getbbox()), 800
            return estudio.aviso_stw(titulo_linhas, destaque_, detalhe, chip, heroi, cores, cenario, alto)
        except Exception as e:
            print("arte nova do aviso falhou (uso a antiga):", repr(e))
    return banner(linhas_antigas, arte_antiga)


# ---------- Hora do Poder ----------
def ler_agenda(pagina):
    m = re.search(r"data-schedule='(.*?)'", pagina, re.S)
    if not m:
        raise RuntimeError("agenda da Hora do Poder nao encontrada na pagina")
    agenda = []
    for e in json.loads(html.unescape(m.group(1))):
        info = e.get("info") or {}
        agenda.append({"classe": e.get("hero", ""),
                       "inicio": datetime.fromisoformat(e["start_time_iso"]).astimezone(BRT),
                       "fim": datetime.fromisoformat(e["end_time_iso"]).astimezone(BRT),
                       "bonus": info.get("benefit", ""), "penalidade": info.get("drawback", ""),
                       "premio": info.get("reward", ""), "icone": info.get("icon")})
    return agenda


def montar_poder(ev):
    classe = CLASSES.get(ev["classe"].lower(), ev["classe"].upper())
    dia = ev["inicio"].strftime("%d/%m")
    horas = f"{ev['inicio']:%Hh%M} às {ev['fim']:%Hh%M}".replace("h00", "h")
    jpg = aviso(["HORA DO", "PODER"], horas.upper(), f"{dia}  •  horário de Brasília",
                f"CLASSE: {classe}", [("HORA DO PODER", 130, DESTAQUE), (f"{dia}  •  {horas}", 70, BRANCO),
                                      (f"CLASSE: {classe}", 56, AZUL)], fn.baixar(ev["icone"]), classe)
    blocos = [f"⚡ <b>Hora do Poder no Salve o Mundo</b>",
              f"{dia}, das {horas} (horário de Brasília)\nClasse em destaque: <b>{classe.title()}</b>"]
    detalhes = []
    for rotulo, chave in (("Bônus", "bonus"), ("Penalidade", "penalidade"), ("Prêmio", "premio")):
        texto, ok = fn.traduzir(ev[chave])
        if ok and texto:
            detalhes.append(f"{rotulo}: {html.escape(texto)}")
    if detalhes:
        blocos.append("\n".join(detalhes))
    blocos.append("💜 Use o código <b>lorivas</b>")
    return jpg, "\n\n".join(blocos)


def poder_para_avisar(agenda, agora, avisados):
    return [e for e in agenda
            if e["inicio"].isoformat() not in avisados
            and timedelta(minutes=-AVISAR_DEPOIS) <= e["inicio"] - agora <= timedelta(minutes=AVISAR_ANTES)]


# ---------- Lhama gratis ----------
AVISAR_LHAMA = True   # False desliga o aviso
ARTE_APRIMORAMENTO = os.path.join(PASTA, "stw", "lhama_aprimoramento.jpg")
def montar_lhama(dia, fim="", titulos=()):
    """fim: data ISO de termino, quando a Epic informa. titulos: nomes (em ingles) das Lhamas gratis.
    A de Aprimoramento tem arte pronta; as outras usam o banner comum."""
    prazo = "disponível agora na loja de Lhamas"
    if fim:
        ate = datetime.fromisoformat(fim.replace("Z", "+00:00")).astimezone(BRT)
        prazo = f"pegue até {ate:%d/%m} às {ate:%Hh%M} (horário de Brasília)"
    preco = ""
    if any("Upgrade Llama" in n for n in titulos):
        with open(ARTE_APRIMORAMENTO, "rb") as f:
            jpg = f.read()
        nome, preco = " DE APRIMORAMENTO", "\nDe 50 por <b>0</b> Bilhetes de Raio-X"
    else:
        jpg = aviso(["LHAMA", "GRÁTIS"], "PEGUE NO JOGO", dia, "",
                    [("LHAMA GRÁTIS", 130, DESTAQUE), ("PEGUE NO JOGO", 80, BRANCO), (dia, 56, AZUL)], lhama=True)
        nome = ""
    onde = "\nEla está na loja de Lhamas, dentro do jogo." if fim else ""      # sem data, o prazo ja diz onde
    legenda = (f"🦙 <b>Lhama{nome} grátis no Salve o Mundo</b>\n\n{dia}: {prazo}{preco}{onde}"
               "\n\n💜 Use o código <b>lorivas</b>")
    return jpg, legenda


# ---------- loja semanal ----------
# Nomes traduzidos; o que nao estiver aqui sai como no site. Edite a vontade.
NOMES = (("Pure Drop of Rain", "Pura Gota de Chuva"), ("Lightning in a Bottle", "Relâmpago Engarrafado"),
         ("Eye of the Storm", "Olho da Tempestade"), ("Storm Shard", "Fragmento da Tempestade"),
         ("Uncommon PERK-UP!", "PERK-UP! Incomum"), ("Rare PERK-UP!", "PERK-UP! Raro"),
         ("Epic PERK-UP!", "PERK-UP! Épico"), ("Legendary PERK-UP!", "PERK-UP! Lendário"),
         ("Rare Flux", "Fluxo Raro"), ("Epic Flux", "Fluxo Épico"), ("Legendary Flux", "Fluxo Lendário"),
         ("Melee Defender", "Defensor Corpo a Corpo"), ("Survivor", "Sobrevivente"))
CORES = {"uncommon": (80, 160, 50), "rare": (40, 120, 215), "epic": (140, 70, 200),
         "legendary": (210, 110, 30), "mythic": (200, 160, 30)}


def nome_pt(nome):
    for en, pt in NOMES:
        if nome.endswith(en):
            return nome[:-len(en)] + pt
    return nome


def ler_loja(pagina, secao="Weekly Shop"):
    m = re.search(r'new_block_header[^>]*>\s*' + secao + r'\s*</div>', pagina)
    if not m:
        raise RuntimeError(f"secao {secao} nao encontrada")
    fim = pagina.find("new_block_header", m.end())
    trecho = pagina[m.end():fim if fim > 0 else len(pagina)]
    itens = []
    for bloco in trecho.split('class="item-wrapper"')[1:]:
        nome = re.search(r'item-overlay--name[^>]*>(.*?)</div>', bloco, re.S)
        preco = re.search(r'item--bottom.*?<img[^>]*>\s*([\d,.]+)', bloco, re.S)
        if not (nome and preco):
            continue
        qtd = re.search(r'item-overlay--left[^>]*>\s*(\d+) left', bloco)
        icone = re.search(r'item--image">\s*<img src="([^"]+)"', bloco)
        raridade = re.search(r'data-rarity="(\w+)"', bloco)
        itens.append({"nome": html.unescape(nome.group(1).strip()), "preco": int(re.sub(r"\D", "", preco.group(1))),
                      "qtd": int(qtd.group(1)) if qtd else 0, "icone": icone.group(1) if icone else None,
                      "raridade": raridade.group(1) if raridade else ""})
    if not itens:
        raise RuntimeError(f"nenhum item na secao {secao}")
    return itens


def assinatura(itens):
    """Muda quando a loja troca (a quantidade restante nao conta)."""
    return "|".join(sorted(f"{i['nome']}:{i['preco']}" for i in itens))


def cartao_item(it, larg, alt):
    """Um quadro da grade: brilho na cor da raridade, item grande, nome e preco em faixa amarela."""
    cor = CORES.get(it["raridade"], (110, 110, 140))
    brilho = Image.radial_gradient("L").resize((larg * 2, larg * 2), Image.BICUBIC)
    brilho = brilho.crop((larg // 2, larg - 105, larg // 2 + larg, larg - 105 + alt))
    claro = tuple(min(255, int(c * 1.15) + 25) for c in cor)
    escuro = tuple(int(c * 0.25) for c in cor)
    q = ImageOps.colorize(brilho, claro, escuro).convert("RGBA")
    arte = fn.baixar(it["icone"]) or fn.baixar(SEM_FOTO)
    if arte is not None:
        arte = arte.crop(arte.getbbox())                       # tira a sobra transparente
        arte = ImageOps.contain(arte, (larg - 16, 200), Image.LANCZOS)
        q.alpha_composite(arte, ((larg - arte.width) // 2, 8 + (200 - arte.height) // 2))
    faixa = Image.new("RGBA", (larg, alt))
    f = ImageDraw.Draw(faixa)
    f.rectangle([0, 208, larg, 287], fill=(0, 22, 84, 225))
    f.rectangle([0, 287, larg, alt], fill=DESTAQUE)
    q.alpha_composite(faixa)
    d = ImageDraw.Draw(q)
    centro, tam = larg / 2, 34
    nome = nome_pt(it["nome"]).upper()
    while True:                                                # maior letra que cabe em 2 linhas
        linhas = fn.quebrar(d, nome, anton(tam), larg - 18)
        if tam <= 22 or (len(linhas) <= 2 and all(d.textlength(l, font=anton(tam)) <= larg - 18 for l in linhas)):
            break
        tam -= 2
    passo = int(tam * 1.15)
    y = 247 - passo * (len(linhas[:2]) - 1) / 2
    for k, l in enumerate(linhas[:2]):
        d.text((centro, y + k * passo), l, font=anton(tam), fill=BRANCO, anchor="mm")
    d.text((centro, (287 + alt) / 2), f"{it['preco']} OURO", font=anton(40), fill=CONTORNO, anchor="mm")
    selo = it.get("classe") or (f"LIMITE {it['qtd']}" if it["qtd"] > 1 else "")
    if selo:
        w = d.textlength(selo, font=anton(22))
        d.rounded_rectangle([larg - w - 22, 8, larg - 8, 42], 10, fill=marca.MARINHO)
        d.text((larg - 15, 25), selo, font=anton(22), fill=BRANCO, anchor="rm")
    mascara = Image.new("L", (larg, alt), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, larg - 1, alt - 1], 20, fill=255)
    q.putalpha(mascara)
    ImageDraw.Draw(q).rounded_rectangle([0, 0, larg - 1, alt - 1], 20, outline=claro, width=5)
    return q


def arte_do_item(it):
    if it["nome"].endswith("Survivor"):                  # o site so tem uma silhueta preta
        try:
            return Image.open(os.path.join(PASTA, "sobrevivente.png")).convert("RGBA")
        except OSError:
            pass
    return fn.baixar(it["icone"]) or fn.baixar(SEM_FOTO)


def imagem_loja(itens, dia, titulo="LOJA SEMANAL", altura=None):
    """Arte nova; se falhar, a antiga. ARTE_ANTIGA=1 forca a antiga."""
    if not os.environ.get("ARTE_ANTIGA"):
        try:
            cores, _, cenario = tema_do_dia()
            prontos = []
            for it in itens:
                selo = it.get("classe") or (f"LIMITE {it['qtd']}" if it["qtd"] > 1 else "")
                prontos.append({"nome": nome_pt(it["nome"]), "raridade": it["raridade"], "selo": selo,
                                "preco": f"{it['preco']:,} OURO".replace(",", "."),
                                "arte": arte_do_item(it)})
            return estudio.grade_stw(prontos, titulo, dia, cores, cenario, altura)
        except Exception as e:
            print("arte nova da loja STW falhou (uso a antiga):", repr(e))
    return imagem_loja_antiga(itens, dia, titulo)


def imagem_loja_antiga(itens, dia, titulo="LOJA SEMANAL"):
    colunas, larg, alt, vao, topo = 4, 257, 345, 10, 290
    linhas = (len(itens) + colunas - 1) // colunas
    H = topo + linhas * (alt + vao) + 100
    im = fn.fundo(H).resize((1080, H))
    x = por_logo(im)
    _centro(im, 55, titulo, 120, DESTAQUE, x)
    _centro(im, 195, f"SALVE O MUNDO  •  {dia}", 46, BRANCO, x)
    lugares = []
    for n in range(len(itens)):
        linha = n // colunas
        na_linha = min(colunas, len(itens) - linha * colunas)    # ultima linha fica centralizada
        esquerda = (1080 - na_linha * larg - (na_linha - 1) * vao) // 2
        lugares.append((esquerda + (n % colunas) * (larg + vao), topo + linha * (alt + vao)))
    marca.sombra_quadros(im, [(px, py, larg, alt) for px, py in lugares], 20)
    for it, lugar in zip(itens, lugares):
        im.alpha_composite(cartao_item(it, larg, alt), lugar)
    _centro(im, H - 75, "CÓDIGO DE CRIADOR: LORIVAS", 40, DESTAQUE)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=92)
    return buf.getvalue()


def montar_loja(itens, dia):
    return imagem_loja(itens, dia), "🛒 <b>Loja semanal do Salve o Mundo</b>"


# ---------- loja semanal e armas para o Drive ----------
def fim_da_loja_semanal(agora):
    """A loja semanal vira na quinta 00h UTC = quarta 21h (Brasilia): proxima virada depois de agora."""
    dias = (2 - agora.weekday()) % 7
    fim = (agora + timedelta(days=dias)).replace(hour=21, minute=0, second=0, microsecond=0)
    return fim if fim > agora else fim + timedelta(days=7)


def arte_para_o_drive(pasta, tipo, titulo, jpg, agora, fim, lista, titulo_arte=None, dia_arte=None):
    """Lorivas/<pasta>/DD-MM-AAAA: a arte, o banner do codigo e os textos (legenda.txt por ultimo).
    Nunca atrapalha o Telegram: qualquer erro so vai para o log."""
    login = os.environ.get("GDRIVE_LOGIN")
    if not login or not jpg:
        return False
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(PASTA), "ferramentas"))
        import drive_nuvem
        nuvem = drive_nuvem.Drive(login)
        destino = nuvem.pasta("Lorivas", pasta, f"{agora:%d-%m-%Y}")
        final = banner_do_codigo(agora)
        for n, img in enumerate([jpg] + final, 1):
            nuvem.enviar(destino, f"{n:02d}.jpg", img)
        dados = {"data": f"{agora:%Y-%m-%d}", "tipo": tipo, "disponivel_ate": fim.isoformat() if fim else None,
                 "itens": [i["nome"] for i in lista]}
        nuvem.enviar(destino, "dados.json", json.dumps(dados, ensure_ascii=False, indent=2).encode("utf-8"))
        secoes = "01: " + titulo.lower() + "\n" + ("02: banner do código\n" if final else "")
        try:                                       # Stories 1080x1920 tela cheia (extra: nunca segura o feed)
            sto = imagem_loja(lista, dia_arte or agora.strftime("%d/%m"), titulo_arte or titulo.upper(), 1920)
            nuvem.enviar(nuvem.pasta("Lorivas", pasta, f"{agora:%d-%m-%Y}", "Stories"), "stories-01-loja.jpg", sto)
            import instagram_alertas
            cod = instagram_alertas.saida(agora.strftime("%d/%m/%y"), tipo="herois", stories=True)
            nuvem.enviar(nuvem.pasta("Lorivas", pasta, f"{agora:%d-%m-%Y}", "Stories"), "stories-99-codigo.jpg", cod)
        except Exception as e:
            print("ATENCAO: sem os Stories de", pasta, repr(e))
        nuvem.enviar(destino, "secoes.txt", secoes.encode("utf-8-sig"))
        prazo = f"Vale até {quando(fim)} (horário de Brasília)" if fim else f"Desde {agora:%d/%m}, durante o evento"
        texto = (f"{titulo} do Salve o Mundo\n{prazo}\n\nUse o código de criador: lorivas\n\n"
                 "#fortnite #salveomundo #savetheworld #fortnitebr #EpicPartner\n")
        nuvem.enviar(destino, "legenda.txt", texto.encode("utf-8-sig"))
        print("no Google Drive:", pasta)
        return True
    except Exception as e:
        print("erro ao mandar", pasta, "para o Drive:", repr(e))
        return False


# ---------- herois da loja do evento ----------
CLASSE_ICONE = {"T-Soldier-HID": "SOLDADO", "T-Constructor-HID": "CONSTRUTOR",
                "T-Ninja-HID": "NINJA", "T-Outlander-HID": "FORASTEIRO"}


# Herois cujo icone nao segue o padrao de nome.
HEROIS_AVULSOS = {"Snowstrike": "HERÓI"}


def so_herois(itens):
    """Separa os herois pelo nome do icone; os mais caros primeiro."""
    herois = []
    for it in itens:
        arquivo = (it["icone"] or "").rsplit("/", 1)[-1]
        classe = next((c for p, c in CLASSE_ICONE.items() if arquivo.startswith(p)), None) or HEROIS_AVULSOS.get(it["nome"])
        if classe:
            herois.append(dict(it, classe=classe, qtd=0))
    return sorted(herois, key=lambda i: -i["preco"])


def ate(dia):
    """Na arte das lojas do evento vai a data final; sem ela, a data do post."""
    fim = fim_do_evento()
    return f"ATÉ {fim:%d/%m}" if fim else dia


def montar_herois(herois, dia):
    return imagem_loja(herois, ate(dia), "HERÓIS NA LOJA"), "🦸 <b>Heróis na loja do Salve o Mundo</b>"


def legenda_instagram(herois, fim):
    """Fora do Telegram: so conteudo e codigo de criador."""
    prazo = f"Disponíveis até {quando(fim)} (horário de Brasília)" if fim else "Disponíveis durante o evento"
    nomes = "\n".join(f"• {h['nome']} ({h['classe'].title()}): {h['preco']:,} de ouro".replace(",", ".") for h in herois)
    return (f"Heróis na loja do Salve o Mundo\n{prazo}\n\n{nomes}\n\n"
            "Use o código de criador: lorivas\n\n#fortnite #salveomundo #savetheworld #fortnitebr #EpicPartner\n")


def slides_herois(herois, agora):
    """Quadros dos herois em 1080x1350: (grupos de herois, imagens)."""
    paginas = -(-len(herois) // 12)                      # ate 12 por imagem, divididos por igual
    por = -(-len(herois) // paginas)
    partes = [herois[i:i + por] for i in range(0, len(herois), por)]
    return partes, [imagem_loja(p, ate(agora.strftime("%d/%m")), "HERÓIS NA LOJA", 1350) for p in partes]


def banner_do_codigo(agora):
    """O mesmo "Use o codigo" que fecha o carrossel dos alertas, como lista (vazia se falhar)."""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(PASTA), "ferramentas"))
        import instagram_alertas
        return [instagram_alertas.saida(agora.strftime("%d/%m/%y"), tipo="herois")]
    except Exception as e:
        print("sem o banner do codigo:", repr(e))
        return []


def herois_para_o_drive(herois, agora):
    """Lorivas/Herois Salve o Mundo/DD-MM-AAAA: slides 1080x1350 e os textos. False se nao ha Drive."""
    login = os.environ.get("GDRIVE_LOGIN")
    if not login:
        print("sem o Secret GDRIVE_LOGIN: herois nao vao para o Drive"); return False
    sys.path.insert(0, os.path.join(os.path.dirname(PASTA), "ferramentas"))
    import drive_nuvem
    fim = fim_na_epic()
    partes, jpgs = slides_herois(herois, agora)
    nuvem = drive_nuvem.Drive(login)
    destino = nuvem.pasta("Lorivas", "Heróis Salve o Mundo", f"{agora:%d-%m-%Y}")
    final = banner_do_codigo(agora)
    for n, jpg in enumerate(jpgs + final, 1):
        nuvem.enviar(destino, f"{n:02d}.jpg", jpg)
    dados = {"data": f"{agora:%Y-%m-%d}", "tipo": "herois_salve_o_mundo",
             "disponivel_ate": fim.isoformat() if fim else None,
             "herois": [{"nome": h["nome"], "classe": h["classe"].title(), "preco_ouro": h["preco"]} for h in herois]}
    nuvem.enviar(destino, "dados.json", json.dumps(dados, ensure_ascii=False, indent=2).encode("utf-8"))
    secoes = "".join(f"{n:02d}: " + ", ".join(h["nome"] for h in p) + "\n" for n, p in enumerate(partes, 1))
    if final:
        secoes += f"{len(partes) + 1:02d}: banner do código\n"
    nuvem.enviar(destino, "secoes.txt", secoes.encode("utf-8-sig"))
    nuvem.enviar(destino, "legenda.txt", legenda_instagram(herois, fim).encode("utf-8-sig"))   # por ultimo
    print("no Google Drive:", len(jpgs), "imagens dos herois")
    return True


# ---------- "ja pegou seus herois?": aviso de que a loja do evento vai sair ----------
MARCOS_DESPEDIDA = (7, 3, 0)          # dias antes do fim em que o banner sai (13/01, 17/01 e o ultimo dia)


def marco_da_despedida(fim, agora, feitos):
    """Qual aviso esta na hora (o mais perto do fim), ou None. So em horario bom."""
    if not fim or not 12 <= agora.hour < 21 or agora >= fim:
        return None
    faltam = (fim.date() - agora.date()).days
    vencidos = [m for m in MARCOS_DESPEDIDA if faltam <= m]
    return min(vencidos) if vencidos and f"{fim:%Y-%m-%d}:{min(vencidos)}" not in feitos else None


def montar_despedida(herois, fim, arraste=False):
    """(jpg, legenda para o grupo). arraste: capa do carrossel do Instagram."""
    artes = []
    for h in herois:                                      # ja vem do mais caro para o mais barato
        if len(artes) == 3:
            break
        arte = alertas.arte_do_heroi(h["nome"])
        if arte is not None:
            artes.append(arte)
    hora = f"{fim:%Hh%M}".replace("h00", "h")
    cenario = Image.open(os.path.join(PASTA, "stw", "capas", "estrada.webp"))      # arte oficial sem personagens
    jpg = estudio.despedida_stw(artes, f"{fim:%d/%m}", hora, cenario, arraste)
    legenda = (f"⏳ <b>Salve o Mundo | Heróis do evento saem dia {fim:%d/%m}</b>\n\n"
               f"A loja do evento fecha às {hora} (horário de Brasília)." + RODAPE)
    return jpg, legenda


def despedida_para_o_drive(herois, fim, agora):
    """Carrossel: a capa "Ja pegou seus herois?" e, arrastando, os quadros dos herois."""
    login = os.environ.get("GDRIVE_LOGIN")
    if not login:
        return
    sys.path.insert(0, os.path.join(os.path.dirname(PASTA), "ferramentas"))
    import drive_nuvem
    nuvem = drive_nuvem.Drive(login)
    destino = nuvem.pasta("Lorivas", "Heróis Salve o Mundo", f"{agora:%d-%m-%Y} - ultimos dias")
    partes, quadros = slides_herois(herois, agora)
    final = banner_do_codigo(agora)
    for n, jpg in enumerate([montar_despedida(herois, fim, True)[0]] + quadros + final, 1):
        nuvem.enviar(destino, f"{n:02d}.jpg", jpg)
    secoes = "01: capa\n" + "".join(f"{n:02d}: " + ", ".join(h["nome"] for h in p) + "\n" for n, p in enumerate(partes, 2))
    if final:
        secoes += f"{len(partes) + 2:02d}: banner do código\n"
    nuvem.enviar(destino, "secoes.txt", secoes.encode("utf-8-sig"))
    dados = {"data": f"{agora:%Y-%m-%d}", "tipo": "herois_salve_o_mundo_ultimos_dias", "disponivel_ate": fim.isoformat()}
    nuvem.enviar(destino, "dados.json", json.dumps(dados, ensure_ascii=False, indent=2).encode("utf-8"))
    texto = (f"Já pegou seus heróis?\n\nA loja do evento do Salve o Mundo sai dia {quando(fim)} (horário de Brasília).\n\n"
             "Use o código de criador: lorivas\n\n#fortnite #salveomundo #savetheworld #fortnitebr #EpicPartner\n")
    nuvem.enviar(destino, "legenda.txt", texto.encode("utf-8-sig"))


# ---------- armas da loja do evento ----------
NAO_E_ARMA = ("missing", "Hero Supercharger", "Armory Slot", "Survivor")


def so_armas(itens):
    """Armas, armadilhas e esquemas: o que sobra da loja do evento sem os herois."""
    herois = {h["nome"] for h in so_herois(itens)}
    armas = []
    for it in itens:
        if it["nome"] in herois or it["nome"] in NAO_E_ARMA:
            continue
        tipo = ("ESQUEMA" if "Schematic" in it["nome"] else
                "ARMADILHA" if "Trap" in (it["icone"] or "") else "ARMA")
        nome = it["nome"].replace("Rare Schematic", "Esquema Raro").replace("Epic Schematic", "Esquema Épico")
        armas.append(dict(it, nome=nome, classe=tipo, qtd=0))
    return sorted(armas, key=lambda i: -i["preco"])


def montar_armas(armas, dia):
    return imagem_loja(armas, ate(dia), "ARMAS NA LOJA"), "🔫 <b>Armas na loja do Salve o Mundo</b>" + RODAPE


# ---------- loja para o site (Radar STW, aba Loja) ----------
SITE = os.path.join(os.path.dirname(PASTA), "docs", "alertas")


def _foto_site(it):
    """Salva o icone do item em docs/alertas/img/loja e devolve o nome do arquivo (None se nao deu)."""
    if it["nome"].endswith("Survivor"):
        nome, origem = "sobrevivente", None
    else:
        nome = re.sub(r"[^a-z0-9]+", "-", (it["icone"] or "").rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()).strip("-")
        if not nome:
            return None
    destino = os.path.join(SITE, "img", "loja", nome + ".webp")
    if os.path.exists(destino):
        return nome + ".webp"
    img = arte_do_item(it)
    if img is None:
        return None
    img = img.convert("RGBA")
    if img.getbbox():
        img = img.crop(img.getbbox())
    img.thumbnail((220, 220), Image.LANCZOS)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    img.save(destino, "WEBP", quality=88)
    return nome + ".webp"


def _grupo_site(it, foto):
    """Em que bloco da loja semanal o item aparece (a aba Loja agrupa por isso)."""
    f = (foto or "").lower()
    if f.startswith(("t-defenders", "t-constructor-hid", "t-ninja-hid", "t-soldier-hid", "t-outlander-hid")) or f == "sobrevivente.webp":
        return "personagens"
    if "weaponperkup" in f:
        return "perks"
    if "reagent-c" in f or "evolverarity" in f:
        return "evolucao"
    return "armas"


def _item_site(it):
    m = re.match(r"\((\d+)x\)\s*(.*)", it["nome"])
    base = m[2] if m else it["nome"]
    foto = _foto_site(it)
    return {"nome": nome_pt(base), "nome_en": base, "preco": it["preco"], "grupo": _grupo_site(it, foto),
            "quantidade": int(m[1]) if m else None,            # o "10x" do pacote
            "limite": it["qtd"] if it["qtd"] > 1 else None,    # quantas vezes cada pessoa pode comprar
            "raridade": it["raridade"], "classe": it.get("classe"), "foto": foto}


def loja_para_o_site(pagina, agora):
    """Escreve docs/alertas/loja.json (a aba Loja le dele). Cada secao falha sozinha: fica o que ja estava."""
    arq = os.path.join(SITE, "loja.json")
    try:
        with open(arq, encoding="utf-8") as f:
            antigo = json.load(f)
    except (OSError, ValueError):
        antigo = {}
    secoes = dict(antigo.get("secoes") or {})
    evento = None
    try:
        evento = ler_loja(pagina, "Event Shop")
    except Exception as e:
        print("site: sem loja do evento:", e)
    fim_ev = fim_na_epic()
    plano = [("semanal", lambda: ler_loja(pagina), fim_da_loja_semanal(agora)),
             ("herois", lambda: so_herois(evento), fim_ev), ("armas", lambda: so_armas(evento), fim_ev)]
    for chave, ler, fim in plano:
        try:
            itens = ler()
            sig = assinatura(itens)
            velho = secoes.get(chave) or {}
            fim_iso = fim.isoformat() if fim else (velho.get("fim") if velho.get("sig") == sig else None)
            if itens:
                secoes[chave] = {"sig": sig, "fim": fim_iso, "itens": [_item_site(i) for i in itens]}
        except Exception as e:
            print("site: loja", chave, "nao atualizou:", repr(e))
    if secoes == (antigo.get("secoes") or {}):
        return False
    os.makedirs(SITE, exist_ok=True)
    with open(arq, "w", encoding="utf-8") as f:
        json.dump({"atualizado": agora.isoformat(), "secoes": secoes}, f, ensure_ascii=False, indent=1)
    print("loja.json do site atualizado")
    return True


# ---------- repeticao da loja do evento ----------
_FIM = []      # consulta a Epic uma vez por execucao


def fim_na_epic():
    """Quando a loja do evento acaba (horario de Brasilia), pelo calendario do jogo. None se nao der para saber."""
    if not _FIM:
        fim = None
        try:
            if epic.credenciais():
                iso = epic.fim_da_loja_do_evento()
                if iso:
                    fim = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(BRT)
                    if not timedelta(0) < fim - datetime.now(BRT) < timedelta(days=400):
                        fim = None                          # data passada ou sem sentido
        except Exception as e:
            print("nao li o fim da loja do evento:", e)
        _FIM.append(fim)
    return _FIM[0]


def quando(fim):
    return f"{fim:%d/%m} às {fim:%Hh%M}".replace("h00", "h")


def fim_do_evento():
    if EVENTO_ATE:
        return datetime.strptime(EVENTO_ATE, "%d/%m/%Y").date()
    fim = fim_na_epic()
    return fim.date() if fim else None


def hora_de_postar(reg, sig, agora):
    """1o envio quando muda; depois um lembrete apos DIAS_ENTRE; o ultimo perto do fim (se a data for conhecida)."""
    fim = fim_do_evento()
    if fim and agora.date() > fim:
        return False
    if reg.get("sig") != sig:
        return True
    if reg["vezes"] >= VEZES_EVENTO or not 12 <= agora.hour < 21:     # lembrete so em horario bom
        return False
    dias = (agora.date() - datetime.fromisoformat(reg["ultima"]).date()).days
    if fim and reg["vezes"] == VEZES_EVENTO - 1:
        return dias >= 1 and (fim - agora.date()).days <= 2
    return dias >= DIAS_ENTRE


def nota_prazo(pagina):
    """Frase sobre o prazo, so com o que se sabe de verdade."""
    if EVENTO_ATE:
        return f"⏳ Fica na loja até {EVENTO_ATE[:5]}"
    if fim_na_epic():
        return f"⏳ Fica na loja até {quando(fim_na_epic())} (horário de Brasília)"
    m = re.search(r"Event Store Since.*?(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", pagina, re.S)
    if not m:
        return "⏳ Fica na loja durante o evento"
    desde = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).astimezone(BRT)
    return f"⏳ Na loja desde {desde:%d/%m} e fica durante o evento"


def com_prazo(legenda, pagina, vezes):
    extra = []
    if "Heróis" in legenda or "Armas" in legenda:
        extra.append(nota_prazo(pagina))
    if vezes:
        extra.append("🔁 Lembrete: ainda dá para pegar")
    corpo, fecho = (legenda[:-len(RODAPE)], RODAPE) if legenda.endswith(RODAPE) else (legenda, "")
    return corpo + ("\n\n" + "\n".join(extra) if extra else "") + fecho


# ---------- noticias ----------
def interessa(titulo):
    t = titulo.lower()
    return any(p in t for p in QUERO) and not any(p in t for p in NAO_QUERO)


def ler_noticias(xml_texto, agora):
    itens = []
    for it in ET.fromstring(xml_texto).iter("item"):
        titulo = html.unescape((it.findtext("title") or "").strip())
        link = (it.findtext("link") or "").strip()
        try:
            data = parsedate_to_datetime(it.findtext("pubDate"))
        except Exception:
            continue
        if interessa(titulo) and agora - data <= timedelta(hours=HORAS_NOTICIA):
            itens.append({"id": it.findtext("guid") or link, "titulo": titulo, "link": link, "data": data})
    return sorted(itens, key=lambda x: x["data"])


def montar_noticia(item):
    """Post curto: titulo, uma frase traduzida, link e credito. None se a traducao falhar (tenta depois)."""
    pagina = baixar_texto(item["link"])
    artigo = re.search(r"<article.*?</article>", pagina, re.S)
    partes = [p for p in fn.partes_texto(artigo.group(0) if artigo else pagina) if not p.startswith("• ")][:1]
    original = re.sub(r"^fortnite\s+|\s+explained$", "", item["titulo"], flags=re.I)
    titulo, ok = fn.traduzir(original)
    blocos = []
    for p in partes:
        frase = re.split(r"(?<=[.!?])\s+", p)[0]
        texto, o = fn.traduzir(frase[:300])
        ok = ok and o
        if len(texto) > 200:
            texto = texto[:199].rsplit(" ", 1)[0].rstrip(",;:") + "…"
        blocos.append(html.escape(texto))
    if not ok:
        return None
    titulo = re.sub(r"^(fortnite )?(salve o mundo )?[:–—-]*\s*", "", titulo, flags=re.I) or titulo
    capa = re.search(r'<meta property="og:image" content="([^"]+)"', pagina)
    img = fn.baixar(html.unescape(capa.group(1))) if capa else None
    if img is not None:
        jpg = fn.foto_limpa(img, None)
    else:
        jpg = None                                  # sem imagem do jogo: vai so o texto
    legenda = (f"⛈️ <b>Salve o Mundo | {html.escape(marca.sem_caixa_alta(titulo))}</b>\n\n" + "\n\n".join(blocos)
               + f"\n\n🔗 <a href=\"{html.escape(item['link'])}\">Matéria completa</a> (TheClick)"
               + "\n💜 Use o código <b>lorivas</b>")
    return jpg, legenda


# ---------- principal ----------
def ler_estado():
    try:
        return json.load(open(ESTADO, encoding="utf-8"))
    except Exception:
        return {}


def gravar(estado):
    json.dump(estado, open(ESTADO, "w", encoding="utf-8"), ensure_ascii=False)


def main():
    fn.TOPICO = "alertas"                    # tudo do Salve o Mundo vai para a sala Alertas STW
    estado = ler_estado()
    agora = datetime.now(BRT)

    try:
        for ev in poder_para_avisar(ler_agenda(baixar_texto(URL_AGENDA)), agora, estado.get("poder", [])):
            jpg, legenda = montar_poder(ev)
            fn.enviar([jpg], legenda)
            estado["poder"] = (estado.get("poder", []) + [ev["inicio"].isoformat()])[-20:]
            gravar(estado)
            print("Hora do Poder avisada:", ev["inicio"])
    except Exception as e:
        print("erro na Hora do Poder:", e)

    try:
        loja = baixar_texto(URL_LOJA)
    except Exception as e:
        print("erro ao abrir a loja do Salve o Mundo:", e)
        loja = ""

    try:
        if AVISAR_LHAMA and epic.credenciais():         # direto da loja do jogo
            gratis = epic.lhamas_gratis()
            avisadas = estado.get("lhamas_epic", [])
            if any(g["id"] not in avisadas for g in gratis):
                jpg, legenda = montar_lhama(agora.strftime("%d/%m"), min((g["fim"] for g in gratis if g["fim"]), default=""),
                                           [g["titulo"] for g in gratis])
                fn.enviar([jpg], legenda)
                print("Lhama gratis avisada:", [g["titulo"] for g in gratis])
            estado["lhamas_epic"] = [g["id"] for g in gratis]      # se sair e voltar, avisa de novo
            gravar(estado)
    except Exception as e:
        print("erro na Lhama gratis:", e)

    try:                                    # aba Loja do Radar STW: nunca atrapalha o Telegram
        if loja:
            loja_para_o_site(loja, agora)
    except Exception as e:
        print("erro na loja do site:", repr(e))

    try:
        if loja:
            itens = ler_loja(loja)
            if assinatura(itens) != estado.get("loja"):
                jpg, legenda = montar_loja(itens, agora.strftime("%d/%m"))
                fn.enviar([jpg], legenda)
                estado["loja"] = assinatura(itens)
                gravar(estado)
                print("loja semanal enviada")
                arte_para_o_drive("Loja Semanal Salve o Mundo", "loja_semanal_salve_o_mundo", "Loja semanal",
                                  jpg, agora, fim_da_loja_semanal(agora), itens, "LOJA SEMANAL")
    except Exception as e:
        print("erro na loja semanal:", e)

    for chave, separar, montar in (("herois", so_herois, montar_herois), ("armas", so_armas, montar_armas)):
        try:
            if not loja:
                break
            itens = separar(ler_loja(loja, "Event Shop"))
            sig = assinatura(itens)
            reg = estado.get(chave) or {}
            if not itens or not hora_de_postar(reg, sig, agora):
                continue
            fim = fim_na_epic()              # nos ultimos 7 dias, o banner "ja pegou?" substitui o lembrete
            if chave == "herois" and reg.get("sig") == sig and fim and (fim.date() - agora.date()).days <= 7:
                continue
            vezes = reg["vezes"] if reg.get("sig") == sig else 0
            jpg, legenda = montar(itens, agora.strftime("%d/%m"))
            fn.enviar([jpg], com_prazo(legenda, loja, vezes))
            estado[chave] = {"sig": sig, "vezes": vezes + 1, "ultima": agora.isoformat()}
            gravar(estado)
            print(f"{chave} da loja enviados ({vezes + 1}a vez)")
            if chave == "armas" and vezes == 0:         # so na 1a vez (heroi ja tem o proprio envio)
                arte_para_o_drive("Armas Salve o Mundo", "armas_salve_o_mundo", "Armas na loja", jpg, agora,
                                  fim_na_epic(), itens, "ARMAS NA LOJA", ate(agora.strftime("%d/%m")))
        except Exception as e:
            print(f"erro nos {chave} da loja:", e)

    try:                                    # banner "ja pegou seus herois?" perto do fim da loja
        fim = fim_na_epic()
        feitos = estado.get("despedida", [])
        marco = marco_da_despedida(fim, agora, feitos)
        if marco is not None and loja:
            herois = so_herois(ler_loja(loja, "Event Shop"))
            if herois:
                jpg, legenda = montar_despedida(herois, fim)
                fn.enviar([jpg], legenda)
                estado["despedida"] = (feitos + [f"{fim:%Y-%m-%d}:{m}" for m in MARCOS_DESPEDIDA if m >= marco])[-12:]
                gravar(estado)
                print("aviso de despedida dos herois enviado, marco", marco)
                despedida_para_o_drive(herois, fim, agora)
    except Exception as e:
        print("erro no aviso de despedida:", repr(e))

    try:                                    # copia dos herois no Drive quando a loja muda ou o grupo recebe lembrete
        if loja:
            herois = so_herois(ler_loja(loja, "Event Shop"))
            chave_drive = assinatura(herois) + "|" + str((estado.get("herois") or {}).get("vezes", 0))
            if herois and estado.get("herois_drive") != chave_drive and herois_para_o_drive(herois, agora):
                estado["herois_drive"] = chave_drive
                gravar(estado)
    except Exception as e:
        print("erro nos herois para o Drive:", repr(e))

    try:
        hoje = agora.strftime("%Y-%m-%d")
        if estado.get("dia") != hoje:
            estado["dia"], estado["no_dia"] = hoje, 0
        for item in ler_noticias(baixar_texto(URL_FEED), agora):
            if estado["no_dia"] >= NOTICIAS_POR_DIA:
                break
            if item["id"] in estado.get("ids", []):
                continue
            pronto = montar_noticia(item)
            if pronto is None:
                continue
            fn.enviar([pronto[0]] if pronto[0] else [], pronto[1])
            estado["ids"] = (estado.get("ids", []) + [item["id"]])[-200:]
            estado["no_dia"] += 1
            gravar(estado)
            print("noticia do Salve o Mundo enviada:", item["titulo"])
            break                                # uma por execucao
    except Exception as e:
        print("erro nas noticias do Salve o Mundo:", e)


def previa(pasta):
    os.makedirs(pasta, exist_ok=True)
    agora = datetime.now(BRT)
    proximos = [e for e in ler_agenda(baixar_texto(URL_AGENDA)) if e["inicio"] > agora]
    noticias = ler_noticias(baixar_texto(URL_FEED), agora)
    print("sessoes futuras:", len(proximos), "| noticias que passam no filtro:", [n["titulo"] for n in noticias])
    prontos = []
    loja = baixar_texto(URL_LOJA)
    prontos.append(("lhama", montar_lhama(agora.strftime("%d/%m"), titulos=["Upgrade Llama"])))          # exemplo do visual
    prontos.append(("loja_semanal", montar_loja(ler_loja(loja), agora.strftime("%d/%m"))))
    if proximos:
        prontos.append(("hora_do_poder", montar_poder(proximos[0])))
    patch = [n for n in noticias if "patch notes" in n["titulo"].lower()] or noticias
    if patch:
        prontos.append(("noticia", montar_noticia(patch[-1])))
    jpg, legenda = montar_herois(so_herois(ler_loja(loja, "Event Shop")), agora.strftime("%d/%m"))
    prontos.append(("herois", (jpg, com_prazo(legenda, loja, 0))))
    prontos.append(("armas", montar_armas(so_armas(ler_loja(loja, "Event Shop")), agora.strftime("%d/%m"))))
    for nome, pronto in prontos:
        if pronto is None:
            print(nome, ": traducao falhou")
            continue
        if pronto[0]:
            open(os.path.join(pasta, nome + ".jpg"), "wb").write(pronto[0])
        print(f"===== {nome}\n{pronto[1]}")


def conferir_ensaio(nuvem, pasta, dia):
    """Le de volta o que foi para o Drive e confere: arquivos esperados, dimensoes e arte em branco. Devolve linhas."""
    linhas = []
    destino = nuvem.caminho("Lorivas", pasta, dia)
    if not destino:
        return [f"ERRO: a pasta {pasta}/{dia} nao existe no Drive"]
    nomes = {f["name"]: f for f in nuvem.filhos(destino)}
    for esperado in ("01.jpg", "dados.json", "secoes.txt", "legenda.txt", "Stories"):
        linhas.append(("ok   " if esperado in nomes else "FALTA ") + esperado)
    tem_codigo = any(n.startswith("02") for n in nomes)
    linhas.append(("ok   " if tem_codigo else "FALTA ") + "02.jpg (banner do codigo)")

    def olhar(nome, f, tam):
        try:
            im = Image.open(io.BytesIO(nuvem.baixar(f["id"])))
            px = list(ImageOps.grayscale(im.convert("RGB")).resize((64, 64)).getdata())
            media = sum(px) / len(px)
            em_branco = (sum((v - media) ** 2 for v in px) / len(px)) ** 0.5 < 8
            certo = im.size == tam if tam else True
            linhas.append(f"{'ok   ' if certo and not em_branco else 'ERRO '} {nome}: {im.size[0]}x{im.size[1]}"
                          + (" (esperado " + "x".join(map(str, tam)) + ")" if tam and not certo else "")
                          + (" PARECE EM BRANCO" if em_branco else ""))
        except Exception as e:
            linhas.append(f"ERRO  {nome} nao abre: {e!r}")
    if "01.jpg" in nomes:
        olhar("01.jpg", nomes["01.jpg"], None)
    if "Stories" in nomes:
        for f in nuvem.filhos(nomes["Stories"]["id"]):
            if f["name"].endswith(".jpg"):
                olhar("Stories/" + f["name"], f, (1080, 1920))
    return linhas


def ensaio():
    """ENSAIO da estreia da loja semanal e das armas (23/12): gera com a loja de HOJE e grava no Drive em pastas
    'ENSAIO - ...', confere de volta e escreve RELATORIO.txt. NAO posta no Telegram, NAO mexe no estado."""
    agora = datetime.now(BRT)
    login = os.environ.get("GDRIVE_LOGIN")
    if not login:
        raise SystemExit("falta GDRIVE_LOGIN")
    sys.path.insert(0, os.path.join(os.path.dirname(PASTA), "ferramentas"))
    import drive_nuvem
    nuvem = drive_nuvem.Drive(login)
    loja = baixar_texto(URL_LOJA)
    dia = f"{agora:%d-%m-%Y}"
    saidas = []
    itens = ler_loja(loja)
    if itens:
        jpg, _ = montar_loja(itens, agora.strftime("%d/%m"))
        arte_para_o_drive("ENSAIO - Loja Semanal Salve o Mundo", "loja_semanal_salve_o_mundo", "Loja semanal",
                          jpg, agora, fim_da_loja_semanal(agora), itens, "LOJA SEMANAL")
        saidas.append(("ENSAIO - Loja Semanal Salve o Mundo", len(itens)))
    armas = so_armas(ler_loja(loja, "Event Shop"))
    if armas:
        jpg, _ = montar_armas(armas, agora.strftime("%d/%m"))
        arte_para_o_drive("ENSAIO - Armas Salve o Mundo", "armas_salve_o_mundo", "Armas na loja", jpg, agora,
                          fim_na_epic(), armas, "ARMAS NA LOJA", ate(agora.strftime("%d/%m")))
        saidas.append(("ENSAIO - Armas Salve o Mundo", len(armas)))
    if not saidas:
        print("ensaio: a loja de hoje nao trouxe itens"); return
    for pasta, n in saidas:
        linhas = [f"Ensaio de {agora:%d/%m/%Y %H:%M} (Brasília) com a loja de hoje: {n} itens. Nada foi postado.", ""]
        linhas += conferir_ensaio(nuvem, pasta, dia)
        destino = nuvem.pasta("Lorivas", pasta, dia)
        nuvem.enviar(destino, "RELATORIO.txt", ("\n".join(linhas) + "\n").encode("utf-8-sig"))
        print("\n".join(linhas))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "ensaio":
        ensaio()
    elif len(sys.argv) > 1 and sys.argv[1] == "previa":
        previa(sys.argv[2] if len(sys.argv) > 2 else "previa_stw")
    else:
        main()
