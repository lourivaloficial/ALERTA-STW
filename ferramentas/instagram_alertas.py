"""Gera os alertas do dia no formato do Instagram e Threads (1080x1350), para postar a mao.
  python ferramentas/instagram_alertas.py [pasta]     salva numa pasta do HD (no PC, com o login da Epic salvo nele)
  python ferramentas/instagram_alertas.py --telegram  manda para a conversa privada do dono com o bot, 1x por dia (--de-novo repete)
  python ferramentas/instagram_alertas.py --drive      grava no Google Drive (Lorivas/Alertas Salve o Mundo/data),
      em ordem, 1x por dia (--de-novo repete). Secret GDRIVE_LOGIN.
Para o bot conseguir escrever no privado, o dono precisa ter tocado em "Iniciar" na conversa dele uma vez."""
import io, json, os, random, sys, urllib.error, urllib.request, uuid
from datetime import datetime, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "robos"))
sys.path.insert(1, os.path.join(RAIZ, "ferramentas"))
import alertas, epic, estudio
from PIL import Image, ImageDraw, ImageFilter, ImageOps

DESTINO = r"G:\Lorivas\Instagram e Threads\Alertas Salve o Mundo"
ESTADO = "estado/ultimo_instagram.txt"
alertas.QUADRO = alertas.ALTURA_MAX = 1350
alertas.MAT_POR_PAGINA = 13


LINHA_APP_INSTA = "App Radar STW no link da bio"


def legenda_instagram(texto):
    """Mesma legenda, mas sem o endereco (no Instagram a legenda nao clica): manda olhar o link da bio."""
    return texto.replace(f"App Radar STW, filtre as missões: {alertas.SITE_URL}", LINHA_APP_INSTA)


def legenda(grupos, data):
    """Curta (cabe no Threads, limite de 500 letras) e sem falar em venda."""
    itens = "\n".join(f"• {rotulo}: {total}" for rotulo, total, *_ in alertas.contagem(grupos)
                      if total and rotulo != "Projetos lendários")
    proj = grupos.get("projetos_lendarios") or []
    if proj:                                                # nomes e onde cai (cabe no limite do Threads)
        nomes = "; ".join(f"{l['nome']} ({l['mapa'] or 'mapa'}, poder {l['power']})" for l in proj[:4])
        itens += f"\n• Projetos lendários: {nomes}" + (f" e mais {len(proj) - 4}" if len(proj) > 4 else "")
    return (f"Alertas do Salve o Mundo - {data[:5]}\n\n{itens}\n\n"
            "App Radar STW, filtre as missões: " + alertas.SITE_URL + "\n\n"
            "Use o código de criador: lorivas\n\n#fortnite #fortnitebr #salveomundo")


# artes oficiais do Salve o Mundo (arte/stw/capas) e onde fica o centro da cena na largura de cada uma
CENTROS = {"salve_o_mundo": 0.50, "rei_da_tempestade": 0.71, "defesa": 0.76, "estrada": 0.66,
           "quadrinhos": 0.40, "invasao": 0.68, "durr_burger": 0.66, "tempestade_roxa": 0.50, "bagunca": 0.52,
         "cybar": 0.47, "base": 0.40, "horrores": 0.72}
FUNDO_CAPA = (14, 10, 34)                                   # quase preto arroxeado, o tom da tempestade


# skins do banner final: (arquivo em arte/apoio, cor do centro, cor das bordas)
FOCOS = {"outono": 0.5, "raio": 0.36, "overwatch": 0.5, "praia": 0.5, "salve_o_mundo": 0.47, "invasao": 0.70, "durr_burger": 0.66, "onibus": 0.55, "lhamas": 0.37,
         "tempestade_roxa": 0.50, "nave": 0.27, "trem": 0.36, "peste": 0.55, "bagunca": 0.52,
         "cybar": 0.47, "torres": 0.55, "neon": 0.66, "onibus_jonesy": 0.43,
         "anime_rosa": 0.50, "urso": 0.47, "skye": 0.62, "base": 0.40, "evento": 0.53, "rainha_gelo": 0.52,
         "gato": 0.52, "capacete": 0.38, "jonesy": 0.32, "ossos": 0.62,
         "horrores": 0.72, "anime_azul": 0.52, "biscoito": 0.36, "lhama_maos": 0.50, "renegada": 0.50,
         "onibus_desenho": 0.38, "lhama_deserto": 0.28, "motel": 0.50, "robo": 0.62, "fuga": 0.42,
         "meteoros": 0.50, "golpe": 0.58}
