"""Gera os alertas do dia no formato do Instagram e Threads (1080x1350), para postar a mao.
  python ferramentas/instagram_alertas.py [pasta]     salva numa pasta do HD (no PC, com o login da Epic salvo nele)
  python ferramentas/instagram_alertas.py --telegram  manda para a conversa privada do dono com o bot, 1x por dia (--de-novo repete)
Para o bot conseguir escrever no privado, o dono precisa ter tocado em "Iniciar" na conversa dele uma vez."""
import io, json, os, sys, urllib.error, urllib.request, uuid
from datetime import datetime, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "robos"))
import alertas, epic
from PIL import Image, ImageDraw, ImageOps

DESTINO = r"G:\Lorivas\Instagram e Threads\Alertas Salve o Mundo"
ESTADO = "estado/ultimo_instagram.txt"
alertas.QUADRO = alertas.ALTURA_MAX = 1350
alertas.MAT_POR_PAGINA = 10


def legenda(grupos, data):
    """Curta (cabe no Threads, limite de 500 letras) e sem falar em venda."""
    itens = "\n".join(f"• {rotulo}: {total}" for rotulo, total, *_ in alertas.contagem(grupos) if total)
    return (f"Alertas do Salve o Mundo - {data[:5]}\n\n{itens}\n\n"
            "Use o código de criador: lorivas\n\n#fortnite #fortnitebr #salveomundo")


# artes oficiais do Salve o Mundo (arte/stw/capas) e onde fica o centro da cena na largura de cada uma
CAPAS = (("salve_o_mundo", 0.50), ("rei_da_tempestade", 0.71), ("defesa", 0.76),
         ("estrada", 0.66), ("quadrinhos", 0.40))
FUNDO_CAPA = (14, 10, 34)                                   # quase preto arroxeado, o tom da tempestade


def capa(data, qual=None):
    """Poster que abre o carrossel: uma arte oficial por dia, com o titulo em cima."""
    a = alertas
    W, H = a.W, 1350
    nome, centro = CAPAS[qual if qual is not None else datetime.strptime(data, "%d/%m/%y").toordinal() % len(CAPAS)]
    arte = Image.open(os.path.join(a.PASTA, "stw", "capas", nome + ".webp")).convert("RGBA")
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
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=97, subsampling=0)
    return buf.getvalue()


def gerar(mundo, agora):
    """(imagens na ordem do carrossel, legenda)."""
    data = agora.strftime("%d/%m/%y")                       # a mesma data usada no Telegram
    grupos = alertas.separar(epic.missoes(mundo))
    imagens, _ = alertas.montar(grupos, data)
    resumo = imagens.pop()                                  # no carrossel o resumo vem logo depois da capa
    # ordem definida pelo dono: capa, resumo, V-Bucks (se houver), sobreviventes, herois, materiais e as 160
    extra = alertas.extra_160(mundo, data)
    final = [extra[0]] if extra else []
    meio = [j for item in imagens for j in (item if isinstance(item, list) else [item])]
    paginas = [capa(data), resumo] + meio[:8 - len(final)] + final      # o carrossel vai ate 10: as 160 ficam
    return paginas, legenda(grupos, data)


def salvar(paginas, texto, pasta, agora):
    pasta = os.path.join(pasta, agora.strftime("%Y-%m-%d"))
    os.makedirs(pasta, exist_ok=True)
    for antiga in os.listdir(pasta):
        if antiga.endswith(".jpg"):
            os.remove(os.path.join(pasta, antiga))
    for n, jpg in enumerate(paginas, 1):
        with open(os.path.join(pasta, f"{n:02d}.jpg"), "wb") as f:
            f.write(jpg)
        print(f"{n:02d}.jpg", Image.open(io.BytesIO(jpg)).size)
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
    telegram("sendMessage", {"chat_id": dono, "text": texto})
    if len(paginas) == 1:
        telegram("sendDocument", {"chat_id": dono}, [("document", nomes[0], paginas[0])])
    else:
        midia = [{"type": "document", "media": f"attach://f{i}"} for i in range(len(paginas))]
        telegram("sendMediaGroup", {"chat_id": dono, "media": json.dumps(midia)},
                 [(f"f{i}", nomes[i], jpg) for i, jpg in enumerate(paginas)])


def main():
    no_telegram = "--telegram" in sys.argv
    mundo = epic.baixar_mundo()
    ate = epic.validade(mundo)
    agora = datetime.now(timezone.utc)
    if not ate or datetime.fromisoformat(ate.replace("Z", "+00:00")) <= agora:
        print("Os alertas novos ainda não saíram. Tente daqui a alguns minutos.")
        sys.exit(0 if no_telegram else 1)
    if no_telegram and "--de-novo" not in sys.argv and os.path.exists(ESTADO) and open(ESTADO).read().strip() == ate:
        print("as artes de hoje já foram enviadas"); return
    paginas, texto = gerar(mundo, agora)
    if not no_telegram:
        salvar(paginas, texto, sys.argv[1] if len(sys.argv) > 1 else DESTINO, agora)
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
