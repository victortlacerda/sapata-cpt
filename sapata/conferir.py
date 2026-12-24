"""Compara o cálculo próprio com o relatório do GEO5 Spread Footing CPT."""
from __future__ import annotations

import copy
import math

from . import calculo
from . import concreto as Q

TOL = 1.0            # %


def _geo5(c):
    """O caso como o GEO5 o vê: ele não separa projeto de serviço, então toda carga entra em todas as verificações."""
    k = copy.deepcopy(c)
    k["armadura"] = None
    for q in k["cargas"]:
        q["tipo"] = "todas"
    return calculo.calcular(k)


def _puncao(c, r):
    """Punção com as escolhas do GEO5: mesma altura útil nas duas direções, taxa sobre a altura total, momentos somados
    como vetores e força no pilar descontada da reação sob ele. A memória usa a soma direta da NBR 6118."""
    a, g, arm, m = c["armadura"], c["geometria"], r["armadura"], c["material"]
    t, s = c["fundacao"]["t"], r["sapata"]
    d = t - a["cob"] / 1000 - a["fi_x"] / 2000
    rho = min(0.02, math.sqrt(arm["x"]["As_efe"] / arm["x"]["larg"] * arm["y"]["As_efe"] / arm["y"]["larg"]) / 1e4 / t)
    cx, cy, pior = g["cx"], g["cy"], None
    for q in c["cargas"]:
        for i in [0] + list(range(2, 9)):
            x = 0.25 * i * d
            if i and (cx / 2 + x + abs(g.get("px", 0)) > s["lx"] / 2 or cy / 2 + x + abs(g.get("py", 0)) > s["ly"] / 2):
                break
            u = 2 * (cx + cy) + 2 * math.pi * x
            F = q["N"] * (1 - (cx * cy + 2 * (cx + cy) * x + math.pi * x * x) / s["A"])
            w = lambda p, o: p * p / 2 + p * o + 2 * o * x + 4 * x * x + math.pi * x * p  # noqa: E731,B023
            tau = F / (u * d) + math.hypot(Q._k(cx / cy) * q["My"] / (w(cx, cy) * d), Q._k(cy / cx) * q["Mx"] / (w(cy, cx) * d))
            rd = 0.27 * (1 - m["fck"] / 250) * m["fck"] / 1.4 * 1000 if not i else 0.13 * (1 + math.sqrt(0.2 / d)) * (100 * rho * m["fck"]) ** (1 / 3) * 2 * d / x * 1000
            v = {"F": F, "u": u, "dist": x, "tau": tau / 1000, "rd": rd / 1000}
            if not i:
                if pior is None or v["tau"] > pior[0]["tau"]:
                    pior = [v, pior and pior[1]]
            elif pior[1] is None or v["tau"] / v["rd"] > pior[1]["tau"] / pior[1]["rd"]:
                pior[1] = v
    return pior


def comparar(c, r, geo):
    linhas, fora = [], []

    def par(nome, a, b, casas=2, abs_=None):
        """abs_: o relatório do GEO5 arredonda na última casa que mostra."""
        if a is None or b is None:
            return
        abs_ = 1.01 * 10 ** -casas if abs_ is None else abs_
        dif = 0.0 if abs(a - b) < 1e-12 else 100 * (a - b) / b if b else 0.0
        ok = abs(a - b) <= abs_ or abs(dif) <= TOL
        linhas.append({"nome": nome, "app": a, "geo5": b, "dif": dif, "casas": casas, "ok": ok})
        if not ok:
            fora.append(nome)
    g = _geo5(c)
    v, h, q, e = g["cv"], g["ch"], g["cr"], g["exc"]
    if v:
        s, m = v["sol"], c["metodo"]
        par("Excentricidade ex/x", max(x["ex_rel"] for x in g["solicitacoes"]), geo["ex_rel"], 3)
        if c["fundacao"]["tipo"] != "corrida":
            par("Excentricidade ey/y", max(x["ey_rel"] for x in g["solicitacoes"]), geo["ey_rel"], 3)
        par("Excentricidade total", e["et_rel"], geo["et_rel"], 3)
        par("Largura efetiva bef (m)", s["bef"], geo["bef"])
        par("Tensão de contato σ (kPa)", s["sigma"], geo["sigma"])
        par("qc médio (MPa)", v["qc"] / 1000, geo["qc"])
        if m == "meyerhof":
            par("Fator de água Cw1", v["Cw1"], geo["Cw1"])
            par("Fator de água Cw2", v["Cw2"], geo["Cw2"])
            par("Fator de inclinação Ri", v["Ri"], geo["Ri"])
        elif m == "schmertmann":
            par("Nq = Nγ", v["N"], geo["N"])
            par("Kq", v["Kq"], geo["Kq"])
            par("Kγ (com o expoente do GEO5)", v["Kg_geo5"], geo["Kg"])
        else:
            par("Su (kPa)", v["Su"], geo["Su"])
            par("Kc", v["Kc"], geo["Kc"])
            par("Nc", v["Nc"], geo["Nc"])
        rd = v.get("Rd_geo5", v["Rd"])
        par("Capacidade de carga Rd (kPa)" + (", com o Kγ do GEO5" if m == "schmertmann" else ""), rd, geo["Rd"])
        par("FS vertical", rd / s["sigma"], geo["FS_v"])
        par("Resistência horizontal Rdh (kN)", h["Rdh"], geo["Rdh"])
        if math.isfinite(h["FS"]):
            par("FS horizontal", h["FS"], geo["FS_h"])
    if q and geo["s"] is not None:
        par("Recalque com a maior carga (mm)", q["s"] * 1000, geo["s"], abs_=0.1)
    p = (geo.get("armadura") or {}).get("puncao")
    if p and r["armadura"] and r["armadura"]["puncao"]:
        a, b = _puncao(c, r)
        par("Punção na face do pilar, τSd (MPa)", a["tau"], p["tau0"], abs_=0.02)
        par("Punção na face do pilar, τRd2 (MPa)", a["rd"], p["rd2"])
        if b and p["u"]:
            par("Punção no contorno, FSd (kN)", b["F"], p["F"])
            par("Punção no contorno, τSd (MPa)", b["tau"], p["tau"], abs_=0.02)
            par("Punção no contorno, τRd1 (MPa)", b["rd"], p["rd1"])
    nota = f"Tolerância de {TOL:.0f} % ou do arredondamento do relatório do GEO5. O GEO5 não separa cargas de projeto e de serviço: nesta comparação todas as cargas entram em todas as verificações."
    if c["metodo"] == "schmertmann" and v:
        nota += " No termo γ de Schmertmann, o GEO5 usa (1 − H/V)^(m−1); esta memória usa (1 − H/V)^(m+1), de Vesić, que dá um valor menor e a favor da segurança."
    return {"linhas": linhas, "fora": fora, "confere": not fora, "nota": nota}
