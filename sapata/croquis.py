"""Figuras da memória (PNG, coloridas): corte cotado, planta com a área efetiva, ensaio com as médias, recalque, vista 3D e armadura."""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle, Rectangle  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

plt.rcParams.update({"font.family": "Times New Roman", "mathtext.fontset": "stix", "font.size": 10})
SOLOS = ("#f6dd8a", "#dcb98a", "#c9d3a0", "#d9c3d6", "#b9cfd9", "#e6c4b0")
CORES = ("#6a1b9a", "#00838f", "#c62828", "#ef6c00", "#283593")
CONCRETO, BORDA, AGUA = "#c0c3c9", "#7b1fa2", "#1565c0"


def br(v, casas=2):
    t = f"{v:.{casas}f}"
    if t.startswith("-") and not t.strip("-0."):
        t = t[1:]                                    # sem "−0,00"
    return t.replace(".", ",").replace("-", "−")


def cota(ax, a, b, txt, vertical=False, fs=9):
    ax.annotate("", a, b, arrowprops=dict(arrowstyle="<->", color="black", lw=0.8, shrinkA=0, shrinkB=0, mutation_scale=8), zorder=8)
    x, z = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    ax.text(x, z, txt, rotation=90 if vertical else 0, ha="center", va="center", fontsize=fs, zorder=9, bbox=dict(facecolor="white", edgecolor="none", pad=1.2, alpha=.9))


def _virgula(ax):
    for e in (ax.xaxis, ax.yaxis):
        e.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",").replace("-", "−")))


