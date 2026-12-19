"""Saude dos robos: avisa no privado do dono quando um robo agendado deixa de rodar (parada de verdade).

Olha a ultima execucao de cada workflow na API do GitHub (repositorio publico; usa o GITHUB_TOKEN do proprio
workflow so para nao esbarrar no limite). Avisa UMA vez por parada e fica quieto ate o robo voltar; sem spam.
Estado: estado/saude.json (so muda quando ha parada nova ou quando o robo volta)."""
import json, os, urllib.request
from datetime import datetime, timedelta, timezone

REPO = "lourivaloficial/ALERTA-STW"
ESTADO = "estado/saude.json"
# workflow -> (nome, minutos sem rodar que contam como parada)
VIGIADOS = {"coletor.yml": ("coletor de notícias", 50), "postador.yml": ("postador de notícias", 35),
            "noticias.yml": ("robô de notícias do jogo", 25)}
TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")


def chamar(url, corpo=None, cab=None):
    req = urllib.request.Request(url, data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"User-Agent": "alertas-stw-saude", "Accept": "application/vnd.github+json",
                                          **({"Content-Type": "application/json"} if corpo is not None else {}),
                                          **(cab or {})})
    return json.loads(urllib.request.urlopen(req, timeout=30).read().decode())


def ultima_execucao(arquivo):
    cab = {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]} if os.environ.get("GITHUB_TOKEN") else {}
    r = chamar(f"https://api.github.com/repos/{REPO}/actions/workflows/{arquivo}/runs?per_page=1", cab=cab)
    runs = r.get("workflow_runs") or []
    return datetime.fromisoformat(runs[0]["created_at"].replace("Z", "+00:00")) if runs else None


def avisar_dono(texto):
    if not (TOKEN and CHAT):
        print("sem chave do Telegram; aviso so no log:", texto); return
    api = f"https://api.telegram.org/bot{TOKEN}/"
    dono = next(a["user"]["id"] for a in chamar(api + "getChatAdministrators", {"chat_id": CHAT})["result"]
                if a["status"] == "creator")
    chamar(api + "sendMessage", {"chat_id": dono, "text": texto})


def main():
    try:
        estado = json.load(open(ESTADO, encoding="utf-8"))
    except (OSError, ValueError):
        estado = {}
    parados = estado.setdefault("parados", {})
    agora = datetime.now(timezone.utc)
    mudou = False
    for arquivo, (nome, limite) in VIGIADOS.items():
        try:
            ultima = ultima_execucao(arquivo)
        except Exception as e:
            print("nao consegui consultar", arquivo, repr(e)); continue
        minutos = (agora - ultima).total_seconds() / 60 if ultima else 9999
        if minutos > limite:
            if arquivo not in parados:
                avisar_dono(f"🚨 O {nome} ({arquivo}) não roda há {int(minutos)} min (o normal é no máximo {limite}). "
                            f"Confira o cron-job.org e a aba Actions do GitHub.")
                parados[arquivo] = agora.isoformat()
                mudou = True
        elif arquivo in parados:                      # voltou: zera, sem mensagem
            del parados[arquivo]
            mudou = True
        print(f"{arquivo}: ultima execucao ha {int(minutos)} min ({'PARADO' if minutos > limite else 'ok'})")
    if mudou:
        os.makedirs("estado", exist_ok=True)
        json.dump(estado, open(ESTADO, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
