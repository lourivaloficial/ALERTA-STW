"""Trava dos avisos no privado do dono: o mesmo aviso sai UMA vez por dia (regra de 26/12).

"Mesmo aviso" = mesmo texto, ignorando os numeros (minutos, contagens). Se algo mudar no texto, avisa de novo.
A memoria fica em estado/avisos/<robo>.json (um arquivo por robo, para nao dar conflito) e e gravada no GitHub
pelo passo ferramentas/gravar_avisos.sh no fim de cada workflow. Fora do GitHub (teste no PC) nao grava nada.
"""
import json, os, re
from datetime import datetime, timedelta, timezone


def _arquivo():
    nome = f"{os.environ.get('GITHUB_WORKFLOW', 'local')}-{os.environ.get('GITHUB_JOB', '')}"
    return os.path.join("estado", "avisos", re.sub(r"[^a-z0-9]+", "-", nome.lower()).strip("-") + ".json")


def _hoje():
    return f"{datetime.now(timezone.utc) - timedelta(hours=3):%Y-%m-%d}"


def _chave(texto, chave):
    return chave or re.sub(r"\d+", "#", texto)


def _lidos():
    try:
        e = json.load(open(_arquivo(), encoding="utf-8"))
        return e["avisos"] if e["dia"] == _hoje() else []
    except (OSError, ValueError, KeyError):
        return []


def ja_foi(texto, chave=None):
    return _chave(texto, chave) in _lidos()


def houve(prefixo):
    """Algum aviso de hoje com essa chave? (para mandar o aviso de encerramento so quando houve problema)"""
    return any(c.startswith(prefixo) for c in _lidos())


def anotar(texto, chave=None):
    """Chamar so depois que o Telegram aceitou o aviso."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    try:
        lidos = _lidos() + [_chave(texto, chave)]
        os.makedirs(os.path.dirname(_arquivo()), exist_ok=True)
        json.dump({"dia": _hoje(), "avisos": lidos}, open(_arquivo(), "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as e:
        print("nao anotei o aviso:", repr(e))