def _salvar(fig, arq):
    fig.savefig(arq, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return str(arq)


def _solo(ax, c, x0, x1, z0, zb, nomes=True):
    for i, k in enumerate(c["camadas"]):
        a, b = max(k["z_topo"], z0), min(k["z_base"], zb)
        if b <= a:
            continue
        ax.fill_between([x0, x1], a, b, color=SOLOS[i % 6], lw=0, zorder=1, alpha=.75)
        ax.plot([x0, x1], [b, b], color="#8a6d3b", lw=.7, zorder=2)
        if nomes:
            ax.text(x0 + 0.01 * (x1 - x0), a + 0.02 * (zb - z0), k["nome"], ha="left", va="top", fontsize=9, zorder=5)
    if c["na"] is not None and c["na"] < zb:
        ax.plot([x0, x1], [c["na"]] * 2, color=AGUA, lw=1.4, zorder=4)
        ax.text(x1 - 0.01 * (x1 - x0), c["na"], f"NA {br(c['na'])} m", color=AGUA, ha="right", va="bottom", fontsize=9, zorder=5)


def corte(c, r, arq):
    f, g, s = c["fundacao"], c["geometria"], r["sapata"]
    B, hz, d, t = s["lx"], f["hz"], f["d"], f["t"]
    pil, px = g.get("cx", g.get("dc")), g.get("px", 0.0)
    m = 0.55 * max(B, hz)
    x0, x1, zt, zb = -B / 2 - m, B / 2 + m, -0.35 * max(hz, 0.4 * B), hz + 0.6 * B
    fig, ax = plt.subplots(figsize=(6.3, 6.3 * min(1.1, (zb - zt) / (x1 - x0))))
    _solo(ax, c, x0, x1, 0, zb)
    fg = hz - d
    if fg > 0:
        ax.fill_between([x0, x1], 0, fg, color="white", zorder=3)
        ax.plot([x0, x1], [0, 0], "--", color="#2e7d32", lw=1.2, zorder=4)
        ax.text(x1, 0, "terreno original", color="#2e7d32", ha="right", va="bottom", fontsize=9)
    i = math.tan(math.radians(f["s1"]))
    ax.plot([x0, x1], [fg - i * x0, fg - i * x1] if i else [fg, fg], color="#7a1f1f", lw=1.5, zorder=4)
    ax.text(x1, fg - i * x1, "terreno acabado", color="#7a1f1f", ha="right", va="bottom" if fg <= 0 else "top", fontsize=9, zorder=6)
    ax.add_patch(Rectangle((px - pil / 2, zt), pil, hz - t - zt, facecolor="#dcdee2", edgecolor=BORDA, lw=1.3, zorder=5))
    ax.add_patch(Rectangle((-B / 2, hz - t), B, t, facecolor=CONCRETO, edgecolor=BORDA, lw=1.5, zorder=5))
    cota(ax, (-B / 2, hz + 0.14 * B), (B / 2, hz + 0.14 * B), ("D = " if "D" in g else "x = ") + br(B) + " m")
    cota(ax, (px - pil / 2, zt * .75), (px + pil / 2, zt * .75), br(pil) + " m", fs=8)
    cota(ax, (-B / 2 - .62 * m, 0), (-B / 2 - .62 * m, hz), f"hz = {br(hz)} m", True)
    cota(ax, (-B / 2 - .22 * m, hz - t), (-B / 2 - .22 * m, hz), f"t = {br(t)} m", True)
    cota(ax, (B / 2 + .4 * m, fg), (B / 2 + .4 * m, hz), f"d = {br(d)} m", True)
    ax.set(xlim=(x0, x1), ylim=(zb, zt), aspect="equal")
    ax.axis("off")
    return _salvar(fig, arq)


def planta(c, r, arq):
    g, s, tipo = c["geometria"], r["sapata"], c["fundacao"]["tipo"]
    so = r["cv"]["sol"] if r["cv"] else r["exc"]
    a, b = s["lx"], s["ly"]
    fig, ax = plt.subplots(figsize=(4.6, 4.6 * min(1.15, max(.7, b / a))))
    if tipo == "circular":
        ax.add_patch(Circle((0, 0), a / 2, facecolor="#e4e6ea", edgecolor=BORDA, lw=1.5))
        ax.add_patch(Circle((0, 0), g["dc"] / 2, facecolor="white", edgecolor=BORDA, lw=1.3, zorder=4))
    else:
        ax.add_patch(Rectangle((-a / 2, -b / 2), a, b, facecolor="#e4e6ea", edgecolor=BORDA, lw=1.5))
        cy, px, py = g.get("cy", b), g.get("px", 0.0), g.get("py", 0.0)
        if "xef" in so:
            yf, ey = (b, 0) if tipo == "corrida" else (so["yef"], so["ey"])
            ax.add_patch(Rectangle((so["ex"] - so["xef"] / 2, ey - yf / 2), so["xef"], yf, facecolor="none", edgecolor="#1b8a2e", hatch="///", lw=1.0, zorder=3))
        ax.add_patch(Rectangle((px - g["cx"] / 2, py - cy / 2), g["cx"], cy, facecolor="white", edgecolor=BORDA, lw=1.3, zorder=4))
        cota(ax, (-a / 2 - .09 * a, -b / 2), (-a / 2 - .09 * a, b / 2), "1,00 m" if tipo == "corrida" else f"y = {br(b)} m", True)
    ax.plot(so["ex"], 0 if tipo == "corrida" else so["ey"], "o", color="#b71c1c", ms=5, zorder=6)
    ax.annotate("V", (so["ex"], 0 if tipo == "corrida" else so["ey"]), xytext=(5, -12), textcoords="offset points", color="#b71c1c", zorder=6)
    cota(ax, (-a / 2, b / 2 + .09 * a), (a / 2, b / 2 + .09 * a), ("D = " if tipo == "circular" else "x = ") + br(a) + " m")
    o = (a / 2 + .1 * a, 0)
    for v, n in (((.16 * a, 0), "+x"), ((0, .16 * a), "+y")):
        ax.annotate(n, o, xytext=(o[0] + v[0], o[1] + v[1]), ha="center", va="center", arrowprops=dict(arrowstyle="<-", color="#b71c1c"), color="#b71c1c", fontsize=9)
    ax.set(xlim=(-.66 * a, .84 * a), ylim=(b / 2 + .2 * a, -b / 2 - .06 * a), aspect="equal")
    ax.axis("off")
    return _salvar(fig, arq)


def ensaio(c, r, arq):
    v, hz = r["cv"], c["fundacao"]["hz"]
    fim = max([hz + 1.5 * v["sol"]["bef"]] + [hz + q["zf"] for q in r["recalques"]]) if v else hz * 3
    zb = 1.06 * fim
    fig, ax = plt.subplots(figsize=(5.6, 5.4))
    qm = 1.0
    for i, k in enumerate(c["cpts"]):
        p = [(d - k["dh"], q) for d, q, _ in k["pontos"]]
        ax.plot([q for _, q in p], [z for z, _ in p], color=CORES[i % 5], lw=1.4, label=k["nome"], zorder=4)
        z = np.linspace(0, zb, 200)
        qm = max(qm, float(np.interp(z, [a for a, _ in p], [q for _, q in p]).max()))
    _solo(ax, c, 0, 1.1 * qm, 0, zb)
    ax.axhline(hz, color=BORDA, lw=1.2, ls="--", zorder=3)
    ax.text(1.09 * qm, hz, "base da sapata", ha="right", va="bottom", fontsize=9, color=BORDA)
    if v:
        b = v["sol"]["bef"]
        fx = [(hz, hz + 1.5 * b, v["qc"], "$q_c$")] if c["metodo"] == "meyerhof" else [(hz, hz + .5 * b, v["qc1"], "$q_{c1}$"), (hz + .5 * b, hz + 1.5 * b, v["qc2"], "$q_{c2}$")]
        for a, z, q, n in fx:
            ax.fill_betweenx([a, z], 0, q / 1000, color="#1b8a2e", alpha=.22, zorder=3)
            ax.plot([q / 1000] * 2, [a, z], color="#1b8a2e", lw=1.8, zorder=5)
            ax.annotate(f"{n} = {br(q / 1000)} MPa", (q / 1000, (a + z) / 2), xytext=(8, 0), textcoords="offset points", color="#1b5e20", va="center", fontsize=9, zorder=6, bbox=dict(facecolor="white", edgecolor="none", pad=1, alpha=.8))
    ax.set(xlim=(0, 1.1 * qm), ylim=(zb, 0), xlabel="Resistência de ponta $q_c$ (MPa)", ylabel="Profundidade desde o terreno original (m)")
    _virgula(ax)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False)
    return _salvar(fig, arq)


