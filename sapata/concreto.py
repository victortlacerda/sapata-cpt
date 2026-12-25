"""Armadura e punção da sapata pela NBR 6118:2023 (seções 17.2, 17.3.5, 19.4, 19.5 e 20.1), nas seções do quadro
Dimensioning do GEO5: flexão na face do pilar e punção nos contornos de 0,5d a 2d."""
from __future__ import annotations

import math

import numpy as np

RHO_MIN = [(30, .150), (35, .164), (40, .179), (45, .194), (50, .208), (55, .211), (60, .219), (65, .226), (70, .233), (75, .239), (80, .245), (85, .251), (90, .256)]
GAMA_C, GAMA_S, ES = 1.4, 1.15, 210000.0


def blocos(fck):
    lam = 0.8 if fck <= 50 else 0.8 - (fck - 50) / 400
    alfa = 0.85 if fck <= 50 else 0.85 * (1 - (fck - 50) / 200)
    return lam, alfa, 1.0 if fck <= 40 else (40 / fck) ** (1 / 3)


def rho_min(fck):
    return next(r for f, r in RHO_MIN if fck <= f) / 100


def fctd(fck):
    fctm = 0.3 * fck ** (2 / 3) if fck <= 50 else 2.12 * math.log(1 + 0.11 * fck)
    return 0.7 * fctm / GAMA_C


def pressao(V, e, L, larg):
    """Tensão de contato ao longo de L (excentricidade e para o lado +), sem tração: função de u em [−L/2; L/2], kPa."""
    if abs(e) <= L / 6 + 1e-12:
        return lambda u: V / (L * larg) * (1 + 12 * e * u / L ** 2)
    c = 3 * (L / 2 - abs(e))
    s = 1 if e > 0 else -1
    return lambda u: max(0.0, 2 * V / (c * larg) * (1 - (L / 2 - s * u) / c))


def balanco(f, u0, u1, w, larg, n=400):
    """Cortante e momento na face u0 do trecho até a borda u1, com o peso próprio w (kPa) descontado."""
    s, h = (1 if u1 > u0 else -1), abs(u1 - u0) / n
    Q = M = 0.0
    for i in range(n):
        x = (i + 0.5) * h
        q = (f(u0 + s * x) - w) * larg * h
        Q += q
        M += q * x
    return Q, M


def area_aco(M, b, d, fck, fyk):
    """Armadura simples. M em kN·m, b e d em m; devolve (As cm², x m) ou (None, None) se passar do limite de x/d."""
    lam, alfa, eta = blocos(fck)
    fcd, fyd = eta * alfa * fck / GAMA_C * 1000, fyk / GAMA_S * 1000
    r = d * d - 2 * M / (b * fcd)
    if r < 0:
        return None, None
    x = (d - math.sqrt(r)) / lam
    if x / d > (0.45 if fck <= 50 else 0.35):
        return None, None
    return lam * x * b * fcd / fyd * 1e4, x


def _k(r):
    pts = [(0.5, .45), (1, .60), (2, .70), (3, .80)]
    if r <= 0.5:
        return .45
    for (a, p), (b, q) in zip(pts, pts[1:]):
        if r <= b:
            return p + (q - p) * (r - a) / (b - a)
    return .80


def resistente(As, b, d, fck, fyk):
    """MRd (kN·m) da seção com As (cm²) de armadura simples."""
    lam, alfa, eta = blocos(fck)
    fcd, fyd = eta * alfa * fck / GAMA_C * 1000, fyk / GAMA_S * 1000
    x = As / 1e4 * fyd / (lam * b * fcd)
    return lam * x * b * fcd * (d - 0.5 * lam * x)


