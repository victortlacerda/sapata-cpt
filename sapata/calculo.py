"""Cálculo manual da sapata a partir do CPT, com os mesmos métodos do GEO5 2024 Spread Footing CPT.

Unidades: kN, m, kPa; qc entra em MPa e fs em kPa. As fórmulas de Meyerhof e Schmertmann foram escritas em tsf e ft: a
conversão está em FT e TSF. Os pontos em que a ajuda do GEO5 deixa dúvida foram medidos em relatórios (GEO5.md)."""
from __future__ import annotations

import math

from .caso import GAMMA_W

FT = 0.3048                      # m
TSF = 95.760518                  # kPa
HV_RI = [0.0, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60]
RI = {0: [1, .75, .65, .55, .50, .40, .35, .30, .25, .20, .15, .10], 1: [1, .80, .75, .65, .55, .50, .45, .35, .30, .25, .20, .15],
      5: [1, .85, .80, .70, .65, .55, .50, .45, .40, .30, .25, .20]}
DB_NC = [0, .25, .5, .75, 1, 1.5, 2, 2.5, 3, 4]                       # Skempton (1951); curvas de Peck, Hanson e Thornburn (1974)
NC_QUAD = [6.2, 6.7, 7.1, 7.4, 7.7, 8.1, 8.4, 8.6, 8.8, 9.0]
NC_CORR = [5.14, 5.6, 5.9, 6.2, 6.4, 6.8, 7.0, 7.2, 7.4, 7.5]
HV_MAX = {"meyerhof": 0.6, "schmertmann": 0.4, "skempton": 0.4}


def interp(x, xs, ys):
    if x <= xs[0]:
        return ys[0]
    for a, b, p, q in zip(xs, xs[1:], ys, ys[1:]):
        if x <= b:
            return p + (q - p) * (x - a) / (b - a)
    return ys[-1]


# ------------------------------------------------------------------ ensaio
def perfil(cpt):
    """Leituras em profundidade desde o terreno original: [(z, qc kPa)]. dh > 0 põe a boca do ensaio acima do terreno."""
    return [(d - cpt["dh"], q * 1000) for d, q, _ in cpt["pontos"]]


def qc_em(p, z):
    return interp(z, [a for a, _ in p], [b for _, b in p])


def trechos(p, z1, z2):
    """Pontos do perfil entre z1 e z2 (com as pontas interpoladas), só onde há leitura."""
    a, b = max(z1, p[0][0]), min(z2, p[-1][0])
    if b <= a:
        return []
    return [(a, qc_em(p, a))] + [x for x in p if a < x[0] < b] + [(b, qc_em(p, b))]


def media_qc(p, z1, z2):
    t = trechos(p, z1, z2)
    if not t:
        return None
    return sum((q0 + q1) / 2 * (b - a) for (a, q0), (b, q1) in zip(t, t[1:])) / (t[-1][0] - t[0][0])


# ------------------------------------------------------------------ solo
def camada(c, z):
    return next(x for x in c["camadas"] if z < x["z_base"])


def sigma_v(c, z, efetiva=True):
    s, na = 0.0, c["na"] if c["na"] is not None else math.inf
    for x in c["camadas"]:
        a, b = x["z_topo"], min(x["z_base"], z)
        if b <= a:
            break
        seco, molh = max(0.0, min(b, na) - a), max(0.0, b - max(a, na))
        s += seco * x["gamma"] + molh * (x["gamma_sat"] - (GAMMA_W if efetiva else 0))
    return s


def gama_base(c):
    """Peso específico do solo na base, submerso quando o nível d'água está na base ou acima dela."""
    z = c["fundacao"]["hz"]
    x = camada(c, z)
    return x["gamma_sat"] - GAMMA_W if c["na"] is not None and c["na"] <= z else x["gamma"]


def sobrecarga(c):
    """Tensão efetiva na base, contada do terreno acabado (o GEO5 conta do terreno original)."""
    f = c["fundacao"]
    return sigma_v(c, f["hz"]) - (0.0 if c.get("modo_geo5") else sigma_v(c, f["hz"] - f["d"]))