APOIO = (("valentia", (34, 96, 214)),)


def destaque_da_capa(grupos):
    """(numero, rotulo, icone) do que mais chama no dia: V-Bucks; sem eles, mitico; depois lendarios."""
    a = alertas
    vb = sum(l["vbucks"] for l in grupos["vbucks"])
    if vb:
        return str(vb), "V-BUCKS", a.icone_vbucks(150)
    for chave, um, varios in (("sobreviventes", "LÍDER", "LÍDERES"), ("herois", "HERÓI", "HERÓIS"),
                              ("defensores", "DEFENSOR", "DEFENSORES")):
        miticos = [l for l in grupos[chave] if l["mitico"]]
        if miticos:
            n = sum(l["qtd"] for l in miticos)
            return str(n), f"{um} MÍTICO" if n == 1 else f"{varios} MÍTICOS", a.icone(miticos[0]["icone"], 150)
    for chave, um, varios in (("sobreviventes", "SOBREVIVENTE LENDÁRIO", "SOBREVIVENTES LENDÁRIOS"),
                              ("herois", "HERÓI LENDÁRIO", "HERÓIS LENDÁRIOS")):
        linhas = grupos[chave]
        if linhas:
            n = sum(l["qtd"] for l in linhas)
            ic = a.foto_sobrevivente(150) if chave == "sobreviventes" else a.icone(linhas[0]["icone"], 150)
            return str(n), um if n == 1 else varios, ic
    return None


