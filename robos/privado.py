"""Publicacao pelo privado: o dono manda ao bot uma foto ou video com uma frase, o bot devolve a
previa com os botoes Publicar e Descartar, e so o que ele tocar em Publicar vai para o grupo.
So obedece ao dono (criador do grupo). Roda junto com o robo de noticias.
"""
import json, re, urllib.request
import assuntos
import discord_noticias as discord
import fortnews
import marca

BOTOES = {"inline_keyboard": [[{"text": "✅ Publicar", "callback_data": "publicar"},
                               {"text": "❌ Descartar", "callback_data": "descartar"}]]}
AJUDA = "Me mande uma foto ou um vídeo com uma frase embaixo. Eu devolvo a prévia e você decide se publica."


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


def previa(msg, dono):
    foto = msg.get("photo")
    video = msg.get("video")
    if not foto and not video:
        tg("sendMessage", chat_id=dono, text=AJUDA)
        return
    if not msg.get("caption"):
        if not msg.get("media_group_id"):          # as outras fotos de um album vem sem frase
            tg("sendMessage", chat_id=dono, text="Faltou a frase. Mande de novo com o texto embaixo.")
        return
    texto = arrumar(msg["caption"])
    if len(texto) > 880 or len(texto.split("\n")[0]) > 200:
        tg("sendMessage", chat_id=dono, text="Texto grande demais. Mande de novo mais curto.")
        return
    campos = {"chat_id": dono, "caption": discord.legenda(texto), "parse_mode": "HTML", "reply_markup": BOTOES}
    campos = marca.nos_campos(campos, {"🚨": "noticias"})
    if foto:
        tg("sendPhoto", photo=foto[-1]["file_id"], **campos)
    else:
        tg("sendVideo", video=video["file_id"], **campos)


def toque(cb, dono, feitos):
    msg = cb.get("message") or {}
    ident = msg.get("message_id")
    tentar("answerCallbackQuery", callback_query_id=cb["id"])
    if not ident or ident in feitos or not msg.get("reply_markup"):
        return
    feitos.add(ident)
    if cb.get("data") == "publicar":
        tg("copyMessage", chat_id=fortnews.TELEGRAM_CHAT_ID, from_chat_id=dono, message_id=ident)
        estado = discord.ler(discord.ESTADO)       # anota o assunto para os outros robos nao repetirem
        if estado:
            titulo = msg.get("caption", "").split("\n")[0]
            assuntos.anotar(estado, titulo, video=bool(msg.get("video")))
            discord.gravar(estado)
        aviso = "✅ Publicado no grupo."
    else:
        aviso = "❌ Descartado. Nada foi para o grupo."
    tentar("editMessageReplyMarkup", chat_id=dono, message_id=ident)
    tentar("sendMessage", chat_id=dono, text=aviso, reply_to_message_id=ident)


def main():
    if not fortnews.TELEGRAM_TOKEN:
        print("sem a chave do Telegram")
        return
    novidades = tg("getUpdates", timeout=0, allowed_updates=["message", "callback_query"])
    if not novidades:
        return
    dono = discord.dono()
    feitos = set()
    for u in novidades:
        msg, cb = u.get("message"), u.get("callback_query")
        try:
            if cb and cb["from"]["id"] == dono:
                toque(cb, dono, feitos)
            elif msg and msg["chat"]["type"] == "private" and msg["from"]["id"] == dono:
                previa(msg, dono)
        except Exception as e:                     # nao repete sozinho: o dono manda de novo
            print("falhou:", e)
            tentar("sendMessage", chat_id=dono, text="Não consegui fazer isso. Mande de novo, por favor.")
        tg("getUpdates", offset=u["update_id"] + 1, limit=1, timeout=0,     # marca como lido
           allowed_updates=["message", "callback_query"])
    print("privado:", len(novidades), "atualizacoes")


if __name__ == "__main__":
    main()
