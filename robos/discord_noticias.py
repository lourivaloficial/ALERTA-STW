"""Repassa ao Telegram os anuncios oficiais do Fortnite que caem no canal #noticias do Discord do dono
(canal que "segue" os anuncios da Epic). Texto traduzido, com as imagens e o video anexados na mensagem.
Mensagem ENCAMINHADA para o canal e teste: vai so no privado do dono.

Teste sem enviar:  python robos/discord_noticias.py teste mensagem.json
"""
import html, json, os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone
import assuntos
import fortnews
import noticias

TOKEN = os.environ.get("DISCORD_TOKEN", "")
CANAL_ALERTAS = os.environ.get("DISCORD_CHANNEL_ID", "")    # so serve para achar o servidor
NOME_CANAL = "noticias"
ESTADO = "estado/discord_estado.json"
UA = {"User-Agent": "DiscordBot (alertas-stw, 1.0)"}
BRT = timezone(timedelta(hours=-3))
LIMITE_MB = 49            # o bot do Telegram aceita ate 50 MB
MAX_POR_VEZ = 5


def api(caminho):
    req = urllib.request.Request("https://discord.com/api/v10/" + caminho,
                                 headers={**UA, "Authorization": "Bot " + TOKEN})
    return json.loads(fortnews.abrir(req, 30).decode())


def achar_canal():
    servidor = api(f"channels/{CANAL_ALERTAS}")["guild_id"]
    for c in api(f"guilds/{servidor}/channels"):
        if c.get("name") == NOME_CANAL and c.get("type") in (0, 5):
            return c["id"]
    raise RuntimeError(f"canal #{NOME_CANAL} nao encontrado no servidor")


def limpar(texto):
    """Tira as marcacoes do Discord (emojis do servidor, mencoes, links) e converte os horarios."""
    def hora(m):
        d = datetime.fromtimestamp(int(m[1]), BRT)
        return f"{d:%d/%m} às {d:%Hh%M}".replace("h00", "h") + " (horário de Brasília)"
    t = re.sub(r"<t:(\d+)(?::\w)?>", hora, texto or "")
    t = re.sub(r"<a?:\w+:\d+>|<[@#][!&]?\d+>|@everyone|@here", "", t)
    t = re.sub(r"\[([^\]]+)\]\(<?https?://[^)]+\)", r"\1", t)
    t = re.sub(r"<?https?://\S+>?", "", t)
    t = re.sub(r"\*\*|__|~~|\|\||`", "", t)
    t = re.sub(r"(?m)^\s*(#{1,3}|-#|>)\s+", "", t)
    t = re.sub(r"(?m)^\s*[-*]\s+", "• ", t)
    linhas = [" ".join(l.split()) for l in t.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(linhas)).strip()


def traduzir_linhas(texto):
    """Traduz linha por linha para manter o formato. Devolve (texto, deu_certo)."""
    saida, certo = [], True
    for l in texto.split("\n"):
        marca = "• " if l.startswith("• ") else ""
        t, ok = fortnews.traduzir(l[len(marca):]) if l else ("", True)
        certo = certo and ok
        saida.append(marca + t)
    return re.sub(r"\b([Nn]|[Dd]|[Aa]?)o Ilha\b", r"\1a Ilha", "\n".join(saida)), certo


# o texto ja pede apoio ao lorivas? entao o rodape nao entra de novo
PEDE_APOIO = re.compile(r"(c[óo]digo|apoi\w*|criador)[^\n]{0,60}?\blorivas\b"
                        r"|\blorivas\b[^\n]{0,40}?(c[óo]digo|na loja|apoi)|\bme apoi", re.I)


def legenda(texto, codigo=True):
    rodape = "" if not codigo or PEDE_APOIO.search(texto) else "\n\n💜 Use o código <b>lorivas</b> ao comprar. Vai ajudar muito!"
    linhas = texto.split("\n")
    while len(linhas) > 1 and len("\n".join(linhas)) > 880:
        linhas.pop()
    titulo, resto = linhas[0].lstrip("🚨 ")[:200], "\n".join(linhas[1:]).strip()
    corpo = f"🚨 <b>{html.escape(titulo)}</b>" + (f"\n\n{html.escape(resto)}" if resto else "")
    return corpo + rodape


def midias(msg):
    """(url_do_video ou None, [urls das imagens]) a partir dos anexos e dos cartoes da mensagem."""
    video, imagens = None, []
    for a in msg.get("attachments", []):
        tipo = a.get("content_type") or ""
        if tipo.startswith("video/") and a.get("size", 0) <= LIMITE_MB * 1024 * 1024:
            video = video or a["url"]
        elif tipo.startswith("image/"):
            imagens.append(a["url"])
    if not imagens and not video:
        for e in msg.get("embeds", []):
            u = (e.get("image") or e.get("thumbnail") or {}).get("url")
            if u:
                imagens.append(u)
    return video, imagens[:10]


def texto_da_mensagem(msg):
    if msg.get("content"):
        return limpar(msg["content"])
    partes = [p for e in msg.get("embeds", []) for p in (e.get("title"), e.get("description")) if p]
    return limpar("\n".join(partes))


