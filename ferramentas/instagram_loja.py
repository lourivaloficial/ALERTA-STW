"""Loja e Ultima chance no formato do Instagram (1080x1350), salvas no HD para o dono postar a mao.
  python ferramentas/instagram_loja.py              gera a loja que esta no ar
  python ferramentas/instagram_loja.py --esperar    (perto das 21h) espera a loja nova entrar antes de gerar
  python ferramentas/instagram_loja.py --ultima     so a Ultima chance
  python ferramentas/instagram_loja.py --esperar --drive
      (no GitHub) grava direto no Google Drive: Lorivas/Loja Fortnite/DD-MM-AAAA. Secret GDRIVE_LOGIN.
  --abrir abre a pasta quando terminar (usado pelas tarefas agendadas do Windows)
Uma pasta por data da loja (DD-MM-AAAA); os arquivos seguem a ordem do Telegram. Nada de venda aqui."""
import io, math, os, re, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "robos"))
sys.dont_write_bytecode = True
import cartoes, drive_nuvem, estudio, loja, marca, proxima_loja, ultima_chance
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

DESTINO = r"G:\Lorivas\Instagram e Threads\Loja Fortnite"
W, H = 1080, 1350
PAD, GAP = 24, 12
RODAPE = 72
MAX_UNIDADES = 12        # por slide da loja (pacote e carro valem 2)
MAX_ULTIMA = 20          # itens por slide da ultima chance


def letra(tam, peso="SemiBold"):
    return ImageFont.truetype(os.path.join(marca.PASTA, f"Poppins-{peso}.ttf"), tam)


anton = loja.fonte_titulo


def linhas_nome(d, texto, tam, largura):
    """(fonte, linhas): uma linha se couber; senao duas, e so em ultimo caso corta com reticencias."""
    for t in range(tam, int(tam * 0.8) - 1, -1):
        if d.textlength(texto, font=letra(t)) <= largura:
            return letra(t), [texto]
    for t in range(int(tam * 0.92), 16, -1):
        f, linhas = letra(t), [""]
        for palavra in texto.split():
            junto = (linhas[-1] + " " + palavra).strip()
            if not linhas[-1] or d.textlength(junto, font=f) <= largura:
                linhas[-1] = junto
            else:
                linhas.append(palavra)
        if len(linhas) <= 2 and all(d.textlength(l, font=f) <= largura for l in linhas):
            return f, linhas
    f = letra(17)
    linhas = linhas[:2]
    for i, l in enumerate(linhas):
        if d.textlength(l, font=f) > largura or (i == 1 and " ".join(linhas) != texto):
            while len(l) > 3 and d.textlength(l + "…", font=f) > largura:
                l = l[:-1]
            linhas[i] = l.rstrip() + "…"
    return f, linhas