def selo(im, grupos):
    """Quadro grande na capa com o numero do dia."""
    a = alertas
    achado = destaque_da_capa(grupos)
    if not achado:
        return
    numero, rotulo, ic = achado
    d = ImageDraw.Draw(im)
    tam = 70
    while d.textlength(rotulo, font=a.anton(tam)) > 620 and tam > 34:
        tam -= 2
    larg_n = d.textlength(numero, font=a.anton(150))
    largura = int((150 + 30 if ic else 0) + max(larg_n, d.textlength(rotulo, font=a.anton(tam))) + 90)
    x, y, alt = (im.width - largura) // 2, 1010, 250
    camada = Image.new("RGBA", im.size)
    ImageDraw.Draw(camada).rounded_rectangle([x, y, x + largura, y + alt], 36, fill=FUNDO_CAPA + (225,),
                                             outline=a.DESTAQUE, width=5)
    im.alpha_composite(camada)
    tx = x + 45
    if ic:
        im.alpha_composite(ic, (tx, y + (alt - 150) // 2))
        tx += 180
    d = ImageDraw.Draw(im)
    d.text((tx, y + 98), numero, font=a.anton(150), fill=a.DESTAQUE, anchor="lm")
    d.text((tx, y + 205), rotulo, font=a.anton(tam), fill="white", anchor="lm")


def linha_projetos(im, grupos):
    """Capa: uma faixa fina acima do quadro do numero com os projetos lendarios do dia (so quando houver)."""
    a = alertas
    proj = grupos.get("projetos_lendarios") or []
    if not proj:
        return
    nomes = [l["nome"] for l in proj[:2]]
    texto = "PROJETOS LENDÁRIOS: " + "  •  ".join(nomes).upper() + (f"  +{len(proj) - 2}" if len(proj) > 2 else "")
    d = ImageDraw.Draw(im)
    tam = 36
    while d.textlength(texto, font=a.anton(tam)) > im.width - 200 and tam > 22:
        tam -= 2
    larg = int(d.textlength(texto, font=a.anton(tam))) + 70
    x, y, alt = (im.width - larg) // 2, 934, 58
    camada = Image.new("RGBA", im.size)
    ImageDraw.Draw(camada).rounded_rectangle([x, y, x + larg, y + alt], 29, fill=FUNDO_CAPA + (225,),
                                             outline=a.DESTAQUE, width=3)
    im.alpha_composite(camada)
    ImageDraw.Draw(im).text((im.width / 2, y + alt / 2 + 1), texto, font=a.anton(tam), fill="white", anchor="mm")


def capa(data, qual=None, grupos=None):
    """Poster que abre o carrossel: uma arte oficial por dia, com o titulo em cima."""
    a = alertas
    W, H = a.W, 1350
    pasta = os.path.join(a.PASTA, "stw", "capas")            # toda imagem nova na pasta entra no rodizio
    capas = sorted(f for f in os.listdir(pasta) if f.lower().endswith((".webp", ".jpg", ".png")))
    arquivo = capas[qual if qual is not None else datetime.strptime(data, "%d/%m/%y").toordinal() % len(capas)]
    fundo = a.TEMA.get("arte")                               # nunca a mesma arte que ja esta atras das listas
    if qual is None and fundo and os.path.splitext(arquivo)[0] == fundo[3]:
        arquivo = capas[(capas.index(arquivo) + 1) % len(capas)]
    centro = CENTROS.get(os.path.splitext(arquivo)[0], 0.5)
    arte = Image.open(os.path.join(pasta, arquivo)).convert("RGBA")
    alt = 1100
    arte = arte.resize((round(arte.width * alt / arte.height), alt), Image.LANCZOS)
    x = min(max(int(arte.width * centro - W / 2), 0), arte.width - W)
    im = Image.new("RGBA", (W, H), FUNDO_CAPA + (255,))
    im.alpha_composite(arte.crop((x, 0, x + W, alt)), (0, H - alt))

    def faixa(de, ate, inicio, fim):                        # degrade do tom escuro
        g = Image.linear_gradient("L").resize((W, ate - de)).point(lambda v: int(inicio + (fim - inicio) * v / 255))
        c = Image.new("RGBA", (W, ate - de), FUNDO_CAPA + (0,))
        c.putalpha(g)
        im.alpha_composite(c, (0, de))

    faixa(H - alt, H - alt + 330, 255, 0)
    faixa(1150, H, 0, 235)

    base = Image.open(os.path.join(a.PASTA, "logo.png")).convert("RGBA")
    base = base.crop(base.getbbox())
    logo = base.resize((250, round(base.height * 250 / base.width)), Image.LANCZOS)
    im.alpha_composite(logo, ((W - 250) // 2, 26))
    d = ImageDraw.Draw(im)
    topo = 26 + logo.height
    d.text((W / 2, topo + 112), "ALERTAS", font=a.anton(176), fill="white", anchor="mm")
    d.text((W / 2, topo + 236), f"SALVE O MUNDO  •  {data[:5]}", font=a.anton(48), fill=a.DESTAQUE, anchor="mm",
           stroke_width=2, stroke_fill=FUNDO_CAPA)
    for x, texto, cor, ancora in ((40, "CÓDIGO: LORIVAS", "white", "lm"), (W - 40, "ARRASTE  ›", a.DESTAQUE, "rm")):
        d.text((x, 1304), texto, font=a.anton(34), fill=cor, anchor=ancora, stroke_width=2, stroke_fill=FUNDO_CAPA)
    if grupos and not os.environ.get("ARTE_ANTIGA"):
        try:
            selo(im, grupos)
        except Exception as e:
            print("sem o selo na capa:", repr(e))
        try:
            linha_projetos(im, grupos)
        except Exception as e:
            print("sem a linha de projetos na capa:", repr(e))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=97, subsampling=0)
    return buf.getvalue()


def saida(data, qual=None, tipo="alertas", rodape=None, stories=False):
    """Ultimo slide de um carrossel: a arte oficial de fundo muda conforme o dia e o tipo do post.
    Se a arte nova falhar (ou ARTE_ANTIGA=1), sai a antiga."""
    if not os.environ.get("ARTE_ANTIGA"):
        try:
            pasta = os.path.join(alertas.PASTA, "apoio")
            fundos = sorted(f for f in os.listdir(os.path.join(pasta, "fundos")) if f.endswith(".jpg"))
            n = datetime.strptime(data, "%d/%m/%y").toordinal() + {"alertas": 0, "herois": 1, "loja": 2}[tipo]
            nome = fundos[(qual if qual is not None else n) % len(fundos)]
            if qual is None:                       # nunca a mesma arte da capa do mesmo dia
                capas = sorted(f for f in os.listdir(os.path.join(alertas.PASTA, "stw", "capas"))
                               if f.lower().endswith((".webp", ".jpg", ".png")))
                hoje = capas[datetime.strptime(data, "%d/%m/%y").toordinal() % len(capas)]
                usadas = {os.path.splitext(hoje)[0]}
                if tipo == "alertas" and alertas.TEMA.get("arte"):   # nem a arte que esta atras das listas
                    usadas.add(alertas.TEMA["arte"][3])
                    i = capas.index(hoje)
                    if os.path.splitext(hoje)[0] == alertas.TEMA["arte"][3]:
                        usadas.add(os.path.splitext(capas[(i + 1) % len(capas)])[0])
                k = n
                while os.path.splitext(nome)[0] in usadas:
                    k += 1
                    nome = fundos[k % len(fundos)]
            return estudio.banner_codigo(Image.open(os.path.join(pasta, "fundos", nome)),
                                         Image.open(os.path.join(pasta, "tela.png")), tipo,
                                         FOCOS.get(nome[:-4], 0.5), rodape, stories)
        except Exception as e:
            if stories:
                raise                                  # sem versao antiga em 9:16: quem chamou avisa
            print("banner novo do codigo falhou (uso o antigo):", repr(e))
    if stories:
        raise RuntimeError("banner do codigo em 9:16 so existe na arte nova")
    return saida_antiga(data, qual)


def saida_antiga(data, qual=None):
    """Ultimo slide, com cara de capa de revista: "use o codigo", uma skin com pose e a tela do jogo."""
    a = alertas
    W, H = a.W, 1350
    nome, cor = APOIO[qual if qual is not None else datetime.strptime(data, "%d/%m/%y").toordinal() % len(APOIO)]
    pasta = os.path.join(a.PASTA, "apoio")
    noite = tuple(c // 11 + 4 for c in cor)
    claro = tuple(min(255, int(c * 0.35 + 165)) for c in cor)          # a cor do dia bem clarinha, para os realces
    im = Image.new("RGBA", (W, H), noite + (255,))

    def luz(x, y, raio, rgb, forca):                                   # mancha de cor desfocada
        m = ImageOps.invert(Image.radial_gradient("L")).point(lambda v: int(min(255, max(v - 75, 0) * 1.42) * forca))
        m = m.resize((raio * 2, raio * 2), Image.BICUBIC)
        c = Image.new("RGBA", m.size, rgb + (0,))
        c.putalpha(m)
        camada = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        camada.paste(c, (x - raio, y - raio))
        im.alpha_composite(camada)

    luz(300, 760, 900, cor, 1.0)
    luz(980, 120, 560, cor, 0.55)
    sorte = random.Random(nome)                                        # bolinhas desfocadas, sempre iguais por skin
    for _ in range(46):
        luz(sorte.randrange(W), sorte.randrange(H), sorte.randrange(10, 46), claro, sorte.uniform(0.12, 0.4))

    def degrade(texto, tam, y, de, ate):                               # titulo gigante em degrade, com sombra
        fonte = a.anton(tam)
        while fonte.getlength(texto) > W - 70:
            tam -= 4
            fonte = a.anton(tam)
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).text((W / 2, y), texto, font=fonte, fill=255, anchor="mm")
        sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sombra.paste((0, 0, 0, 190), (0, 12), m)
        im.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(12)))
        x0, y0, x1, y1 = m.getbbox()
        g = Image.linear_gradient("L").resize((x1 - x0, y1 - y0))
        cores = Image.new("RGBA", (W, H), de + (255,))
        cores.paste(Image.composite(Image.new("RGBA", g.size, ate + (255,)), Image.new("RGBA", g.size, de + (255,)), g), (x0, y0))
        cores.putalpha(m)
        im.alpha_composite(cores)

    skin = Image.open(os.path.join(pasta, nome + ".webp")).convert("RGBA")
    alt = 1330
    skin = skin.resize((round(skin.width * alt / skin.height), alt), Image.LANCZOS)
    sx, sy = 385 - skin.width // 2, 462
    sx = max(sx, -70)
    a.marca.sombra_de(im, skin, sx, sy, forca=0.7, desfoque=34, desce=16)
    im.alpha_composite(skin.crop((max(-sx, 0), 0, skin.width, H - sy)), (max(sx, 0), sy))

    degrade("USE O CÓDIGO", 196, 142, (255, 255, 255), (224, 228, 244))
    degrade("LORIVAS", 292, 360, (255, 255, 255), claro)

    tela = Image.open(os.path.join(pasta, "tela.png")).convert("L")     # a tela do jogo, na cor do dia
    tom = tuple(min(255, int(c * 0.8) + 30) for c in cor)
    tela = ImageOps.colorize(tela, black=(0, 0, 0), white=(255, 255, 255), mid=tom, midpoint=90).convert("RGBA")
    tela = tela.resize((610, round(tela.height * 610 / tela.width)), Image.LANCZOS)
    m = Image.new("L", tela.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, tela.width - 1, tela.height - 1], 20, fill=255)
    tela.putalpha(m)
    ImageDraw.Draw(tela).rounded_rectangle([0, 0, tela.width - 1, tela.height - 1], 20, outline=claro, width=3)
    tela = tela.rotate(-3, expand=True, resample=Image.BICUBIC)
    tx, ty = W - tela.width - 18, 548
    a.marca.sombra_de(im, tela, tx, ty, forca=0.75, desfoque=30, desce=22)
    im.alpha_composite(tela, (tx, ty))

    d = ImageDraw.Draw(im)
    d.text((1036, 510), "SE QUISER ME APOIAR", font=a.anton(36), fill="white", anchor="rm", stroke_width=2,
           stroke_fill=noite)
    luz(860, 1085, 420, noite, 0.9)                                    # escurece atras do recado
    d = ImageDraw.Draw(im)
    x = 530
    for n, linha in enumerate((("SEU APOIO ", "ME AJUDA"), ("A TRAZER ALERTAS", ""), ("TODO SANTO DIA.", ""),
                               ("VALEU DEMAIS!", ""))):
        px = x
        for k, pedaco in enumerate(linha):
            d.text((px, 996 + n * 58), pedaco, font=a.anton(48), fill=claro if k or n == 3 else (255, 255, 255),
                   anchor="lm", stroke_width=2, stroke_fill=noite)
            px += d.textlength(pedaco, font=a.anton(48))
    for n, linha in enumerate(("Usou o código? Manda o print no", "nosso grupo no Telegram (link na bio)")):
        d.text((x, 1228 - 4 + n * 36 - 4), linha, font=a.letra("Medium", 30), fill="white", anchor="lm",
               stroke_width=2, stroke_fill=noite)

    barra = Image.new("RGBA", (W, H), (0, 0, 0, 0))                    # rodape em capsula
    ImageDraw.Draw(barra).rounded_rectangle([34, 1278, W - 34, 1336], 29, fill=noite + (215,),
                                            outline=claro + (170,), width=2)
    im.alpha_composite(barra)
    d = ImageDraw.Draw(im)
    d.text((68, 1307), "CÓDIGO", font=a.anton(34), fill="white", anchor="lm")
    d.text((68 + d.textlength("CÓDIGO ", font=a.anton(34)), 1307), "LORIVAS", font=a.anton(34), fill=claro, anchor="lm")
    d.text((W - 68, 1307), "#EpicPartner", font=a.letra("Medium", 30), fill="white", anchor="rm")
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=97, subsampling=0)
    return buf.getvalue()