def contorno(cx, cy, px, py, lx, ly, a, n=400):
    """Contorno crítico à distância a da face do pilar. Onde a borda da sapata fica a menos de a, o contorno se abre e segue em
    linha reta até ela. Devolve u, área interna, centroide de u em relação ao pilar (ex, ey) e módulos Wx e Wy."""
    t = (np.arange(n) + 0.5) / n
    ab = {("x", s): lx / 2 - s * px - cx / 2 for s in (1, -1)} | {("y", s): ly / 2 - s * py - cy / 2 for s in (1, -1)}      # aba até a borda
    if any(ab[e, 1] < a and ab[e, -1] < a for e in "xy"):      # sobram só linhas retas: é cortante de viga, não punção
        return None
    P, dl, A = [], [], cx * cy

    def junta(x, y, comp):
        P.append(np.column_stack((np.broadcast_to(x, (n,)), np.broadcast_to(y, (n,)))))
        dl.append(np.full(n, comp / n))
    for s in (1, -1):
        A += cy * min(a, ab["x", s]) + cx * min(a, ab["y", s])
        if ab["x", s] >= a:
            junta(s * (cx / 2 + a), cy * (t - 0.5), cy)
        if ab["y", s] >= a:
            junta(cx * (t - 0.5), s * (cy / 2 + a), cx)
    for sx in (1, -1):
        for sy in (1, -1):
            bx, by = ab["x", sx], ab["y", sy]
            if bx >= a and by >= a:
                ang = t * math.pi / 2
                junta(sx * (cx / 2 + a * np.cos(ang)), sy * (cy / 2 + a * np.sin(ang)), a * math.pi / 2)
                A += math.pi * a * a / 4
                continue
            A += min(a, bx) * min(a, by)
            if by >= a:
                junta(sx * (cx / 2 + bx * t), sy * (cy / 2 + a), bx)
            elif bx >= a:
                junta(sx * (cx / 2 + a), sy * (cy / 2 + by * t), by)
    P, dl = np.vstack(P), np.concatenate(dl)
    u = float(dl.sum())
    ex, ey = float((P[:, 0] * dl).sum() / u), float((P[:, 1] * dl).sum() / u)
    return {"u": u, "A": A, "ex": ex, "ey": ey, "Wx": float((np.abs(P[:, 0] - ex) * dl).sum()), "Wy": float((np.abs(P[:, 1] - ey) * dl).sum()),
            "aberto": min(ab.values()) < a}


def direcao(c, s, sol, eixo, a):
    f, g, m = c["fundacao"], c["geometria"], c["material"]
    corr = f["tipo"] == "corrida"
    L, larg = (s["lx"], s["ly"]) if eixo == "x" else (s["ly"], s["lx"])
    pil, af = g["c" + eixo], g.get("p" + eixo, 0.0)
    fi = a["fi_" + eixo]
    d = f["t"] - a["cob"] / 1000 - (fi / 2000 if eixo == "x" else a["fi_x"] / 1000 + fi / 2000)
    pior = None
    for r in sol:
        if "bef" not in r:
            continue
        w = (s["G"] + s["Z"]) / s["A"]
        p = pressao(r["V"], r["e" + eixo], L, larg)
        for lado in (1, -1):
            face, borda = af + lado * pil / 2, lado * L / 2
            if (borda - face) * lado <= 1e-9:
                continue
            Q, M = balanco(p, face, borda, w, larg)
            if pior is None or M > pior["M"]:
                pior = {"M": M, "V": Q, "carga": r["carga"], "balanco": abs(borda - face)}
    if pior is None:
        return None
    Md = a["gama_f"] * max(0.0, pior["M"])
    As, x = area_aco(Md, larg, d, m["fck"], m["fyk"])
    amin = rho_min(m["fck"]) * larg * f["t"] * 1e4
    area1 = math.pi * (fi / 10) ** 2 / 4
    esp_max = min(0.20, 2 * f["t"])
    req = None if As is None else max(As, amin)
    n = a["n_" + eixo]
    if n is None and req:
        n = max(math.ceil(req / area1 - 1e-9), math.ceil((larg if corr else larg - 2 * a["cob"] / 1000) / esp_max) + (0 if corr else 1))
    asf = n * area1 if n else None
    esp = (larg / n if corr else (larg - 2 * a["cob"] / 1000 - fi / 1000) / max(1, n - 1)) if n else None
    Mrd = None
    if asf:
        Mrd = resistente(asf, larg, d, m["fck"], m["fyk"])
    return {**pior, "eixo": eixo, "Md": Md, "Vd": a["gama_f"] * pior["V"], "d": d, "larg": larg, "As": As, "x": x, "As_min": amin, "As_req": req, "n": n, "fi": fi,
            "As_efe": asf, "esp": esp, "esp_max": esp_max, "Mrd": Mrd, "ok": bool(req and asf >= req - 1e-6 and esp <= esp_max + 1e-9)}


