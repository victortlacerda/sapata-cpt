"""Compara o cálculo manual com relatórios reais do GEO5 guardados em ref_geo5.json. Não abre o GEO5."""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from sapata import calculo, caso, conferir  # noqa: E402

ruim = 0
for x in json.loads((AQUI / "ref_geo5.json").read_text(encoding="utf-8")):
    c = caso.normalizar(x["caso"])
    r = conferir.comparar(c, calculo.calcular(c), x["geo5"])
    ruim += not r["confere"]
    print(("ok   " if r["confere"] else "FORA ") + f"{x['nome']}: {len(r['linhas'])} grandezas" + ("; fora: " + ", ".join(r["fora"]) if r["fora"] else ""))
sys.exit(bool(ruim))