def dados_json(grupos, agora):
    """Os mesmos numeros das imagens, para outro programa ler sem adivinhar."""
    def linha(l):
        d = {"nome": l["nome"], "poder": l["power"], "missao": alertas.texto_missao(l["missao"]),
             "mapa": l["mapa"], "aventura": l["aventura"], "mitico": l["mitico"]}
        if "categoria" in l:                                  # projeto lendario: arma ou armadilha
            d["categoria"] = l["categoria"]
            d["quantidade"] = l.get("qtd", 1)
        elif "vbucks" in l:
            d["vbucks"] = l["vbucks"]
        else:
            d["quantidade"] = l.get("qtd", 1)
        return d
    return json.dumps({"data": f"{agora:%Y-%m-%d}",
                       "resumo": {rotulo: total for rotulo, total, *_ in alertas.contagem(grupos)},
                       **{chave: [linha(l) for l in linhas] for chave, linhas in grupos.items()}},
                      ensure_ascii=False, indent=2)


def gerar(mundo, agora):
    """(imagens na ordem do carrossel, legenda, dados.json)."""
    data = agora.strftime("%d/%m/%y")                       # a mesma data usada no Telegram
    grupos = alertas.separar(epic.missoes(mundo))
    imagens, _ = alertas.montar(grupos, data, mundo)
    resumo = imagens.pop()                                  # no carrossel o resumo vem logo depois da capa
    # ordem do dono: capa, resumo, V-Bucks (se houver), sobreviventes, herois, defensores, materiais, as 160 e o banner do codigo
    extra = alertas.extra_160(mundo, data)
    final = ([extra[0]] if extra else []) + [saida(data)]     # o banner do codigo fecha o carrossel
    meio = [j for item in imagens for j in (item if isinstance(item, list) else [item])]
    abertura = [capa(data, grupos=grupos), resumo]
    if len(abertura) + len(meio) + len(final) > 10:          # vai ate 10: sai o resumo antes de cortar alerta
        abertura.pop()
    paginas = abertura + meio[:10 - len(abertura) - len(final)] + final
    return paginas, legenda(grupos, data), dados_json(grupos, agora)


