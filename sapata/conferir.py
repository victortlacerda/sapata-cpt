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
    k["modo_geo5"] = True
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
            k = Q.contorno(cx, cy, g.get("px", 0.0), g.get("py", 0.0), s["lx"], s["ly"], x)
            if k is None:
                break
            u, F = k["u"], q["N"] * (1 - k["A"] / s["A"])
            tau = F / (u * d) + math.hypot(Q._k(cx / cy) * (abs(q["My"]) + F * abs(k["ex"])) / (k["Wx"] * d), Q._k(cy / cx) * (abs(q["Mx"]) + F * abs(k["ey"])) / (k["Wy"] * d))
            rd = 0.27 * (1 - m["fck"] / 250) * m["fck"] / 1.4 * 1000 if not i else 0.13 * (1 + math.sqrt(0.2 / d)) * (100 * rho * m["fck"]) ** (1 / 3) * 2 * d / x * 1000
            v = {"F": F, "u": u, "dist": x, "tau": tau / 1000, "rd": rd / 1000}
            if not i:
                if pior is None or v["tau"] > pior[0]["tau"]:
                    pior = [v, pior and pior[1]]
            elif pior[1] is None or v["tau"] / v["rd"] > pior[1]["tau"] / pior[1]["rd"]:
                pior[1] = v
    return pior


def _momento(c, g, eixo):
    """MSd na face do pilar como o GEO5 calcula: o peso do reaterro entra na reação do solo e não é descontado por cima."""
    s, q, pior = g["sapata"], c["geometria"], 0.0
    L, larg = (s["lx"], s["ly"]) if eixo == "x" else (s["ly"], s["lx"])
    for r, carga in zip(g["solicitacoes"], c["cargas"]):
        if "bef" in r:
            p = Q.pressao(carga["N"] + s["Z"], r["e" + eixo], L, larg)
            for lado in (1, -1):
                face, borda = q.get("p" + eixo, 0.0) + lado * q["c" + eixo] / 2, lado * L / 2
                if (borda - face) * lado > 1e-9:
                    v = sorted((p(face), p(borda)))              # o GEO5 põe a maior tensão na ponta do balanço
                    pior = max(pior, (2 * v[1] + v[0]) * (borda - face) ** 2 / 6 * larg)
    return pior


def comparar(c, r, geo):
    linhas, fora = [], []

    def par(nome, a, b, casas=2, abs_=None, tol=TOL):
        """abs_: o relatório do GEO5 arredonda na última casa que mostra."""
        if a is None or b is None:
            return
        abs_ = 1.01 * 10 ** -casas if abs_ is None else abs_
        dif = 0.0 if abs(a - b) < 1e-12 else 100 * (a - b) / b if b else 0.0
        ok = abs(a - b) <= abs_ or abs(dif) <= tol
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
    for e in ("x", "y"):
        fl, own = (geo.get("armadura") or {}).get(e), (r["armadura"] or {}).get(e)
        if fl and own and fl.get("Mrd"):
            par(f"Momento na face do pilar, direção {e}, MSd (kN·m), com o reaterro na reação", _momento(c, g, e), fl["Md"])
            As, d = own["As_efe"], c["fundacao"]["t"] - c["armadura"]["cob"] / 1000 - own["fi"] / 2000
            par(f"Momento resistente, direção {e}, MRd (kN·m)", Q.resistente(As, own["larg"], d, c["material"]["fck"], c["material"]["fyk"]), fl["Mrd"])
    p = (geo.get("armadura") or {}).get("puncao")
    if p and r["armadura"] and r["armadura"]["puncao"]:
        a, b = _puncao(c, r)
        par("Punção na face do pilar, τSd (MPa)", a["tau"], p["tau0"], tol=2.0)
        par("Punção na face do pilar, τRd2 (MPa)", a["rd"], p["rd2"])
        if b and p["u"]:
            par("Punção no contorno, FSd (kN)", b["F"], p["F"])
            par("Punção no contorno, τSd (MPa)", b["tau"], p["tau"], abs_=0.02)
            par("Punção no contorno, τRd1 (MPa)", b["rd"], p["rd1"], tol=5.0)
    nota = f"Tolerância de {TOL:.0f} % ou do arredondamento do relatório do GEO5. O GEO5 não separa cargas de projeto e de serviço: nesta comparação todas as cargas entram em todas as verificações."
    if r["armadura"]:
        nota += " Na punção a tolerância é de 2 % na face do pilar e de 5 % em τRd1, que o relatório do GEO5 mostra até 3,5 % menor que a expressão da norma. No momento, o GEO5 soma o peso do reaterro à reação do solo sem descontá-lo; a memória desconta. Ele também põe sempre a maior tensão na ponta do balanço."
    if abs(c["fundacao"]["hz"] - c["fundacao"]["d"]) > 1e-9:
        nota += " O GEO5 conta a sobrecarga na base a partir do terreno original (hz); a memória conta a partir do terreno acabado (d), a favor da segurança."
    if c["fundacao"]["tipo"] == "corrida":
        nota += " Na sapata corrida, o GEO5 usa sempre χ = 3,5 e zona de influência de 4·b, e o expoente ml na inclinação da carga; a memória interpola χ e a zona pela relação L/b e usa mb, da direção em que H atua."
    if c["fundacao"]["tipo"] == "circular":
        nota += " Na sapata circular, o GEO5 usa o quadrado de mesma área e tira 2·e de um lado; a memória usa a área efetiva exata do círculo, um pouco menor."
    if c["na"] is not None and c["na"] < c["fundacao"]["hz"]:
        nota += " O GEO5 não desconta o empuxo da água do peso da sapata e do reaterro; a memória desconta."
    if c["metodo"] == "schmertmann" and v:
        nota += " No termo γ de Schmertmann, o GEO5 usa (1 − H/V)^(m−1); esta memória usa (1 − H/V)^(m+1), de Vesić, que dá um valor menor e a favor da segurança."
    return {"linhas": linhas, "fora": fora, "confere": not fora, "nota": nota}
