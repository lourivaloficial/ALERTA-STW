"""Publicacao pelo privado: o dono manda algo ao bot e ele pergunta o que fazer:
Anti copy (texto novo, redator.escrever; so com imagem ou video) ou Auto correcao (o texto dele arrumado,
redator.corrigir; vale so texto). Depois vem a previa com Publicar e Descartar, e so o que ele tocar em Publicar
vai para o grupo. So obedece ao dono (criador do grupo). Fica escutando no privado.yml, para responder na hora.
"""
import json, os, re, time, urllib.request
from datetime import datetime
import assuntos
import discord_noticias as discord
import fortnews
import insta_post
import marca
import noticias
import redator
import tarja

ESTADO = "estado/privado_estado.json"
MEMBROS = "estado/alertas_membros.json"     # mensagens de membros na sala Alertas (o robo dos alertas apaga na limpeza)
TIPOS = ["message", "callback_query"]
EXTENSAO = 120      # segundos que ele continua escutando depois de cada mensagem ou toque do dono
LIMITE = 540        # teto da rodada (o workflow tem 10 min)


def botoes(extra=""):
    return {"inline_keyboard": [[{"text": "✅ Publicar", "callback_data": "publicar" + extra},
                                 {"text": "❌ Descartar", "callback_data": "descartar"}]]}


SALAS = [("loja", "🛒 Loja e Última Chance"), ("alertas", "🚨 Alertas STW"), ("noticias", "📰 Notícias"),
         ("venda", "💰 Venda de V-Bucks"), ("papo", "💬 Bate-papo")]


def botoes_salas(extra=""):
    """Depois de tocar em Publicar: em qual sala do grupo vai? (extra = ":primeiro-ultimo" no caso de album)."""
    linhas = [[{"text": nome, "callback_data": f"sala_{chave}{extra}"}] for chave, nome in SALAS]
    linhas.append([{"text": "❌ Descartar", "callback_data": "descartar"}])
    return {"inline_keyboard": linhas}


AJUDA = ("⚠️ Não publiquei nada: mande um texto, uma imagem ou um vídeo (imagem como foto, não como arquivo). "
         "Eu pergunto o que fazer e você vê a prévia antes de publicar.")


def tg(metodo, **campos):
    req = urllib.request.Request(f"https://api.telegram.org/bot{fortnews.TELEGRAM_TOKEN}/{metodo}",
                                 data=json.dumps(campos).encode(), headers={"Content-Type": "application/json"})
    return json.loads(fortnews.abrir(req, 60, tentativas=2).decode())["result"]


def tentar(metodo, **campos):
    """Para o que pode falhar sem problema (ex.: responder um toque antigo num botao)."""
    try:
        tg(metodo, **campos)
    except Exception as e:
        print(metodo, "falhou:", e)


def arrumar(texto):
    """Separa o titulo (primeira frase) do resto, se veio tudo numa linha so."""
    t = (texto or "").strip()
    if "\n" not in t:
        t = re.sub(r"(?<=[.!?:])\s+", "\n", t, count=1)
    linhas = t.split("\n")
    linhas[0] = linhas[0].rstrip(" :.")
    if len(linhas) > 1:
        linhas[1] = linhas[1][:1].upper() + linhas[1][1:]
    return "\n".join(linhas)


def baixar_foto(ident):
    caminho = tg("getFile", file_id=ident)["file_path"]
    url = f"https://api.telegram.org/file/bot{fortnews.TELEGRAM_TOKEN}/{caminho}"
    return fortnews.abrir(urllib.request.Request(url), 60, tentativas=2)


def enviar_arquivos(metodo, campos, arquivos):
    """Envio com imagens junto (as com tarja). arquivos: lista de (nome, jpg)."""
    corpo, tipo = noticias.multipart(campos, arquivos)
    req = urllib.request.Request(f"https://api.telegram.org/bot{fortnews.TELEGRAM_TOKEN}/{metodo}", data=corpo,
                                 headers={"Content-Type": tipo})
    return json.loads(fortnews.abrir(req, 120, tentativas=2).decode())["result"]


