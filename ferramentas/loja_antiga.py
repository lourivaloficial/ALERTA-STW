"""Reposta no grupo uma loja guardada (para comparar o visual): python ferramentas/loja_antiga.py
Teste sem enviar: python ferramentas/loja_antiga.py teste <pasta>
Nao muda a data do estado: a loja normal segue igual e apaga estas mensagens na proxima rodada.
"""
import gzip, json, os, sys

sys.path.insert(0, "robos")
import loja, loja_nova

guardada = json.load(gzip.open("estado/loja_dia15.json.gz", "rt", encoding="utf-8"))
loja_nova.fundos_da_epic = lambda: guardada["fundos"]          # os fundos daquele dia
pronto = loja_nova.montar(guardada["loja"])

if sys.argv[1:2] == ["teste"]:
    os.makedirs(sys.argv[2], exist_ok=True)
    for n, (nm, jpg) in enumerate(pronto["banners"], 2):
        open(os.path.join(sys.argv[2], f"{n:02d}.jpg"), "wb").write(jpg)
    sys.exit()

ids = []
loja.enviar_loja_nova(pronto, ids)
if ids:
    ids.append(loja.enviar_texto("🛠️ Teste do visual novo com a loja de DEZ 15. Os preços não valem mais."))
data, antigos = loja.ler_estado_loja()
open(loja.ESTADO, "w").write(json.dumps({"date": data, "ids": antigos + ids}))
print("repostada:", len(ids), "mensagens")