def puncao(c, s, sol, dx, dy, a):
    g, m, f = c["geometria"], c["material"], c["fundacao"]
    d = (dx["d"] + dy["d"]) / 2
    cx, cy, px, py = g["cx"], g["cy"], g.get("px", 0.0), g.get("py", 0.0)
    rx, ry = dx["As_efe"] / 1e4 / (dx["larg"] * dx["d"]), dy["As_efe"] / 1e4 / (dy["larg"] * dy["d"])
    rho = min(0.02, math.sqrt(rx * ry))
    fcd = m["fck"] / GAMA_C * 1000
    rd2 = 0.27 * (1 - m["fck"] / 250) * fcd
    pior = face = None
    for r in sol:
        if "bef" not in r:
            continue
        N = a["gama_f"] * r["N"]
        # momento no pilar, no topo da sapata
        q = next(x for x in c["cargas"] if x["nome"] == r["carga"])
        Mx, My = a["gama_f"] * abs(q["Mx"]), a["gama_f"] * abs(q["My"])
        k0 = contorno(cx, cy, px, py, s["lx"], s["ly"], 0.0)
        t2 = N / (k0["u"] * d) + _k(cx / cy) * My / (k0["Wx"] * d) + _k(cy / cx) * Mx / (k0["Wy"] * d)
        if face is None or t2 > face["tau"]:
            face = {"tau": t2, "rd": rd2, "u": 2 * (cx + cy), "carga": r["carga"], "F": N, "Mx": Mx, "My": My}
        for i in range(2, 9):
            dist = 0.25 * i * d
            k = contorno(cx, cy, px, py, s["lx"], s["ly"], dist)
            if k is None:
                break
            Ain, u = k["A"], k["u"]
            F = N * (1 - Ain / s["A"])
            tau = F / (u * d) + _k(cx / cy) * (My + F * abs(k["ex"])) / (k["Wx"] * d) + _k(cy / cx) * (Mx + F * abs(k["ey"])) / (k["Wy"] * d)
            rd1 = 0.13 * (1 + math.sqrt(20 / (d * 100))) * (100 * rho * m["fck"]) ** (1 / 3) * 2 * d / dist * 1000
            if pior is None or tau / rd1 > pior["tau"] / pior["rd"]:
                pior = {"tau": tau, "rd": rd1, "u": u, "dist": dist, "F": F, "Ain": Ain, "carga": r["carga"], "aberto": k["aberto"], "ex": k["ex"], "ey": k["ey"]}
    return {"d": d, "rho": rho, "face": face, "contorno": pior, "ok": face["tau"] <= face["rd"] and (pior is None or pior["tau"] <= pior["rd"])}


def cortante(c, s, sol, dx, a):
    """Sapata corrida: força cortante a uma distância d da face, laje sem armadura transversal (19.4.1)."""
    g, m, d = c["geometria"], c["material"], dx["d"]
    pior = 0.0
    for r in sol:
        if "bef" in r:
            p = pressao(r["V"], r["ex"], s["lx"], 1.0)
            for lado in (1, -1):
                u0 = lado * (g["cx"] / 2 + d)
                if abs(u0) < s["lx"] / 2:
                    pior = max(pior, balanco(p, u0, lado * s["lx"] / 2, (s["G"] + s["Z"]) / s["A"], 1.0)[0])
    rho = min(0.02, dx["As_efe"] / 1e4 / d)
    k = max(1.0, 1.6 - d)
    vrd = 0.25 * fctd(m["fck"]) * 1000 * k * (1.2 + 40 * rho) * d
    v = a["gama_f"] * pior
    return {"V": v, "Vrd": vrd, "k": k, "rho": rho, "d": d, "ok": v <= vrd}


def dimensionar(c, s, sol):
    a, avisos = c["armadura"], []
    dx = direcao(c, s, sol, "x", a)
    dy = direcao(c, s, sol, "y", a) if c["fundacao"]["tipo"] != "corrida" else None
    out = {"x": dx, "y": dy, "puncao": None, "cortante": None}
    ds = [v for v in (dx, dy) if v]
    if not ds or any(v["As_efe"] is None for v in ds):
        avisos.append("A altura da sapata é pequena para o momento na face do pilar: aumente t.")
        return {**out, "ok_flexao": False, "ok_puncao": False, "avisos": avisos}
    ok_p = True
    if c["fundacao"]["tipo"] == "corrida":
        out["cortante"] = cortante(c, s, sol, dx, a)
        ok_p = out["cortante"]["ok"]
    elif dx and dy:
        out["puncao"] = puncao(c, s, sol, dx, dy, a)
        ok_p = out["puncao"]["ok"]
        if not ok_p:
            avisos.append("A punção não passa sem armadura transversal: aumente t.")
    for v in ds:
        if not v["ok"]:
            avisos.append(f"Direção {v['eixo']}: {v['n']:g} barras de {v['fi']:g} mm não bastam (área ou espaçamento).")
    return {**out, "ok_flexao": all(v["ok"] for v in ds), "ok_puncao": ok_p, "avisos": avisos}