def menu(msgs, dono):
    """Guarda o que chegou (uma mensagem, ou todas as fotos e videos de um album) e pergunta o que fazer."""
    midias = [("photo", m["photo"][-1]["file_id"]) if m.get("photo") else ("video", m["video"]["file_id"])
              for m in msgs if m.get("photo") or m.get("video")]
    frase = next((m.get("caption") or m.get("text") for m in msgs if m.get("caption") or m.get("text")), "")
    if (not midias and (not frase or frase.startswith("/"))) or any(m.get("document") and not m.get("video")
                                                                    for m in msgs):
        tg("sendMessage", chat_id=dono, text=AJUDA)
        return
    opcoes, aviso = [], []
    if midias:
        opcoes.append([{"text": "🔁 Anti copy (texto novo)", "callback_data": "anti"}])
    else:
        aviso.append("Sem imagem ou vídeo o Anti copy não aparece.")
    if frase:
        opcoes.append([{"text": "✍️ Auto correção", "callback_data": "corrigir"}])
    else:
        aviso.append("Sem texto a Auto correção não aparece.")
    opcoes.append([{"text": "❌ Descartar", "callback_data": "descartar"}])
    ident = tg("sendMessage", chat_id=dono, text=" ".join(["O que eu faço com isso?"] + aviso),
               reply_to_message_id=msgs[0]["message_id"], reply_markup={"inline_keyboard": opcoes})["message_id"]
    estado = discord.ler(ESTADO)
    pendentes = estado.get("pendentes", {})
    pendentes[str(ident)] = {"frase": frase, "midias": midias}
    estado["pendentes"] = dict(list(pendentes.items())[-10:])
    json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)


def previa(pedido, modo, dono):
    """pedido: o que o menu guardou; modo: "anti" ou "corrigir"."""
    midias, frase = pedido["midias"], pedido["frase"]
    tg("sendMessage", chat_id=dono, text="⏳ Estou preparando a prévia, aguarde.")
    fotos = [arquivo for tipo, arquivo in midias if tipo == "photo"]
    if modo == "anti":
        if not redator.CHAVE:
            tg("sendMessage", chat_id=dono, text="Não consigo escrever o anúncio: falta guardar a chave "
                                                  "GEMINI_KEY nos Secrets do GitHub.")
            return
        if not frase and not fotos:
            tg("sendMessage", chat_id=dono, text="Vídeo sem texto eu não consigo ler. Escreva uma frase embaixo.")
            return
        frase, era_print = redator.escrever(frase, [baixar_foto(f) for f in fotos[:3]])
        if era_print:
            tg("sendMessage", chat_id=dono, text="⚠️ Essa imagem parece um print de tela e apareceria assim "
                                                  "no grupo. O melhor é encaminhar o post ou mandar só a arte.")
    else:
        try:
            frase = redator.corrigir(frase)
        except Exception as e:                     # o texto dele segue como veio
            print("correcao falhou:", e)
            tg("sendMessage", chat_id=dono, text="⚠️ Não consegui corrigir agora: a prévia está com o seu texto.")
    texto = arrumar(frase)
    if len(texto) > 880 or len(texto.split("\n")[0]) > 200:
        tg("sendMessage", chat_id=dono, text="Texto grande demais. Mande de novo mais curto.")
        return
    if not midias:
        campos = {"text": discord.legenda(texto, modo != "corrigir"), "parse_mode": "HTML"}
        tg("sendMessage", chat_id=dono, reply_markup=botoes(), **marca.nos_campos(campos, {"🚨": "noticias"}))
        return
    legenda = {"caption": discord.legenda(texto, modo != "corrigir"), "parse_mode": "HTML"}
    legenda = marca.nos_campos(legenda, {"🚨": "noticias"})
    estilo = discord.ler(ESTADO).get("publicados", 0)       # os tres estilos de tarja se revezam
    prontas = {n: tarja.fazer(baixar_foto(arquivo), estilo)     # video vai como veio
               for n, (tipo, arquivo) in enumerate(midias) if tipo == "photo"}
    if len(midias) == 1:
        tipo, arquivo = midias[0]
        if tipo == "photo":
            enviar_arquivos("sendPhoto", {"chat_id": dono, "reply_markup": json.dumps(botoes()), **legenda},
                            [("photo", prontas[0])])
        else:
            tg("sendVideo", chat_id=dono, reply_markup=botoes(), video=arquivo, **legenda)
        return
    album = [{"type": tipo, "media": f"attach://f{n}" if n in prontas else arquivo}
             for n, (tipo, arquivo) in enumerate(midias)]
    album[0].update(legenda)
    ids = [m["message_id"] for m in enviar_arquivos("sendMediaGroup", {"chat_id": dono, "media": json.dumps(album)},
                                                     [(f"f{n}", jpg) for n, jpg in prontas.items()])]
    tg("sendMessage", chat_id=dono, text="Essa é a prévia. Publicar no grupo?",      # album nao aceita botoes
       reply_to_message_id=ids[0], reply_markup=botoes(f":{ids[0]}-{ids[-1]}"))