# ------------------------------------------------------------------ sapata
def sapata(c):
    f, g, m = c["fundacao"], c["geometria"], c["material"]
    if f["tipo"] == "circular":
        lx = ly = g["D"]
        A, Ac = math.pi * g["D"] ** 2 / 4, math.pi * g["dc"] ** 2 / 4
    elif f["tipo"] == "corrida":
        lx, ly = g["x"], 1.0
        A, Ac = g["x"], g["cx"]
    else:
        lx, ly = g["x"], g["y"]
        A, Ac = lx * ly, g["cx"] * g["cy"]
    ha = f["d"] - f["t"]
    # modo_geo5 (só na comparação): o GEO5 não desconta o empuxo da água do peso da sapata e do reaterro
    prof_na = (c["na"] - (f["hz"] - f["d"])) if c["na"] is not None and not c.get("modo_geo5") else math.inf          # abaixo do terreno acabado
    sub_c = min(f["t"], max(0.0, f["d"] - prof_na))
    sub_a = min(ha, max(0.0, ha - prof_na)) if prof_na < ha else 0.0
    G = A * f["t"] * m["gama"] - A * sub_c * GAMMA_W
    Z = (A - Ac) * ha * f["gama1"] - (A - Ac) * sub_a * GAMMA_W
    return {"lx": lx, "ly": ly, "A": A, "Ac": Ac, "V": A * f["t"], "ha": ha, "sub_c": sub_c, "sub_a": sub_a, "G": G, "Z": Z}


def area_efetiva(c, s, ex, ey):
    """Retângulo de lados x − 2·ex e y − 2·ey (Rectangular shape). No círculo, retângulo de mesma área e mesmo centro."""
    if c["fundacao"]["tipo"] == "circular":
        r, e = s["lx"] / 2, math.hypot(ex, ey)
        if e >= r:
            return None
        if c.get("modo_geo5"):                       # o GEO5 usa o quadrado de mesma área e tira 2·e de um lado
            q = math.sqrt(s["A"])
            return (q - 2 * e, q, (q - 2 * e) * q) if q > 2 * e else None
        if e == 0:
            return math.sqrt(s["A"]), math.sqrt(s["A"]), s["A"]
        A = 2 * (r * r * math.acos(e / r) - e * math.sqrt(r * r - e * e))
        b, l = 2 * (r - e), 2 * math.sqrt(r * r - e * e)
        k = math.sqrt(A / (b * l))
        return b * k, l * k, A
    a, b = s["lx"] - 2 * abs(ex), s["ly"] - 2 * abs(ey)
    return (a, b, a * b) if min(a, b) > 0 else None


def solicitacao(c, s, q):
    """Força na base e excentricidades de uma carga aplicada no topo da sapata, no eixo do pilar."""
    f, g = c["fundacao"], c["geometria"]
    px, py = g.get("px", 0.0), g.get("py", 0.0)
    V = q["N"] + s["G"] + s["Z"]
    Mx = q["Mx"] + q["Hy"] * f["t"] + q["N"] * py          # gira em torno de x: afasta a força na direção y
    My = -q["My"] + q["Hx"] * f["t"] + q["N"] * px
    ex, ey = My / V, Mx / V
    H = math.hypot(q["Hx"], q["Hy"])
    r = {"carga": q["nome"], "N": q["N"], "V": V, "Mbx": Mx, "Mby": My, "ex": ex, "ey": ey, "ex_rel": abs(ex) / s["lx"], "ey_rel": 0.0 if f["tipo"] == "corrida" else abs(ey) / s["ly"],
         "H": H, "Hx": q["Hx"], "Hy": q["Hy"], "HV": H / V}
    r["et_rel"] = math.hypot(r["ex_rel"], r["ey_rel"])
    ef = area_efetiva(c, s, ex, 0.0 if f["tipo"] == "corrida" else ey)
    if ef:
        a, b, A = ef
        r.update(xef=a, yef=b, Aef=A, sigma=V / A)
        if f["tipo"] == "corrida":
            r.update(bef=min(a, g["L"]), lef=max(a, g["L"]), theta=0.0 if a >= g["L"] or c.get("modo_geo5") else math.pi / 2)      # o GEO5 usa sempre ml na corrida
        else:
            r.update(bef=min(a, b), lef=max(a, b))
            maior = q["Hx"] if a >= b else q["Hy"]
            r["theta"] = math.acos(min(1.0, abs(maior) / H)) if H else 0.0
    return r