def salvar(paginas, texto, dados, pasta, agora):
    pasta = os.path.join(pasta, agora.strftime("%Y-%m-%d"))
    os.makedirs(pasta, exist_ok=True)
    for antiga in os.listdir(pasta):
        if antiga.endswith(".jpg"):
            os.remove(os.path.join(pasta, antiga))
    for n, jpg in enumerate(paginas, 1):
        with open(os.path.join(pasta, f"{n:02d}.jpg"), "wb") as f:
            f.write(jpg)
        print(f"{n:02d}.jpg", Image.open(io.BytesIO(jpg)).size)
    with open(os.path.join(pasta, "dados.json"), "w", encoding="utf-8") as f:
        f.write(dados)
    with open(os.path.join(pasta, "legenda.txt"), "w", encoding="utf-8-sig") as f:
        f.write(texto)
    print("Pronto:", pasta)


def telegram(metodo, campos, arquivos=()):
    b = uuid.uuid4().hex
    corpo = b""
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for chave, nome, dados in arquivos:
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="{chave}"; filename="{nome}"\r\n'
                  f'Content-Type: image/jpeg\r\n\r\n').encode() + dados + b"\r\n"
    req = urllib.request.Request(f"https://api.telegram.org/bot{alertas.TELEGRAM_TOKEN}/{metodo}",
                                 data=corpo + f"--{b}--\r\n".encode(),
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return json.loads(alertas.abrir(req, 120).decode())["result"]


def mandar(paginas, texto, agora):
    """Imagens como arquivo (sem perder qualidade) e a legenda numa mensagem separada, facil de copiar."""
    admins = telegram("getChatAdministrators", {"chat_id": alertas.TELEGRAM_CHAT_ID})
    dono = next(a["user"]["id"] for a in admins if a["status"] == "creator")      # nao imprimir: repositorio publico
    nomes = [f"{agora:%d-%m}_{n:02d}.jpg" for n in range(1, len(paginas) + 1)]
    insta = legenda_instagram(texto)
    if insta != texto:                                       # o app vai por link no Threads e pela bio no Instagram
        telegram("sendMessage", {"chat_id": dono, "text": "Legenda do THREADS (com link):\n\n" + texto})
        telegram("sendMessage", {"chat_id": dono, "text": "Legenda do INSTAGRAM (link na bio):\n\n" + insta})
    else:
        telegram("sendMessage", {"chat_id": dono, "text": texto})
    if len(paginas) == 1:
        telegram("sendDocument", {"chat_id": dono}, [("document", nomes[0], paginas[0])])
    else:
        midia = [{"type": "document", "media": f"attach://f{i}"} for i in range(len(paginas))]
        telegram("sendMediaGroup", {"chat_id": dono, "media": json.dumps(midia)},
                 [(f"f{i}", nomes[i], jpg) for i, jpg in enumerate(paginas)])


def conferir(paginas, texto, dados, agora):
    """Checklist antes de fechar a pasta dos alertas: imagens 1080x1350 e nao em branco, slide do codigo por ultimo,
    dados.json valido (com o campo projetos_lendarios), data da legenda igual a do dia. [] = pode fechar."""
    erros = []
    if len(paginas) < 3:
        erros.append(f"so {len(paginas)} imagens (esperado capa, alertas e o slide do codigo)")
    for n, jpg in enumerate(paginas, 1):
        try:
            im = Image.open(io.BytesIO(jpg))
            if im.size != (1080, 1350):
                erros.append(f"imagem {n:02d} tem {im.size[0]}x{im.size[1]} (esperado 1080x1350)"); continue
            px = list(ImageOps.grayscale(im.convert("RGB")).resize((64, 64)).getdata())
            media = sum(px) / len(px)
            if (sum((v - media) ** 2 for v in px) / len(px)) ** 0.5 < 8:
                erros.append(f"imagem {n:02d} parece em branco ou quebrada")
        except Exception as e:
            erros.append(f"imagem {n:02d} nao abre: {e!r}")
    try:
        d = json.loads(dados)
        if "projetos_lendarios" not in d:
            erros.append("dados.json sem o campo projetos_lendarios")
        if d.get("data") != f"{agora:%Y-%m-%d}":
            erros.append("data do dados.json diferente da pasta")
    except ValueError:
        erros.append("dados.json invalido")
    if f"{agora:%d/%m}" not in texto:
        erros.append("a data da legenda nao e a do dia")
    return erros


def para_o_drive(mundo, agora):
    login = os.environ.get("GDRIVE_LOGIN")
    if not login:
        print("sem o Secret GDRIVE_LOGIN: nada a enviar para o Drive"); return
    import drive_nuvem
    nuvem = drive_nuvem.Drive(login)
    destino = nuvem.pasta("Lorivas", "Alertas Salve o Mundo", f"{agora:%d-%m-%Y}")
    if "--de-novo" not in sys.argv and nuvem.achar("legenda.txt", destino):
        print("os alertas deste dia já estão no Drive"); return
    paginas, texto, dados = gerar(mundo, agora)
    erros = conferir(paginas, texto, dados, agora)
    if erros:                                           # entrega mesmo assim, marca o defeito e avisa: nunca em silencio
        print("CHECKLIST DOS ALERTAS FALHOU:", erros)
        nuvem.enviar(destino, "ATENCAO.txt", ("Checklist da entrega falhou:\n- " + "\n- ".join(erros) + "\n").encode("utf-8-sig"))
        try:
            alertas.avisar_dono(f"⚠️ Alertas de {agora:%d/%m}: a conferência da pasta no Drive achou problema "
                                "(entregue com ATENCAO.txt):\n- " + "\n- ".join(erros[:8]))
        except Exception as e:
            print("nao consegui avisar o dono:", repr(e))
    else:
        nuvem.manter_so(destino, set(), r"^ATENCAO\.txt$")
    for n, jpg in enumerate(paginas, 1):                # o ultimo e o slide do codigo, com nome fixo
        nuvem.enviar(destino, "99-codigo.jpg" if n == len(paginas) else f"{n:02d}.jpg", jpg)
    nuvem.enviar(destino, "dados.json", dados.encode("utf-8"))
    nuvem.enviar(destino, "legenda.txt", texto.encode("utf-8-sig"))     # por ultimo: marca que terminou
    print("no Google Drive:", len(paginas), "imagens dos alertas")


def main():
    no_telegram = "--telegram" in sys.argv
    mundo = epic.baixar_mundo()
    ate = epic.validade(mundo)
    agora = datetime.now(timezone.utc)
    if not ate or datetime.fromisoformat(ate.replace("Z", "+00:00")) <= agora:
        print("Os alertas novos ainda não saíram. Tente daqui a alguns minutos.")
        sys.exit(0 if no_telegram or "--drive" in sys.argv else 1)
    if "--drive" in sys.argv:
        para_o_drive(mundo, agora); return
    if no_telegram and "--de-novo" not in sys.argv and os.path.exists(ESTADO) and open(ESTADO).read().strip() == ate:
        print("as artes de hoje já foram enviadas"); return
    paginas, texto, dados = gerar(mundo, agora)
    if not no_telegram:
        salvar(paginas, texto, dados, sys.argv[1] if len(sys.argv) > 1 else DESTINO, agora)
        return
    try:
        mandar(paginas, texto, agora)
    except urllib.error.HTTPError as e:
        if e.code != 403:
            raise
        sys.exit('O bot ainda não pode escrever no privado: abra a conversa com ele e toque em "Iniciar".')
    open(ESTADO, "w").write(ate)
    print("artes enviadas no privado:", len(paginas))


if __name__ == "__main__":
    main()