def para_o_drive(dono, ids, legenda, sala):
    """Copia do que foi publicado (com a tarja) no Drive, em Lorivas/Posts do Privado; nunca atrapalha o grupo."""
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ferramentas"))
    import entrega
    arquivos = []
    for n, i in enumerate(ids[:10], 1):
        m = tg("forwardMessage", chat_id=dono, from_chat_id=dono, message_id=i, disable_notification=True)
        tentar("deleteMessage", chat_id=dono, message_id=m["message_id"])
        if m.get("photo"):
            arquivos.append((f"{n:02d}.jpg", baixar_foto(m["photo"][-1]["file_id"])))
        elif m.get("video"):
            arquivos.append((f"{n:02d}.mp4", baixar_foto(m["video"]["file_id"])))
    agora = datetime.now(discord.BRT)
    titulo = entrega.slug(entrega.limpo(legenda).split("\n")[0]) or "post"
    entrega.guardar(("Lorivas", "Posts do Privado", f"{agora:%d-%m-%Y}", f"{agora:%Hh%M} - {titulo}"), arquivos,
                    f"Sala: {sala}\n\n" + entrega.limpo(legenda))


def para_o_instagram(dono, ids, legenda):
    """Manda ao dono, como arquivo, a imagem original com a logo e a legenda para copiar."""
    titulo, texto = insta_post.partes(legenda)
    if insta_post.VENDA.search(legenda):
        tg("sendMessage", chat_id=dono, text="Não fiz a arte do Instagram: o texto fala de venda.")
        return
    fotos = []
    for i in ids[:10]:                             # o encaminhamento devolve o arquivo; apago em seguida
        m = tg("forwardMessage", chat_id=dono, from_chat_id=dono, message_id=i, disable_notification=True)
        tentar("deleteMessage", chat_id=dono, message_id=m["message_id"])
        if m.get("photo"):
            fotos.append(m["photo"][-1]["file_id"])
    if not fotos:
        return
    for n, ident in enumerate(fotos, 1):
        jpg = insta_post.arte(tarja.tirar(baixar_foto(ident)))
        corpo, tipo = noticias.multipart({"chat_id": dono}, [("document", jpg)])
        url = f"https://api.telegram.org/bot{fortnews.TELEGRAM_TOKEN}/sendDocument"
        fortnews.abrir(urllib.request.Request(url, data=corpo, headers={"Content-Type": tipo}), 120, tentativas=2)
    tg("sendMessage", chat_id=dono, text="📸 Instagram e Threads. Legenda para copiar:")
    tg("sendMessage", chat_id=dono, text=insta_post.legenda(titulo, texto))


def toque(cb, dono, feitos):
    msg = cb.get("message") or {}
    ident = msg.get("message_id")
    tentar("answerCallbackQuery", callback_query_id=cb["id"])
    if not ident or ident in feitos or not msg.get("reply_markup"):
        return
    acao, _, album = cb.get("data", "").partition(":")
    if acao == "publicar":                         # primeiro pergunta a sala; so publica no proximo toque
        tentar("editMessageReplyMarkup", chat_id=dono, message_id=ident,
               reply_markup=botoes_salas(":" + album if album else ""))
        return
    feitos.add(ident)
    if acao in ("anti", "corrigir"):
        estado = discord.ler(ESTADO)
        pedido = estado.get("pendentes", {}).pop(str(ident), None)
        json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)
        tentar("editMessageReplyMarkup", chat_id=dono, message_id=ident)
        if pedido:
            previa(pedido, acao, dono)
        else:
            tentar("sendMessage", chat_id=dono, text="Esse pedido já passou. Mande de novo, por favor.")
        return
    if acao.startswith("sala_"):
        sala = acao[5:]
        nome_sala = dict(SALAS).get(sala, sala)
        sala_id = marca.fio(sala, fortnews.TELEGRAM_CHAT_ID)       # {} = Geral / Bate-papo (sem numero de sala)
        tentar("sendMessage", chat_id=dono, text=f"⏳ Publicando em {nome_sala}, aguarde.")
        if album:
            primeiro, ultimo = map(int, album.split("-"))
            tg("copyMessages", chat_id=fortnews.TELEGRAM_CHAT_ID, from_chat_id=dono,
               message_ids=list(range(primeiro, ultimo + 1)), **sala_id)
            post = msg.get("reply_to_message") or {}
            ids = list(range(primeiro, ultimo + 1))
        else:
            tg("copyMessage", chat_id=fortnews.TELEGRAM_CHAT_ID, from_chat_id=dono, message_id=ident, **sala_id)
            post = msg
            ids = [ident]
        estado = discord.ler(ESTADO)       # anota o assunto para os outros robos nao repetirem
        texto = post.get("caption") or post.get("text") or ""
        titulo = texto.split("\n")[0]
        assuntos.anotar(estado, titulo, video=bool(post.get("video")))
        if post.get("photo"):
            estado["publicados"] = estado.get("publicados", 0) + 1
        json.dump(estado, open(ESTADO, "w"), ensure_ascii=False)
        aviso = f"✅ Publicado em {nome_sala} às {datetime.now(discord.BRT):%Hh%M}."
    else:
        aviso = "❌ Descartado. Nada foi para o grupo."
    tentar("editMessageReplyMarkup", chat_id=dono, message_id=ident)
    tentar("sendMessage", chat_id=dono, text=aviso, reply_to_message_id=ident)
    if acao.startswith("sala_"):
        try:
            para_o_drive(dono, ids, post.get("caption") or post.get("text") or "", nome_sala)
        except Exception as e:
            print("ATENCAO: post do privado nao foi para o Drive:", repr(e))
        try:
            para_o_instagram(dono, ids, post.get("caption", ""))
        except Exception as e:                     # o post no grupo ja saiu: so a arte falhou
            print("arte do instagram falhou:", e)
            tentar("sendMessage", chat_id=dono, text="Não consegui fazer a arte do Instagram deste post.")