# ------------------------------------------------------------------ capacidade de carga
def fatores_inclinacao(c):
    f, phi = c["fundacao"], c["criterios"]["phi"]
    b = (1 - math.radians(f["s2"]) * math.tan(math.radians(phi or 0))) ** 2 if f["s2"] else 1.0
    return b, (1 - math.tan(math.radians(f["s1"]))) ** 2


def capacidade(c, r, p):
    """Rd (kPa) no ensaio p para a solicitação r, com todos os termos do passo a passo."""
    f, hz, d, b = c["fundacao"], c["fundacao"]["hz"], c["fundacao"]["d"], r["bef"]
    k = {"HV_ok": r["HV"] <= HV_MAX[c["metodo"]], "z1": hz, "z2": hz + 1.5 * b, "completo": p[-1][0] >= hz + 1.5 * b - 1e-9 and p[0][0] <= hz + 1e-9}
    bq, gq = fatores_inclinacao(c)
    k.update(b_incl=bq, g_incl=gq)
    if c["metodo"] == "meyerhof":
        qc = media_qc(p, hz, hz + 1.5 * b)
        if qc is None:
            return None
        hg = math.inf if c["na"] is None else max(0.0, c["na"] - (0.0 if c.get("modo_geo5") else hz - d))
        cw1 = 1.0 if hg == math.inf else interp(hg, [d, d + 1.5 * b], [0.5, 1.0])
        cw2 = 1.0 if hg == math.inf else interp(hg, [0, d], [0.5, 1.0])
        db = d / b
        ri = interp(db, [0, 1, 5], [interp(r["HV"], HV_RI, RI[i]) for i in (0, 1, 5)])
        k.update(qc=qc, hg=hg, Cw1=cw1, Cw2=cw2, Ri=ri, db=db, Rd=qc * (b / FT) / 40 * (cw1 + cw2 * db) * ri * bq * gq)
        return k
    q1, q2 = media_qc(p, hz, hz + 0.5 * b), media_qc(p, hz + 0.5 * b, hz + 1.5 * b)
    if q1 is None or q2 is None:
        return None
    qc, gama, HV = math.sqrt(q1 * q2), gama_base(c), r["HV"]
    q0 = sobrecarga(c)
    k.update(qc1=q1, qc2=q2, qc=qc, gama=gama, q0=q0)
    bl = 0.0 if r["lef"] == math.inf else b / r["lef"]
    if c["metodo"] == "schmertmann":
        ph = math.radians(c["criterios"]["phi"])
        N = 1.25 * qc / TSF
        ml = (2 + 1 / bl) / (1 + 1 / bl) if bl else 1.0
        mb = (2 + bl) / (1 + bl)
        m = ml * math.cos(r["theta"]) ** 2 + mb * math.sin(r["theta"]) ** 2
        iq, ig, ig5 = (1 - HV) ** m, (1 - HV) ** (m + 1), (1 - HV) ** (m - 1)        # Vesić; o GEO5 usa m − 1 no termo γ
        sq, sg = 1 + bl * math.tan(ph), 1 - 0.4 * bl
        dq = 1 + 2 * math.tan(ph) * (1 - math.sin(ph)) ** 2 * d / b
        Kq, Kg = iq * sq * dq * bq * gq, ig * sg * bq * gq
        k.update(N=N, m=m, ml=ml, mb=mb, iq=iq, ig=ig, sq=sq, sg=sg, dq=dq, Kq=Kq, Kg=Kg, Rd=Kq * q0 * N + 0.5 * Kg * gama * b * N,
                 Kg_geo5=Kg * ig5 / ig, Rd_geo5=Kq * q0 * N + 0.5 * Kg * ig5 / ig * gama * b * N)
        return k
    nk, db = c["criterios"]["Nk"], d / b
    sv = (sigma_v(c, hz) + sigma_v(c, hz + 1.5 * b)) / 2
    Su = (qc - sv) / nk
    Nc = interp(db, DB_NC, NC_CORR) + (interp(db, DB_NC, NC_QUAD) - interp(db, DB_NC, NC_CORR)) * bl
    Kc = 1 - 1.3 * HV
    k.update(sv0=sv, Su=Su, Nc=Nc, Kc=Kc, db=db, Rd=Kc * Nc * Su * bq * gq + q0)
    return k