def recalque(c, r, arq):
    q = r["cr"]
    if not q or not q["fatias"]:
        return None
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.3, 4.2), sharey=True)
    a.plot([q["Iz0"], q["Izp"], 0], [0, q["zp"], q["zf"]], color="#b71c1c", lw=1.6)
    a.fill_betweenx([0, q["zp"], q["zf"]], 0, [q["Iz0"], q["Izp"], 0], color="#b71c1c", alpha=.12)
    a.plot(q["Izp"], q["zp"], "o", color="#b71c1c", ms=4)
    a.annotate(f"$I_{{zp}}$ = {br(q['Izp'], 3)}\nz = {br(q['zp'])} m", (q["Izp"], q["zp"]), xytext=(.97, .12), textcoords="axes fraction", ha="right", va="bottom", fontsize=9)
    a.set(xlabel="Fator de influência $I_z$", ylabel="Profundidade abaixo da base (m)", xlim=(0, max(.7, 1.15 * q["Izp"])), ylim=(q["zf"] * 1.03, 0))
    ac, xs, zs = 0.0, [0.0], [0.0]
    for f in q["fatias"]:
        ac += f["parcela"]
        xs.append(q["C1"] * q["C2"] * q["sol"] * ac * 1000)
        zs.append(f["z1"])
    b.plot(xs, zs, color="#283593", lw=1.6)
    b.set(xlabel="Recalque acumulado (mm)", xlim=(0, None))
    b.annotate(f"s = {br(xs[-1], 1)} mm", (xs[-1], zs[-1]), xytext=(-6, 6), textcoords="offset points", ha="right", fontsize=9)
    for x in (a, b):
        x.grid(alpha=.3)
        _virgula(x)
    return _salvar(fig, arq)


