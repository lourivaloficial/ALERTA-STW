"""Roda no PC do dono (tarefa agendada): baixa os videos oficiais do YouTube e manda ao grupo.

O YouTube bloqueia o download no GitHub, mas nao na internet de casa. Com o PC desligado, o robo do
GitHub (fortnews.py) manda o link depois de alguns minutos. Usa uma copia propria do repositorio e grava
so estado/pc_estado.json.

O token do bot fica FORA do repositorio, em <pasta do usuario>/.lorivas/telegram.txt
  linha 1: token    linha 2 (opcional): id do grupo
Teste sem enviar:  python robos/videos_pc.py teste
"""
import json, os, re, subprocess, sys, urllib.request
from datetime import datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(os.path.expanduser("~"), ".lorivas")
ESTADO_PC = "estado/pc_estado.json"
GRUPO = "Lorivas Fortnite BR"

if os.name == "nt":                    # sem janelas pretas piscando
    _abrir = subprocess.Popen.__init__

    def _sem_janela(self, *a, **k):
        k["creationflags"] = k.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
        _abrir(self, *a, **k)
    subprocess.Popen.__init__ = _sem_janela


def git(*args):
    return subprocess.run(["git", "-C", RAIZ, *args], capture_output=True, text=True, timeout=120)


def ler(caminho):
    try:
        return json.load(open(caminho, encoding="utf-8"))
    except Exception:
        return {}


def chaves():
    """(token, id do grupo) do arquivo local. O token nunca e mostrado."""
    with open(os.path.join(PASTA, "telegram.txt"), encoding="utf-8-sig") as f:
        linhas = [l.strip() for l in f if l.strip()]
    if not linhas or not re.fullmatch(r"\d{6,}:[A-Za-z0-9_-]{30,}", linhas[0]):
        raise SystemExit("o arquivo telegram.txt nao tem um token de bot valido na primeira linha")
    if len(linhas) > 1:
        return linhas[0], linhas[1]
    with urllib.request.urlopen(f"https://api.telegram.org/bot{linhas[0]}/getUpdates", timeout=30) as r:
        for u in json.load(r)["result"]:
            chat = (u.get("message") or u.get("my_chat_member") or {}).get("chat", {})
            if chat.get("title") == GRUPO:
                with open(os.path.join(PASTA, "telegram.txt"), "w", encoding="utf-8") as f:
                    f.write(f"{linhas[0]}\n{chat['id']}\n")
                return linhas[0], str(chat["id"])
    raise SystemExit(f"grupo nao encontrado: mande uma mensagem no grupo '{GRUPO}' e rode de novo")


def main(teste):
    os.chdir(RAIZ)
    if not teste:
        git("pull", "--rebase", "--autostash", "-q")
        os.environ["TELEGRAM_TOKEN"], os.environ["TELEGRAM_CHAT_ID"] = chaves()
    os.environ.pop("YOUTUBE_COOKIES", None)
    sys.path.insert(0, os.path.join(RAIZ, "robos"))
    import fortnews                      # le o token das variaveis acima
    fortnews.NO_PC = True
    fortnews.ESTADO = ESTADO_PC
    estado = ler(ESTADO_PC)
    ja = estado.get("videos", [])
    estado["videos"] = ja + [u for u in ler("estado/fortnews_estado.json").get("videos", []) if u not in ja]
    if teste:
        fortnews.postar_video = lambda url, *a: print("enviaria o video:", url) or False
        fortnews.ESTADO = os.devnull
    antes = json.dumps(ler(ESTADO_PC).get("assuntos", []))
    fortnews.videos_oficiais(estado)
    if teste:
        print("teste concluido em", datetime.now().strftime("%H:%M"))
        return
    if json.dumps(estado.get("assuntos", [])) != antes:          # so grava quando enviou algo
        json.dump(estado, open(ESTADO_PC, "w"), ensure_ascii=False)
        git("add", ESTADO_PC)
        git("commit", "-m", "videos enviados pelo PC")
        git("pull", "--rebase", "--autostash", "-q")
        r = git("push", "-q")
        print("estado enviado" if r.returncode == 0 else "nao consegui enviar o estado: " + r.stderr[:200])
    else:
        git("checkout", "-q", "--", ESTADO_PC)


if __name__ == "__main__":
    teste = sys.argv[1:] == ["teste"]
    if not teste:                        # a tarefa agendada nao tem tela: grava num arquivo
        os.makedirs(PASTA, exist_ok=True)
        log = os.path.join(PASTA, "videos.log")
        if os.path.exists(log) and os.path.getsize(log) > 500_000:
            os.remove(log)
        sys.stdout = sys.stderr = open(log, "a", encoding="utf-8", buffering=1)
        print("---", datetime.now().strftime("%d/%m %H:%M"))
    main(teste)