def dono():
    """Id do dono do grupo, para os testes irem so no privado dele."""
    url = (f"https://api.telegram.org/bot{fortnews.TELEGRAM_TOKEN}/getChatAdministrators"
           f"?chat_id={fortnews.TELEGRAM_CHAT_ID}")
    admins = json.loads(fortnews.abrir(urllib.request.Request(url), 30).decode())["result"]
    return next(a["user"]["id"] for a in admins if a["status"] == "creator")


def para_o_drive(texto_final, jpgs=(), mp4=None):
    """Copia do anuncio para o Drive (fonte oficial da Epic); nunca atrapalha o Telegram."""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
        import entrega
        titulo = entrega.limpo(texto_final).split("\n")[0][:90] or "Anúncio do Fortnite"
        entrega.noticia(titulo, texto_final, "Anúncio oficial da Epic (Discord)", True, list(jpgs),
                        video=bool(mp4), extras=[("01.mp4", mp4)] if mp4 else [])
    except Exception as e:
        print("ATENCAO: anuncio nao foi para o Drive:", repr(e))


def enviar(video, imagens, texto_final):
    if video:
        req = urllib.request.Request(video, headers=UA)
        mp4 = fortnews.abrir(req, 120)
        fortnews.enviar_mp4(mp4, texto_final)
        para_o_drive(texto_final, mp4=mp4)
        return
    jpgs = []
    for u in imagens:
        im = fortnews.baixar(u)
        if im is not None:
            jpgs.append(fortnews.foto_limpa(im, None))
    if not jpgs:                     # anuncio sem arte: nenhum post sai so com texto
        noticias.enviar_aviso(None, texto_final)
        return
    fortnews.enviar(jpgs, texto_final)
    para_o_drive(texto_final, jpgs)


def ler(caminho):
    try:
        return json.load(open(caminho))
    except Exception:
        return {}


def gravar(estado):
    json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)


def main():
    if not TOKEN or not CANAL_ALERTAS:
        print("sem as chaves do Discord")
        return
    estado = ler(ESTADO)
    if not estado:                       # primeira vez: marca onde esta e nao envia o que ja passou
        canal = achar_canal()
        ultimas = api(f"channels/{canal}/messages?limit=1")
        gravar({"canal": canal, "ultimo": ultimas[0]["id"] if ultimas else "0"})
        print("canal encontrado; a partir de agora os anuncios novos serao enviados")
        return
    msgs = api(f"channels/{estado['canal']}/messages?limit=20&after={estado['ultimo']}")
    for msg in sorted(msgs, key=lambda m: int(m["id"]))[:MAX_POR_VEZ]:
        # encaminhada a mao = teste, vai so no privado (a nao ser que o estado peca "grupo": id da mensagem)
        encaminhada = bool(msg.get("message_snapshots"))
        teste = encaminhada and msg["id"] != estado.get("grupo")
        if encaminhada:                  # o conteudo de uma encaminhada fica dentro dela
            msg = {**msg["message_snapshots"][0]["message"], "id": msg["id"], "timestamp": msg["timestamp"]}
        original = texto_da_mensagem(msg)
        video, imagens = midias(msg)
        titulo = original.split("\n")[0]
        if not original and not video and not imagens:
            print("mensagem vazia (confira a permissao Message Content Intent do bot):", msg["id"])
        elif not teste and assuntos.ja_saiu(titulo, video=bool(video)):
            print("esse assunto ja saiu:", msg["id"])
        else:
            texto, ok = traduzir_linhas(original or "Novidade no Fortnite")
            if not ok:
                falhas = estado.setdefault("tentativas", {})
                falhas[msg["id"]] = falhas.get(msg["id"], 0) + 1
                if falhas[msg["id"]] < 3:
                    gravar(estado)
                    print("sem traducao, tento na proxima vez:", msg["id"])
                    return
            grupo = fortnews.TELEGRAM_CHAT_ID
            if teste:
                fortnews.TELEGRAM_CHAT_ID = noticias.TELEGRAM_CHAT_ID = dono()
            try:
                enviar(video, imagens, legenda(texto))    # se falhar, o estado nao anda e tenta de novo
            finally:
                fortnews.TELEGRAM_CHAT_ID = noticias.TELEGRAM_CHAT_ID = grupo
            if not teste and fortnews.marca.NOTICIA_DIRETA:     # sem post direto nao anota o assunto
                assuntos.anotar(estado, titulo, video=bool(video))
            print("anuncio enviado:", msg["id"])
        estado["ultimo"] = msg["id"]
        estado.pop("tentativas", None)
        gravar(estado)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "teste":
        sys.stdout.reconfigure(encoding="utf-8")
        m = json.load(open(sys.argv[2], encoding="utf-8"))
        print(midias(m), assuntos.palavras(texto_da_mensagem(m)))
        print(legenda(traduzir_linhas(texto_da_mensagem(m))[0]))
    else:
        main()