def vista3d(c, r, arq):
    """Bloco de solo cortado no meio da sapata, com a sapata inteira, como na vista 3D do GEO5."""
    from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection
    g, s, f = c["geometria"], r["sapata"], c["fundacao"]
    lx, ly, hz, t, fg = s["lx"], s["ly"], f["hz"], f["t"], f["hz"] - f["d"]
    corr, circ = f["tipo"] == "corrida", f["tipo"] == "circular"
    X, zb = lx / 2 + .8 * max(lx, hz) / 1.3, hz + .9 * min(lx, lx if corr else ly)
    Y = 1.8 * lx if corr else ly / 2 + .6 * max(ly, hz)
    fig = plt.figure(figsize=(6.2, 4.8))
    ax = fig.add_subplot(projection="3d", computed_zorder=False)
    n = [0]

    def pol(p, cor, lw=.6, borda="#8a6d3b"):
        n[0] += 1
        ax.add_collection3d(Poly3DCollection([[(x, y, -z) for x, y, z in p]], facecolor=cor, edgecolor=borda, lw=lw, zorder=n[0]))
    pol([(-X, 0, fg), (X, 0, fg), (X, Y, fg), (-X, Y, fg)], "#e9d9a0")
    for i, k in enumerate(c["camadas"]):
        a, b = max(k["z_topo"], fg), min(k["z_base"], zb)
        if b > a:
            pol([(X, 0, a), (X, Y, a), (X, Y, b), (X, 0, b)], SOLOS[i % 6])
            pol([(-X, 0, a), (X, 0, a), (X, 0, b), (-X, 0, b)], SOLOS[i % 6])
    if c["na"] is not None and fg < c["na"] < zb:
        ax.add_collection3d(Line3DCollection([[(-X, 0, -c["na"]), (X, 0, -c["na"])], [(X, 0, -c["na"]), (X, Y, -c["na"])]], colors=AGUA, lw=1.4, zorder=60))
    h0 = min(0.0, fg) - .35 * max(lx, f["d"])

    def caixa(x0, x1, y0, y1, z0, z1):
        pol([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], "#a9acb2", 1, "#5d1049")
        pol([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], "#c0c3c9", 1, "#5d1049")
        pol([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], "#e4e6ea", 1, "#5d1049")

    def cilindro(raio, z0, z1):
        for a, b in zip(np.linspace(-130, 40, 40), np.linspace(-130, 40, 40)[1:]):
            p = [(raio * math.cos(math.radians(q)), raio * math.sin(math.radians(q))) for q in (a, b)]
            v = .66 + .16 * abs(math.cos(math.radians(a + 60)))
            pol([(*p[0], z0), (*p[1], z0), (*p[1], z1), (*p[0], z1)], (v, v, v + .01), .3, (v, v, v + .01))
        pol([(raio * math.cos(q), raio * math.sin(q), z0) for q in np.linspace(0, 2 * math.pi, 50)], "#e4e6ea", 1, "#5d1049")
    if circ:
        cilindro(lx / 2, hz - t, hz)
        cilindro(g["dc"] / 2, h0, hz - t)
    else:
        y0, y1 = (-.35 * lx, Y) if corr else (-ly / 2, ly / 2)
        px, py = g.get("px", 0.0), -g.get("py", 0.0)
        caixa(-lx / 2, lx / 2, y0, y1, hz - t, hz)
        caixa(px - g["cx"] / 2, px + g["cx"] / 2, y0 if corr else py - g["cy"] / 2, y1 if corr else py + g["cy"] / 2, h0, hz - t)
    ax.set(xlim=(-X, X), ylim=(-.5 * ly, Y), zlim=(-zb, -h0))
    ax.set_box_aspect((2 * X, Y + .5 * ly, zb - h0), zoom=1.08)
    ax.view_init(24, -58)
    ax.set_axis_off()
    return _salvar(fig, arq)


def armadura(c, r, arq):
    a = r["armadura"]
    if not a or not a["x"] or not a["x"]["n"]:
        return None
    g, s, t, cob = c["geometria"], r["sapata"], c["fundacao"]["t"], c["armadura"]["cob"] / 1000
    vs = [v for v in (a["x"], a["y"]) if v]
    fig, axs = plt.subplots(len(vs), 1, figsize=(6.2, 1.9 * len(vs)), squeeze=False)
    for ax, v in zip(axs[:, 0], vs):
        e = v["eixo"]
        L = s["l" + e]
        pil, af = g["c" + e], g.get("p" + e, 0.0)
        ax.add_patch(Rectangle((-L / 2, 0), L, t, facecolor=CONCRETO, edgecolor=BORDA, lw=1.4))
        ax.add_patch(Rectangle((af - pil / 2, t), pil, .55 * t, facecolor="#dcdee2", edgecolor=BORDA, lw=1.2))
        z = t - v["d"]
        ax.plot([-L / 2 + cob, -L / 2 + cob, L / 2 - cob, L / 2 - cob], [t - cob, z, z, t - cob], color="#0277bd", lw=2)
        o = [w for w in vs if w is not v]
        if o:
            m = min(int(o[0]["n"]), 60)
            ax.plot(np.linspace(-L / 2 + cob + .02, L / 2 - cob - .02, m), [t - o[0]["d"]] * m, "o", color="#b71c1c", ms=2.8)
        ax.text(L / 2 + .03 * L, t / 2, f"direção {e}\n{v['n']:.0f} φ {v['fi']:g} mm".replace(".", ",") + ("/m" if c["fundacao"]["tipo"] == "corrida" else "") + f"\nc/ {br(v['esp'] * 100, 1)} cm", va="center", fontsize=9)
        cota(ax, (-L / 2, -.16 * t - .02), (L / 2, -.16 * t - .02), f"{br(L)} m")
        ax.set(xlim=(-L / 2 - .02 * L, L / 2 + .26 * L), ylim=(-.4 * t, 1.6 * t), aspect="equal")
        ax.axis("off")
    return _salvar(fig, arq)


def tudo(c, r, pasta):
    p = Path(pasta) / "figuras"
    p.mkdir(exist_ok=True)
    out = {n: fn(c, r, p / f"{n}.png") for n, fn in (("corte", corte), ("planta", planta), ("ensaio", ensaio), ("recalque", recalque), ("3d", vista3d), ("armadura", armadura))}
    return {k: v for k, v in out.items() if v}
