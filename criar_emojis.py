"""Cria o pacote de emojis do Lorivas com as imagens de emojis/ e salva os codigos em emojis/ids.json.
Roda uma vez pelo workflow "Criar emojis". O dono do pacote e o criador do grupo."""
import json, os, urllib.error, urllib.request, uuid

TOKEN = os.environ["TELEGRAM_TOKEN"]
GRUPO = os.environ["TELEGRAM_CHAT_ID"]
AQUI = os.path.dirname(os.path.abspath(__file__))
PASTA = os.path.join(AQUI, "emojis")


def api(metodo, campos, arquivos=()):
    b = uuid.uuid4().hex
    corpo = b""
    for k, v in campos.items():
        corpo += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for nome, dados in arquivos:
        corpo += (f'--{b}\r\nContent-Disposition: form-data; name="{nome}"; filename="{nome}.png"\r\n'
                  f'Content-Type: image/png\r\n\r\n').encode() + dados + b"\r\n"
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/{metodo}", data=corpo + f"--{b}--\r\n".encode(),
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=120).read())["result"]
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Telegram recusou {metodo} (erro {e.code}): {e.read().decode(errors='replace')[:300]}")


def main():
    nomes = sorted((f for f in os.listdir(PASTA) if f.endswith(".png")), key=lambda f: int(f.split("_")[0]))
    dono = next(a["user"]["id"] for a in api("getChatAdministrators", {"chat_id": GRUPO}) if a["status"] == "creator")
    pacote = "lorivas_stw_by_" + api("getMe", {"v": 1})["username"]      # pedido sem campo nenhum e recusado
    figuras = [{"sticker": f"attach://e{i}", "format": "static", "emoji_list": ["⭐"]} for i in range(len(nomes))]
    arquivos = [(f"e{i}", open(os.path.join(PASTA, f), "rb").read()) for i, f in enumerate(nomes)]
    api("createNewStickerSet", {"user_id": dono, "name": pacote, "title": "Lorivas Fortnite BR",
                                "sticker_type": "custom_emoji", "stickers": json.dumps(figuras)}, arquivos)
    feitos = api("getStickerSet", {"name": pacote})["stickers"]
    ids = {f[:-4].split("_", 1)[1]: s["custom_emoji_id"] for f, s in zip(nomes, feitos)}
    with open(os.path.join(PASTA, "ids.json"), "w", encoding="utf-8") as f:
        json.dump(ids, f, indent=1)
    print(f"pacote criado: https://t.me/addemoji/{pacote}")
    print(ids)


if __name__ == "__main__":
    main()