def figura(ov, img, w, h):
    """Poe a arte no quadro. Recorte solto (fundo transparente) nao e cortado demais; arte cheia cobre tudo."""
    solta = img.getchannel("A").getextrema()[0] < 20
    cheio = max(w / img.width, h / img.height)
    inteiro = min(w / img.width, h / img.height)
    if solta:
        k = min(cheio, inteiro * 1.3)
    elif img.width / img.height > 1.35 * w / h:             # arte deitada (carro): inteira, sobre ela mesma desfocada
        ov.alpha_composite(ImageOps.fit(img, (w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(18)))
        k = inteiro
    else:
        k = cheio
    a = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    y = int((h - a.height) * (0.3 if a.height < h else 0.1))
    ov.paste(a, ((w - a.width) // 2, y), a)


def quadro(im, c, x, y, w, h, img, vb, base_cor, degrade, riscado):
    ov = Image.new("RGBA", (w, h), base_cor + (255,))
    if img is not None:
        figura(ov, img, w, h)
    menor = min(w, h)
    nome_t = max(20, min(34, menor // 11))
    preco_t = nome_t
    faixa = int(nome_t * 5.2)
    g = Image.linear_gradient("L").resize((w, faixa)).point(lambda v: int(240 * (v / 255) ** 1.1))
    sombra = Image.new("RGBA", (w, faixa), degrade + (0,))
    sombra.putalpha(g)
    ov.alpha_composite(sombra, (0, h - faixa))
    d = ImageDraw.Draw(ov)
    m = max(12, nome_t // 2 + 2)
    f, linhas = linhas_nome(d, c["nome"], nome_t, w - 2 * m)
    yp = h - m - preco_t // 2
    for i, l in enumerate(reversed(linhas)):
        d.text((m, yp - preco_t * 1.25 - i * f.size * 1.2), l, font=f, fill="white", anchor="lm")
    ic = int(preco_t * 1.15)
    if vb is not None:
        ov.alpha_composite(vb.resize((ic, ic), Image.LANCZOS), (m, int(yp - ic / 2)))
    fp = letra(preco_t)
    p = loja.preco(c["final"])
    xp = m + ic + 8
    d.text((xp, yp), p, font=fp, fill="white", anchor="lm")
    if c["regular"] and c["regular"] > c["final"]:
        fr = letra(int(preco_t * 0.75), "Regular")
        r = loja.preco(c["regular"])
        xr = xp + d.textlength(p, font=fp) + 10
        if xr + d.textlength(r, font=fr) <= w - 6:
            d.text((xr, yp), r, font=fr, fill=riscado, anchor="lm")
            d.line([xr, yp, xr + d.textlength(r, font=fr), yp], fill=riscado, width=2)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], 18, fill=255)
    im.paste(ov, (x, y), mask)


def unidades(c):
    return 2 if loja.eh_largo(c) else 1


def paginas_de(cartoes):
    """Divide a secao em slides de tamanho parecido."""
    total = sum(unidades(c) for c in cartoes)
    meta = total / max(1, math.ceil(total / MAX_UNIDADES))
    pags, atual, u = [], [], 0
    for c in cartoes:
        if atual and (u + unidades(c) > MAX_UNIDADES or u >= meta):
            pags.append(atual)
            atual, u = [], 0
        atual.append(c)
        u += unidades(c)
    return pags + [atual]


def arrumar(cartoes, x0, y0, larg, alt):
    """Preenche toda a area: escolhe quantas linhas dao quadros com o formato mais agradavel."""
    total = sum(unidades(c) for c in cartoes)
    melhor = None
    for n in range(1, min(len(cartoes), 5) + 1):
        linhas, atual, acum = [], [], 0
        for i, c in enumerate(cartoes):
            meio = acum + unidades(c) / 2
            faltam = n - len(linhas) - 1
            if atual and faltam and (meio > total * (len(linhas) + 1) / n or len(cartoes) - i <= faltam):
                linhas.append(atual)
                atual = []
            atual.append(c)
            acum += unidades(c)
        linhas.append(atual)
        h = (alt - GAP * (len(linhas) - 1)) // len(linhas)
        caixas, nota = [], 0
        for j, lin in enumerate(linhas):
            util = larg - GAP * (len(lin) - 1)
            soma = sum(unidades(c) for c in lin)
            x = x0
            for k, c in enumerate(lin):
                w = util * unidades(c) // soma if k < len(lin) - 1 else x0 + larg - x
                caixas.append((c, x, y0 + j * (h + GAP), w, h))
                nota += abs(math.log((w / h) / (1.6 if unidades(c) == 2 else 0.85)))
                x += w + GAP
        nota /= len(cartoes)
        if melhor is None or nota < melhor[0]:
            melhor = (nota, caixas)
    return melhor[1]


def etiquetas(im, lista, y):
    """Etiquetas lado a lado, centralizadas."""
    d = ImageDraw.Draw(im)
    f = letra(26)
    larguras = [d.textlength(t, font=f) + 44 for t, _, _ in lista]
    x = (W - sum(larguras) - 12 * (len(lista) - 1)) / 2
    for (texto, fundo, cor), tw in zip(lista, larguras):
        d.rounded_rectangle([x, y, x + tw, y + 46], 23, fill=fundo)
        d.text((x + tw / 2, y + 23), texto, font=f, fill=cor, anchor="mm")
        x += tw + 12


def rodape(im, direita):
    d = ImageDraw.Draw(im)
    y = H - RODAPE // 2 - 4
    d.text((PAD + 6, y), "CÓDIGO LORIVAS", font=anton(40), fill=marca.DESTAQUE, anchor="lm")
    d.text((W - PAD - 6, y), direita, font=letra(24, "Medium"), fill="white", anchor="rm")


def jpg(im):
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=97, subsampling=0)
    return buf.getvalue()


def cabecalho(im, data):
    """Logo grande a esquerda, 'loja de itens' e a data da loja a direita."""
    lg = marca.logo(330, 150)
    if lg is not None:
        marca.sombra_de(im, lg, PAD + 6, 22)
        im.alpha_composite(lg, (PAD + 6, 22 + (150 - lg.height) // 2))
    mes, dia = loja.dia_mes(data)
    d = ImageDraw.Draw(im)
    d.text((W - PAD - 6, 58), "LOJA DE ITENS", font=anton(40), fill=marca.GELO, anchor="rm")
    d.text((W - PAD - 6, 128), f"{mes} {dia}", font=anton(84), fill=marca.DESTAQUE, anchor="rm")


def slides_secao(sec, data, imagens, vb):
    cartoes = loja.montar_cartoes(sec["entradas"])
    pags = paginas_de(cartoes)
    saidas = []
    for i, pag in enumerate(pags, 1):
        im = marca.fundo(W, H)
        cabecalho(im, data)
        nome, tam = sec["nome"].upper(), 112
        d = ImageDraw.Draw(im)
        while d.textlength(nome, font=anton(tam)) > W - 2 * PAD - 20 and tam > 48:
            tam -= 4
        parceria = marca.logo_parceria(sec["nome"], 450, 286)     # entre a logo Lorivas e a data
        if parceria is not None and parceria.width > 2.4 * parceria.height:
            parceria = marca.logo_parceria(sec["nome"], 820, 135)  # comprida: abaixo da linha de cima, bem larga
        if parceria is not None:
            x, y = (W - parceria.width) // 2, 314 - parceria.height
            marca.sombra_de(im, parceria, x, y)
            im.alpha_composite(parceria, (x, y))
        else:
            d.text((W / 2 + 3, 250 + 5), nome, font=anton(tam), fill=(0, 12, 60), anchor="mm")
            d.text((W / 2, 250), nome, font=anton(tam), fill="white", anchor="mm")
        chips = [(f"{len(cartoes)} ITEM" if len(cartoes) == 1 else f"{len(cartoes)} ITENS", marca.DESTAQUE, marca.CARTAO)]
        if sec.get("nova"):
            chips.append(("NOVO", (60, 200, 120), (10, 40, 25)))
        if sec.get("ultimo"):
            chips.append(("ÚLTIMO DIA", (230, 60, 60), (255, 255, 255)))
        if len(pags) > 1 and parceria is None:
            chips.append((f"PARTE {i}/{len(pags)}", (255, 255, 255), marca.CARTAO))
        etiquetas(im, chips, 328)
        caixas = arrumar(pag, PAD, 396, W - 2 * PAD, H - 396 - RODAPE)
        marca.sombra_quadros(im, [c[1:] for c in caixas], raio=18)
        for c, x, y, w, h in caixas:
            quadro(im, c, x, y, w, h, imagens.get(c["img"]), vb, (24, 92, 200), (0, 14, 58), marca.APAGADO)
        rodape(im, f"PARTE {i}/{len(pags)}" if len(pags) > 1 and parceria is not None else "Siga para ver a loja todo dia")
        saidas.append(jpg(im))
    return saidas


def slides_ultima(cartoes, data, imagens, vb):
    """Arte nova (robos/estudio.py); se ela falhar na conferencia, a antiga. ARTE_ANTIGA=1 forca a antiga."""
    if not os.environ.get("ARTE_ANTIGA"):
        try:
            mes, dia = loja.dia_mes(data)
            return estudio.ultima_chance(cartoes, mes, dia, imagens, vb, loja.eh_largo, loja.preco)
        except Exception as e:
            print("arte nova da ultima chance falhou (uso a antiga):", repr(e))
    return slides_ultima_antiga(cartoes, data, imagens, vb)


def slides_ultima_antiga(cartoes, data, imagens, vb):
    n = max(1, math.ceil(len(cartoes) / MAX_ULTIMA))
    por = math.ceil(len(cartoes) / n)
    saidas = []
    mes, dia = loja.dia_mes(data)
    for i in range(n):
        pag = cartoes[i * por:(i + 1) * por]
        im = ultima_chance.fundo(H).resize((W, H))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, 300], fill=ultima_chance.VERMELHO)
        d.rectangle([0, 300, W, 306], fill=marca.DESTAQUE)
        lg = marca.logo(230, 120)
        if lg is not None:
            marca.sombra_de(im, lg, (W - lg.width) // 2, 10)
            im.alpha_composite(lg, ((W - lg.width) // 2, 10))
        d = ImageDraw.Draw(im)
        d.text((W / 2, 188), "ÚLTIMA CHANCE", font=anton(100), fill="white", anchor="mm")
        parte = f"  •  {i + 1}/{n}" if n > 1 else ""
        d.text((W / 2, 264), f"SAI ÀS 21H  •  LOJA DE {mes} {dia}{parte}", font=anton(40), fill=marca.DESTAQUE, anchor="mm")
        caixas = arrumar_grade(pag, PAD, 330, W - 2 * PAD, H - 330 - RODAPE)
        marca.sombra_quadros(im, [c[1:] for c in caixas], raio=18, cor=ultima_chance.DEGRADE)
        for c, x, y, w, h in caixas:
            quadro(im, c, x, y, w, h, imagens.get(c["img"]), vb, ultima_chance.QUADRO,
                   ultima_chance.DEGRADE, (185, 188, 195))
        rodape(im, "Horário de Brasília")
        saidas.append(jpg(im))
    return saidas


def arrumar_grade(cartoes, x0, y0, larg, alt):
    """Grade em que todos os itens tem o mesmo peso (ultima chance)."""
    n = len(cartoes)
    cols = min(range(1, min(n, 5) + 1),
               key=lambda c: abs(math.log((larg / c) / (alt / math.ceil(n / c)) / 0.85)))
    linhas = math.ceil(n / cols)
    w = (larg - GAP * (cols - 1)) // cols
    h = (alt - GAP * (linhas - 1)) // linhas
    caixas = []
    for i, c in enumerate(cartoes):
        lin, col = divmod(i, cols)
        na_linha = min(cols, n - lin * cols)
        x = x0 + (larg - na_linha * w - (na_linha - 1) * GAP) // 2
        caixas.append((c, x + col * (w + GAP), y0 + lin * (h + GAP), w, h))
    return caixas


def buscar(esperar):
    dados = loja.buscar_loja()
    if not esperar:
        return dados
    esperado = (datetime.now(timezone.utc) + timedelta(minutes=30)).strftime("%Y-%m-%d")
    limite = time.time() + loja.ESPERA_MAX_MIN * 60
    while dados["date"][:10] < esperado and time.time() < limite:
        print("esperando a loja nova entrar...")
        time.sleep(10)
        dados = loja.buscar_loja()
    return dados


def nome_arquivo(texto):
    return re.sub(r'[\\/:*?"<>|]', "", texto).strip(" .")[:60]


def texto_secoes(paineis, nomes, novo=False, novas=None):
    """secoes.txt: uma linha por imagem, com as colecoes dela (a mesma divisao do cartoes.montar).
    novo=True: CADA item leva a propria marca, na propria posicao da linha: `[novo]` (colecao NOVA de verdade) ou
    `[continua, item novo]` (ex.: Marvel de 19/12, que so ganhou item). novas = nomes que entraram hoje;
    sem novas, todos saem `[novo]`. Nunca uma marca so no fim da linha."""
    linhas, inicio = [], 0
    for p in range(paineis):
        quantas = -(-(len(nomes) - inicio) // (paineis - p))
        grupo = nomes[inicio:inicio + quantas]
        if not novo:
            marcados = grupo
        else:
            marcados = [n + (" [novo]" if novas is None or n in novas else " [continua, item novo]") for n in grupo]
        linhas.append(f"{p + 1:02d}: " + ", ".join(marcados))
        inicio += quantas
    return "\n".join(linhas) + "\n"


MARCA = r"\[novo\]|\[continua, item novo\]"


def conferir_secoes(secoes, novos):
    """secoes.txt x novos.txt: cada item do novos.txt tem de aparecer no secoes.txt com a MESMA marca, colado ao nome."""
    erros = []
    no_novos = {m.group(1): m.group(2) for m in re.finditer(rf"^\d\d - (.*?)\.jpg\s+({MARCA})", novos or "", re.M)}
    no_secoes = {}
    for linha in (secoes or "").splitlines():
        if re.match(r"\d\d: ", linha):
            for m in re.finditer(rf"(?:^\d\d: |, )(.+?) ({MARCA})(?=, |$)", linha):
                no_secoes[nome_arquivo(m.group(1))] = m.group(2)
    for nome, marca in no_novos.items():
        if nome not in no_secoes:
            erros.append(f"secoes.txt sem a marca de '{nome}' (novos.txt diz {marca})")
        elif no_secoes[nome] != marca:
            erros.append(f"secoes.txt marca '{nome}' como {no_secoes[nome]}, novos.txt diz {marca}")
    return erros


def lista_saindo(saindo, limite=1500):
    """Os itens que saem, por colecao, em texto (a legenda do Instagram aceita 2200 letras)."""
    linhas, total = [], 0
    for sec in saindo:
        nomes = list(dict.fromkeys(re.sub(r" \+\d+$", "", c["nome"]) for c in loja.montar_cartoes(sec["entradas"])))
        linha = f"• {sec['nome']}: {', '.join(nomes)}"
        total += len(linha) + 1
        if total > limite:
            linhas.append("• e mais itens nas imagens")
            break
        linhas.append(linha)
    return "\n".join(linhas)


def em_quadros(dados, stories=None, cartazes=None):
    """As artes novas com a loja que entrou: (imagens com 3 colecoes, [(colecao, imagem separada)]).
    stories=[] recebe as mesmas imagens em 1080x1920; cartazes=[] recebe cada colecao sozinha em 1080x1350."""
    try:
        import loja_nova                                    # as mesmas colecoes do Telegram: a loja real, nao a previa
        dia = dados["date"][:10]
        grupos = {}
        for e in dados["entries"]:
            if loja_nova.itens(e) and (e.get("layout") or {}).get("name"):
                grupos.setdefault(loja_nova.secao(e), []).append(e)
        chegaram = loja_nova.chegadas(grupos, dia)
        fundos = loja_nova.fundos_da_epic()
        secoes = [(n, len(v), fundos.get(n)) for n, v in chegaram.items()]
        catalogo = proxima_loja.ler_json(proxima_loja.URL_ITENS)["data"]
        return cartoes.montar(dia, secoes, {}, catalogo, dados["entries"], instagram=True, stories=stories,
                              da_loja=chegaram, cartazes=cartazes)
    except Exception as e:
        print("quadros falharam (uso o formato antigo):", repr(e))
        return [], []


def em_4x5(jpg_larga):
    """Faixa larga 1080x450 centrada num quadro 1080x1350 (4:5). Sozinha ela sai mini no Threads, com tarja preta;
    o fundo e a propria faixa ampliada, desfocada e escurecida."""
    import io
    from PIL import ImageFilter, ImageEnhance
    faixa = Image.open(io.BytesIO(jpg_larga)).convert("RGB")
    fundo = ImageOps.fit(faixa, (1080, 1350), Image.LANCZOS, centering=(0.5, 0.5)).filter(ImageFilter.GaussianBlur(40))
    fundo = ImageEnhance.Brightness(fundo).enhance(0.55)
    fundo.paste(faixa, (0, (1350 - faixa.height) // 2))
    buf = io.BytesIO()
    fundo.save(buf, "JPEG", quality=95, subsampling=0)
    return buf.getvalue()


def gerar(dados, destino, so_ultima=False):
    data_loja = dados["date"][:10]
    data = loja.data_brasilia(dados)
    secoes = loja.marcar_secoes(loja.agrupar_secoes(dados["entries"]), data_loja)[:loja.MAX_QUADROS]
    saindo = [s for s in secoes if s.get("ultimo")]
    urls = list({c["img"] for s in (saindo if so_ultima else secoes)
                 for c in loja.montar_cartoes(s["entradas"]) if c["img"]})
    with ThreadPoolExecutor(16) as ex:
        imagens = dict(zip(urls, ex.map(loja.baixar, urls)))
    faltam = sum(1 for v in imagens.values() if v is None)
    vb = loja.baixar(dados.get("vbuckIcon") or "https://fortnite-api.com/images/vbuck.png")

    pasta = os.path.join(destino, datetime.strptime(data_loja, "%Y-%m-%d").strftime("%d-%m-%Y"))
    os.makedirs(pasta, exist_ok=True)
    for antiga in os.listdir(pasta):                                      # so o que este programa cria
        if re.match(r"Ultima chance.*\.jpg$" if so_ultima else r"(\d\d - |Ultima chance|99-codigo).*\.jpg$", antiga):
            os.remove(os.path.join(pasta, antiga))
    sto = os.path.join(pasta, "Stories")
    if os.path.isdir(sto):
        for antiga in os.listdir(sto):
            if re.match(r"(stories-ultima-chance|Ultima chance).*\.jpg$" if so_ultima else r".*\.jpg$", antiga):
                os.remove(os.path.join(sto, antiga))

    def gravar(nome, conteudo):
        with open(os.path.join(pasta, nome), "wb") as f:
            f.write(conteudo)

    nomes_novos = {s["nome"] for s in loja.marcar_secoes(loja.agrupar_secoes(dados["entries"]), data_loja) if s.get("nova")}
    n = 0
    stories, em_pe = [], []
    novas, soltas = ([], []) if so_ultima else em_quadros(dados, stories, em_pe)     # 3 colecoes novas por imagem
    for jpg_ in novas:
        n += 1
        gravar(f"{n:02d} - Loja.jpg", jpg_)
    if stories:                                            # versao 9:16, mesma ordem e numero do feed
        os.makedirs(sto, exist_ok=True)
        for i, jpg_ in enumerate(stories, 1):
            gravar(os.path.join("Stories", f"stories-{i:02d}-loja.jpg"), jpg_)
    for sec in ([] if so_ultima or novas else secoes):     # se os quadros falharem, o formato antigo
        for jpg_ in slides_secao(sec, data, imagens, vb):
            n += 1
            gravar(f"{n:02d} - {nome_arquivo(sec['nome'])}.jpg", jpg_)
    if novas:                                              # slide do codigo, com nome fixo, por ultimo
        import instagram_alertas
        dia_br = datetime.strptime(data_loja, "%Y-%m-%d").strftime("%d/%m/%y")
        try:
            gravar("99-codigo.jpg", instagram_alertas.saida(dia_br, tipo="loja"))
        except Exception as e:
            print("sem o slide do codigo:", repr(e))
        try:                                               # o mesmo, em 9:16, no fim dos Stories
            os.makedirs(sto, exist_ok=True)
            gravar(os.path.join("Stories", "stories-99-codigo.jpg"),
                   instagram_alertas.saida(dia_br, tipo="loja", stories=True))
        except Exception as e:
            print("ATENCAO: sem o codigo nos Stories:", repr(e))
    if soltas:                                             # cada colecao sozinha, para dar destaque a uma
        os.makedirs(os.path.join(pasta, "Separadas"), exist_ok=True)
        for i, (nm, jpg_) in enumerate(soltas, 1):
            gravar(os.path.join("Separadas", f"{i:02d} - {nome_arquivo(nm)}.jpg"), jpg_)
        os.makedirs(os.path.join(pasta, "Separadas 4x5"), exist_ok=True)      # Threads/Instagram: 4:5, sem tarja
        for i, (nm, jpg_) in enumerate(soltas, 1):
            try:
                gravar(os.path.join("Separadas 4x5", f"{i:02d} - {nome_arquivo(nm)}.jpg"), dict(em_pe).get(nm) or em_4x5(jpg_))
            except Exception as e:
                print("sem a Separada 4x5:", nm, repr(e))
    cartoes_ = [c for s in saindo for c in loja.montar_cartoes(s["entradas"])]
    ultimas = slides_ultima(cartoes_, data, imagens, vb) if cartoes_ else []
    for i, jpg_ in enumerate(ultimas, 1):
        gravar(f"Ultima chance {i}.jpg", jpg_)
    if ultimas and not os.environ.get("ARTE_ANTIGA"):      # Stories da ultima chance: extra, nunca segura o feed
        try:
            mes, dia = loja.dia_mes(data)
            os.makedirs(sto, exist_ok=True)
            for i, jpg_ in enumerate(estudio.ultima_chance(cartoes_, mes, dia, imagens, vb, loja.eh_largo,
                                                           loja.preco, stories=True), 1):
                gravar(os.path.join("Stories", f"stories-ultima-chance-{i}.jpg"), jpg_)
        except Exception as e:
            print("sem a ultima chance nos Stories:", repr(e))

    mes, dia = loja.dia_mes(data)
    texto = (f"Loja de itens do Fortnite - {mes} {dia}\n\n"
             "Use o código de criador: lorivas\n\n#fortnite #fortnitebr #lojafortnite #EpicPartner\n")
    if novas:
        texto += "\nItens: https://itemshop.gg/fortnite\n"
    if ultimas:
        texto += (f"\n----- legenda da Última chance -----\n\nÚltima chance - loja de {mes} {dia}\n"
                  f"Sai às 21h (horário de Brasília)\n\n{lista_saindo(saindo)}\n\nUse o código de criador: lorivas\n\n"
                  "#fortnite #fortnitebr #lojafortnite #EpicPartner\n")
    if n and not so_ultima:                                 # as colecoes na ordem das imagens
        nomes = [nm for nm, _ in soltas] if novas else [s["nome"] for s in secoes]
        with open(os.path.join(pasta, "secoes.txt"), "w", encoding="utf-8-sig") as f:
            f.write(texto_secoes(len(novas), nomes, True, nomes_novos) if novas
                    else "".join(f"{s['nome']}" + (" [novo]" if s.get("nova") else "") + "\n" for s in secoes))
        if soltas:                                          # as separadas, uma por linha, com o mesmo [novo]
            with open(os.path.join(pasta, "novos.txt"), "w", encoding="utf-8-sig") as f:
                f.write("".join(f"{i:02d} - {nome_arquivo(nm)}.jpg " + ("[novo]" if nm in nomes_novos else "[continua, item novo]")
                                + "\n" for i, (nm, _) in enumerate(soltas, 1)))
    if cartoes.FALHAS and not so_ultima:                    # trava: seção sem arte não vai disfarçada
        with open(os.path.join(pasta, "secoes.txt"), "a", encoding="utf-8-sig") as f:
            f.write("".join(f"ATENÇÃO - SEM ARTE (não postar, falta resolver): {nm}\n" for nm in cartoes.FALHAS))
        print("ATENCAO: colecoes sem arte:", cartoes.FALHAS)
    with open(os.path.join(pasta, "legenda.txt"), "w", encoding="utf-8-sig") as f:
        f.write(texto)
    print(f"{n} imagens da loja e {len(ultimas)} de ultima chance")
    if faltam:
        print(f"atencao: {faltam} figuras nao baixaram; rode de novo para completar")
    print("Pronto:", pasta)
    return pasta


def telegram_para_o_drive(dados, pasta):
    """Tudo o que vai ao Telegram na loja (loja completa e cada banner) tambem fica no Drive, na subpasta Telegram.
    Se algo falhar, avisa no registro (e no arquivo FALHOU.txt), nunca em silencio."""
    sub = os.path.join(pasta, "Telegram")
    os.makedirs(sub, exist_ok=True)
    try:
        import loja_nova
        pronto = loja_nova.montar(dados)
        for i, j in enumerate(pronto["fotos"], 1):
            open(os.path.join(sub, f"00 - Loja completa {i}.jpg"), "wb").write(j)
        open(os.path.join(sub, "00 - Loja completa (alta qualidade).jpg"), "wb").write(pronto["arquivo"])
        for i, (nm, j) in enumerate(pronto["banners"], 1):
            open(os.path.join(sub, f"{i:02d} - {nome_arquivo(nm)}.jpg"), "wb").write(j)
        if pronto["falhas"]:
            open(os.path.join(sub, "FALHOU.txt"), "w", encoding="utf-8").write(
                "Sem banner por falha: " + ", ".join(pronto["falhas"]) + "\n")
            print("ATENCAO: banners que falharam:", pronto["falhas"])
    except Exception as e:
        print("ATENCAO: nao consegui montar a loja do Telegram para o Drive:", repr(e))
        open(os.path.join(sub, "FALHOU.txt"), "w", encoding="utf-8").write("Falhou: " + repr(e) + "\n")


def conferir_pasta(pasta, data_loja):
    """Checklist antes de fechar a pasta do dia. Devolve a lista do que esta errado ([] = pode fechar):
    arquivos esperados, data, dimensoes (feed 1080x1350, Stories 1080x1920), arte em branco e arquivo orfao."""
    erros = []
    ls = lambda sub="": sorted(os.listdir(os.path.join(pasta, sub))) if os.path.isdir(os.path.join(pasta, sub)) else []
    raiz, stories, sep, tel = ls(), ls("Stories"), ls("Separadas"), ls("Telegram")
    sep45 = ls("Separadas 4x5")
    feed = [a for a in raiz if a.lower().endswith(".jpg")]
    novas = [a for a in feed if re.match(r"\d\d - Loja\.jpg$", a)]

    def lido(nome):
        try:
            return open(os.path.join(pasta, nome), encoding="utf-8-sig").read()
        except OSError:
            return None
    for nome in ("legenda.txt", "secoes.txt"):
        if lido(nome) is None and not (nome == "secoes.txt" and not novas and not feed):
            erros.append(f"falta {nome}")
    if novas:
        for nome in ("99-codigo.jpg",):
            if nome not in raiz:
                erros.append(f"falta {nome}")
        if "stories-99-codigo.jpg" not in stories:
            erros.append("falta Stories/stories-99-codigo.jpg")
        if not [a for a in stories if re.match(r"stories-\d\d-loja\.jpg$", a)]:
            erros.append("faltam os Stories 9:16 da loja")
        if not sep:
            erros.append("a pasta Separadas esta vazia")
        if lido("novos.txt") is None:
            erros.append("falta novos.txt")
        else:                                               # Separadas = exatamente o que o novos.txt lista (sem orfao)
            listados = {m.group(1) for m in re.finditer(r"^(.*?\.jpg)\s", lido("novos.txt"), re.M)}
            if listados != set(sep):
                erros.append("Separadas nao bate com novos.txt: sobra " + str(sorted(set(sep) - listados))
                             + ", falta " + str(sorted(listados - set(sep))))
        erros += conferir_secoes(lido("secoes.txt"), lido("novos.txt"))
        painel = len([l for l in (lido("secoes.txt") or "").splitlines() if re.match(r"\d\d: ", l)])
        if painel and painel != len(novas):
            erros.append(f"secoes.txt descreve {painel} imagens mas a pasta tem {len(novas)}")
    if "FALHOU.txt" in tel:
        erros.append("a loja do Telegram falhou (Telegram/FALHOU.txt)")
    elif not any(a.startswith("00 - Loja completa") for a in tel):
        erros.append("falta a loja completa na subpasta Telegram")
    leg = lido("legenda.txt") or ""
    esperado = datetime.strptime(data_loja, "%Y-%m-%d")
    if leg and f"{loja.MESES[esperado.month - 1]} {esperado.day}" not in leg:
        erros.append("a data da legenda nao e a da pasta (" + f"{loja.MESES[esperado.month - 1]} {esperado.day}" + ")")

    def confere(sub, nomes, tam):
        for a in nomes:
            if not a.lower().endswith(".jpg"):
                continue
            try:
                im = Image.open(os.path.join(pasta, sub, a))
                if im.size != tam:
                    erros.append(f"{os.path.join(sub, a)} tem {im.size[0]}x{im.size[1]} (esperado {tam[0]}x{tam[1]})")
                    continue
                cinza = ImageOps.grayscale(im.convert("RGB")).resize((64, 64))
                px = list(cinza.getdata())
                media = sum(px) / len(px)
                if (sum((v - media) ** 2 for v in px) / len(px)) ** 0.5 < 8:
                    erros.append(f"{os.path.join(sub, a)} parece em branco ou quebrada")
            except Exception as e:
                erros.append(f"{os.path.join(sub, a)} nao abre: {e!r}")
    confere("", feed, (1080, 1350))
    confere("Stories", stories, (1080, 1920))
    erros += [f"skin fora de 70 a 85% da altura no cartaz: {n}" for n in cartoes.ESCALA_RUIM]
    if novas and sep45 != sep:
        erros.append("Separadas 4x5 nao bate com Separadas: sobra " + str(sorted(set(sep45) - set(sep)))
                     + ", falta " + str(sorted(set(sep) - set(sep45))))
    confere("Separadas 4x5", sep45, (1080, 1350))
    return erros


def para_o_drive():
    login = os.environ.get("GDRIVE_LOGIN")
    if not login:
        print("sem o Secret GDRIVE_LOGIN: nada a enviar para o Drive"); return
    dados = buscar(True)
    esperado = (datetime.now(timezone.utc) + timedelta(minutes=30)).strftime("%Y-%m-%d")
    if dados["date"][:10] < esperado and not os.environ.get("FORCAR"):
        print("a loja nova ainda nao entrou; fica para a proxima execucao"); return
    nuvem = drive_nuvem.Drive(login)
    nome = datetime.strptime(dados["date"][:10], "%Y-%m-%d").strftime("%d-%m-%Y")
    destino = nuvem.pasta("Lorivas", "Loja Fortnite", nome)
    if nuvem.achar("legenda.txt", destino) and not os.environ.get("FORCAR"):
        print("a loja deste dia ja esta no Drive"); return
    with tempfile.TemporaryDirectory() as local:
        pasta = gerar(dados, local)
        telegram_para_o_drive(dados, pasta)
        erros = conferir_pasta(pasta, dados["date"][:10])
        if erros:                                      # entrega o resto, marca o defeito e avisa: nunca em silencio
            print("CHECKLIST DA LOJA FALHOU:", erros)
            nuvem.enviar(destino, "ATENCAO.txt", ("Checklist da entrega falhou:\n- " + "\n- ".join(erros) + "\n").encode("utf-8-sig"))
            try:
                loja.avisar_dono(f"⚠️ Loja de {nome}: a conferência da pasta no Drive achou problema (a pasta foi "
                                 "entregue com o arquivo ATENCAO.txt):\n- " + "\n- ".join(erros[:8]))
            except Exception as e:
                print("nao consegui avisar o dono:", repr(e))
        else:                                          # passou: tira o aviso de uma entrega anterior do mesmo dia
            nuvem.manter_so(destino, set(), r"^ATENCAO\.txt$")
        arquivos = sorted(os.listdir(pasta), key=lambda a: (a == "legenda.txt", a))   # a legenda vai por ultimo
        for subpasta in ("Separadas", "Separadas 4x5", "Stories", "Telegram"):                                     # antes da legenda
            if subpasta in arquivos:
                arquivos.remove(subpasta)
                sub = nuvem.pasta("Lorivas", "Loja Fortnite", nome, subpasta)
                if subpasta in ("Separadas", "Separadas 4x5", "Telegram"):                              # refazer nao deixa resíduo
                    nuvem.manter_so(sub, set(os.listdir(os.path.join(pasta, subpasta))))
                elif subpasta == "Stories":                                            # e tira os nomes antigos
                    nuvem.manter_so(sub, set(os.listdir(os.path.join(pasta, subpasta))),
                                    r"^(stories-.*|\d\d - Loja|Ultima chance \d+)\.jpg$")
                for a in sorted(os.listdir(os.path.join(pasta, subpasta))):
                    with open(os.path.join(pasta, subpasta, a), "rb") as f:
                        nuvem.enviar(sub, a, f.read())
        if "01 - Loja.jpg" in arquivos or "02 - Loja.jpg" in arquivos:
            nuvem.manter_so(destino, set(arquivos), r"^\d\d - Loja\.jpg$")
        for a in arquivos:                                                            # (marca que terminou)
            with open(os.path.join(pasta, a), "rb") as f:
                nuvem.enviar(destino, a, f.read())
    print("no Google Drive:", len(arquivos), "arquivos em Lorivas/Loja Fortnite/" + nome)


def main():
    if "--drive" in sys.argv:
        para_o_drive(); return
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    destino = args[0] if args else DESTINO
    if sys.stdout is None:                                  # rodando sem janela (pythonw): anota num arquivo
        os.makedirs(destino, exist_ok=True)
        sys.stdout = sys.stderr = open(os.path.join(destino, "registro.txt"), "a", encoding="utf-8", buffering=1)
    print(f"--- {datetime.now():%d/%m/%Y %H:%M}", " ".join(sys.argv[1:]))
    pasta = gerar(buscar("--esperar" in sys.argv), destino, "--ultima" in sys.argv)
    if "--abrir" in sys.argv:
        os.startfile(pasta)


if __name__ == "__main__":
    main()