def ler_novidades(espera):
    novas = tg("getUpdates", timeout=espera, allowed_updates=TIPOS)
    if any((u.get("message") or {}).get("media_group_id") for u in novas):
        time.sleep(3)                          # espera o resto do album chegar
        novas = tg("getUpdates", timeout=0, allowed_updates=TIPOS)
    return novas


def anotar_membros(novidades):
    """Anota o numero das mensagens de MEMBROS na sala Alertas do grupo (so dela), para a limpeza do lote seguinte.
    O bot e admin e recebe as mensagens do grupo por aqui; o numero e tudo que a limpeza precisa."""
    sala = marca.fio("alertas", fortnews.TELEGRAM_CHAT_ID).get("message_thread_id")
    if not sala:
        return
    achadas = []
    for u in novidades:
        m = u.get("message") or {}
        if str((m.get("chat") or {}).get("id")) == str(fortnews.TELEGRAM_CHAT_ID) and m.get("message_thread_id") == sala \
                and not (m.get("from") or {}).get("is_bot") and not m.get("forum_topic_created") \
                and not m.get("pinned_message"):
            achadas.append(m["message_id"])
    if not achadas:
        return
    try:
        ids = json.load(open(MEMBROS)).get("ids", [])
    except (OSError, ValueError):
        ids = []
    json.dump({"ids": sorted(set(ids + achadas))[-500:]}, open(MEMBROS, "w"))
    print(f"sala Alertas: {len(achadas)} mensagem(ns) de membros anotada(s) para a limpeza")


def atender(novidades, dono, feitos):
    anotar_membros(novidades)
    blocos = []                                # as partes de um album chegam como mensagens separadas
    for u in novidades:
        album = (u.get("message") or {}).get("media_group_id")
        if album and blocos and (blocos[-1][-1].get("message") or {}).get("media_group_id") == album:
            blocos[-1].append(u)
        else:
            blocos.append([u])
    for bloco in blocos:
        msg, cb = bloco[0].get("message"), bloco[0].get("callback_query")
        try:
            if cb and cb["from"]["id"] == dono:
                toque(cb, dono, feitos)
            elif msg and msg["chat"]["type"] == "private" and msg["from"]["id"] == dono:
                menu([u["message"] for u in bloco], dono)
        except Exception as e:                     # nao repete sozinho: o dono manda de novo
            print("falhou:", e)
            tentar("sendMessage", chat_id=dono, text="Não consegui fazer isso. Mande de novo, por favor.")
        tg("getUpdates", offset=bloco[-1]["update_id"] + 1, limit=1, timeout=0,     # marca como lido
           allowed_updates=TIPOS)


def main():
    if not fortnews.TELEGRAM_TOKEN:
        print("sem a chave do Telegram")
        return
    escutar = int(os.environ.get("ESCUTAR") or 0)
    if not 7 <= datetime.now(discord.BRT).hour < 24:
        escutar = 0                            # de madrugada so olha uma vez
    inicio = time.time()
    fim = inicio + escutar
    dono, feitos = None, set()
    while True:
        try:
            novidades = ler_novidades(max(0, min(50, int(fim - time.time()))))
            if novidades:
                dono = dono or discord.dono()
                atender(novidades, dono, feitos)
                if escutar:                    # conversa em andamento (ex.: Anti copy, depois Publicar): fica ligado
                    fim = max(fim, min(time.time() + EXTENSAO, inicio + LIMITE))
        except Exception as e:
            print("falha ao escutar:", e)
            time.sleep(5)
        if time.time() >= fim:
            return


if __name__ == "__main__":
    main()