# ------------------------------------------------------------------ recalque (Schmertmann)
def recalque(c, s, r, p):
    """Diagramas de influência da sapata quadrada (l/b = 1) e da corrida (l/b ≥ 10), interpolados em cada profundidade."""
    f, k = c["fundacao"], c["criterios"]
    hz, b, l = f["hz"], r["bef"], r["lef"]
    lb = min(10.0, max(1.0, l / b))
    u = (lb - 1) / 9
    s_or = {"original": sigma_v(c, hz), "final": sigma_v(c, hz) - sigma_v(c, hz - f["d"]), "nao": 0.0}[k["geostatica"]]
    sol = max(0.0, r["sigma"] - s_or)
    ly = c["geometria"]["L"] if f["tipo"] == "corrida" else s["ly"]
    B, L = min(s["lx"], ly), max(s["lx"], ly)                       # fim da zona de influência com os lados inteiros, como no GEO5
    zf = 2 * B * (1 + (min(10.0, L / B) - 1) / 9)
    chi = 2.5 + u
    if c.get("modo_geo5") and f["tipo"] == "corrida":                         # o GEO5 usa χ = 3,5 e 4·b em toda sapata corrida
        chi, zf = 3.5, 4 * s["lx"]
    out = {"b": b, "l": l, "lb": lb, "u": u, "chi": chi, "zf": zf, "s_or": s_or, "sigma": r["sigma"], "sol": sol, "carga": r["carga"],
           "completo": p[-1][0] >= hz + zf - 1e-9, "t": k["t"], "C2": 1 + 0.2 * math.log10(k["t"] / 0.1), "szp1": sigma_v(c, hz + b / 2), "szp2": sigma_v(c, hz + b)}
    if sol <= 0:
        return {**out, "C1": 0.5, "Izp1": 0.5, "Izp2": 0.5, "soma": 0.0, "s": 0.0, "fatias": []}
    i1, i2 = (0.5 + 0.1 * math.sqrt(sol / x) for x in (out["szp1"], out["szp2"]))
    out.update(Izp1=i1, Izp2=i2)

    def iz(z):
        q = 0.1 + (i1 - 0.1) * 2 * z / b if z <= b / 2 else max(0.0, i1 * (2 * b - z) / (1.5 * b))
        g = 0.2 + (i2 - 0.2) * z / b if z <= b else max(0.0, i2 * (4 * b - z) / (3 * b))
        return q + (g - q) * u
    c1 = max(0.5, 1 - 0.5 * s_or / sol)
    t = trechos(p, hz, hz + zf)
    cortes = sorted({z for z, _ in t} | {hz + x * b for x in (0.5, 1, 2, 4) if t and t[0][0] < hz + x * b < t[-1][0]})
    fat, soma = [], 0.0
    for a, z in zip(cortes, cortes[1:]):
        zm, h = (a + z) / 2 - hz, z - a
        q = (qc_em(p, a) + qc_em(p, z)) / 2
        parc = iz(zm) * h / (out["chi"] * q) if q > 0 else math.inf
        soma += parc
        fat.append({"z0": a - hz, "z1": z - hz, "h": h, "Iz": iz(zm), "Iz0": iz(a - hz), "Iz1": iz(z - hz), "qc": q, "parcela": parc})
    return {**out, "C1": c1, "soma": soma, "s": c1 * out["C2"] * sol * soma, "fatias": fat}


# ------------------------------------------------------------------ conjunto
def ensaios(c):
    """Ensaios a calcular: o escolhido, todos (vale o de maior aproveitamento) ou a média."""
    ps = [(x["nome"], perfil(x)) for x in c["cpts"]]
    if c["analise_para"] == "critico":
        return ps
    if c["analise_para"] == "media":
        a, b = max(p[0][0] for _, p in ps), min(p[-1][0] for _, p in ps)
        zs = sorted({z for _, p in ps for z, _ in p if a <= z <= b})
        return [("média dos ensaios", [(z, sum(qc_em(p, z) for _, p in ps) / len(ps)) for z in zs])]
    return [x for x in ps if x[0] == c["analise_para"]]


def horizontal(c, r):
    k = c["criterios"]
    if c["horizontal"] == "drenado":
        R = r["V"] * math.tan(math.radians(k["psi"]))
    else:
        R = min(0.4 * r["V"], r["Aef"] * k["a"])
    return {"Rdh": R, "FS": R / r["H"] if r["H"] else math.inf}


def calcular(c):
    s, k, avisos = sapata(c), c["criterios"], []
    sol = [solicitacao(c, s, q) for q in c["cargas"]]
    tipo = {q["nome"]: q["tipo"] for q in c["cargas"]}
    vert, reca, es = [], [], ensaios(c)
    tomba = [r["carga"] for r in sol if "bef" not in r]
    for r in sol:
        if "bef" not in r:
            continue
        for nome, p in es:
            if tipo[r["carga"]] in ("projeto", "todas"):
                q = capacidade(c, r, p)
                if q is None:
                    avisos.append(f"O ensaio {nome} não tem leituras abaixo da base da sapata.")
                    continue
                vert.append({"carga": r["carga"], "cpt": nome, "sol": r, **q, "FS": q["Rd"] / r["sigma"]})
            if c["recalque"] and tipo[r["carga"]] in ("servico", "todas"):
                reca.append({"cpt": nome, **recalque(c, s, r, p)})
    if any(not v["completo"] for v in vert):
        avisos.append("Há ensaio que termina antes de 1,5·bef abaixo da base: a média de qc usa só o trecho medido.")
    if any(not v["completo"] for v in reca):
        avisos.append("Há ensaio que termina antes do fim da zona de influência do recalque: o recalque calculado conta só o trecho medido e fica menor que o real.")
    if any(not v["HV_ok"] for v in vert):
        avisos.append(f"H/V passa de {HV_MAX[c['metodo']]:g}, limite de uso do método.".replace(".", ",", 1))
    hor = [{"carga": r["carga"], "sol": r, **horizontal(c, r)} for r in sol if "bef" in r and tipo[r["carga"]] != "servico"]
    cv, ch, cr = min(vert, key=lambda v: v["FS"], default=None), min(hor, key=lambda v: v["FS"], default=None), max(reca, key=lambda v: v["s"], default=None)
    exc = max(sol, key=lambda r: r["et_rel"])
    ver = {"excentricidade": not tomba and max(exc["ex_rel"], exc["ey_rel"], exc["et_rel"]) <= k["e_adm"],
           "vertical": bool(cv) and not tomba and cv["FS"] >= k["SFv"] and all(v["HV_ok"] for v in vert), "horizontal": bool(ch) and not tomba and ch["FS"] >= k["SFh"]}
    if cr and k["s_adm"]:
        ver["recalque"] = cr["s"] * 1000 <= k["s_adm"]
    arm = None
    if c["armadura"]:
        from . import concreto
        arm = concreto.dimensionar(c, s, [r for r in sol if tipo[r["carga"]] != "servico"])
        ver["armadura"], ver["puncao"] = arm["ok_flexao"], arm["ok_puncao"]
        avisos += arm["avisos"]
    if tomba:
        avisos.append("A resultante cai fora da base com a carga " + ", ".join(tomba) + ": aumente a sapata.")
    return {"sapata": s, "solicitacoes": sol, "vertical": vert, "horizontal": hor, "recalques": reca, "cv": cv, "ch": ch, "cr": cr, "exc": exc,
            "armadura": arm, "verificacoes": ver, "ok": all(ver.values()), "avisos": avisos, "ensaios": es}
