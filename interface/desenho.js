// Corte (terreno, sapata, camadas, água e curva do CPT) e planta (pilar, área efetiva), com as cotas digitáveis de cotas.js
"use strict";
(function () {
  const G = "#1b8a2e", br = (v, n = 2) => Number(v).toFixed(n).replace(".", ",");
  const lin = (x1, y1, x2, y2, cor, lw = 1, ex = "") => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${cor}" stroke-width="${lw}" ${ex}/>`;
  const txt = (x, y, s, ex = "") => `<text x="${x}" y="${y}" font-size="11" font-family="Segoe UI, Arial" fill="#1c2733" ${ex}>${s}</text>`;

  function corte(div, m, cpts, r) {
    const W = 620, H = 380, b = Math.min(m.lx, m.ly || m.lx), fim = r ? r.zf : m.hz + 2 * b, zmax = Math.max(m.hz + 2 * b, Math.min(fim, m.hz + 4 * b)) * 1.03;
    const zmin = -0.28 * Math.max(m.hz, 1), ez = (H - 24) / (zmax - zmin), Y = (z) => 12 + (z - zmin) * ez, larg = 390;
    const ex = Math.min(ez, (larg - 150) / m.lx), X = (x) => larg / 2 + 14 + x * ex, fg = m.hz - m.d;
    let s = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Corte da sapata e curva do CPT">`;
    m.camadas.forEach((k, i) => {
      const a = i ? k.z_topo : 0, bb = Math.min(k.z_base === null ? 1e9 : k.z_base, zmax); if (bb <= a) return;
      s += `<rect x="4" y="${Y(a)}" width="${W - 8}" height="${Y(bb) - Y(a)}" fill="${Vista3D.SOLOS[i % 6]}" fill-opacity=".55"/>` + lin(4, Y(bb), W - 4, Y(bb), "#8a6d3b", .7);
      s += txt(10, Y(Math.max(a, 0)) + 14, k.nome.replace(/[<&]/g, ""));
    });
    if (fg > 0) s += `<rect x="4" y="${Y(0)}" width="${larg}" height="${Y(fg) - Y(0)}" fill="#fff" fill-opacity=".8"/>`;
    s += lin(4, Y(0), W - 4, Y(0), "#2e7d32", 1.4, 'stroke-dasharray="6 4"') + lin(4, Y(fg), larg, Y(fg), "#7a1f1f", 1.6);
    const tp = m.hz - m.t, c2 = (m.cx || m.dc) / 2, px = m.px || 0;
    s += `<rect x="${X(px - c2)}" y="${Y(zmin) + 2}" width="${2 * c2 * ex}" height="${Y(tp) - Y(zmin) - 2}" fill="#dcdee2" stroke="#7b1fa2" stroke-width="1.6"/>`;
    s += `<rect x="${X(-m.lx / 2)}" y="${Y(tp)}" width="${m.lx * ex}" height="${m.t * ez}" fill="#c0c3c9" stroke="#7b1fa2" stroke-width="1.8"/>`;
    if (m.na !== null && m.na < zmax) s += lin(4, Y(m.na), W - 4, Y(m.na), "#1565c0", 1.6) + `<path d="M${larg - 26} ${Y(m.na) - 9}h12l-6 8z" fill="#1565c0"/>`;
    // curva qc
    const x0 = larg + 24, x1 = W - 14, zs = cpts.flatMap((c) => c.pontos.filter((p) => p[0] - c.dh <= zmax).map((p) => p[1])), qm = Math.max(1, ...zs), Q = (q) => x0 + q / qm * (x1 - x0);
    s += `<rect x="${x0}" y="${Y(0)}" width="${x1 - x0}" height="${Y(zmax) - Y(0)}" fill="#fff" fill-opacity=".75" stroke="#8a6d3b" stroke-width=".6"/>`;
    const cor = ["#6a1b9a", "#00838f", "#c62828", "#ef6c00", "#283593"];
    cpts.forEach((c, i) => {
      const p = c.pontos.map((q) => [q[0] - c.dh, q[1]]).filter((q) => q[0] <= zmax); if (!p.length) return;
      s += `<polyline fill="none" stroke="${cor[i % 5]}" stroke-width="1.6" points="${p.map((q) => Q(q[1]) + "," + Y(q[0])).join(" ")}"/>`;
    });
    s += txt(x0, Y(0) - 6, "qc (MPa)") + txt(x1, Y(0) - 6, br(qm, 1), 'text-anchor="end"') + lin(x0, Y(m.hz), x1, Y(m.hz), "#7b1fa2", 1, 'stroke-dasharray="4 3"');
    if (r && r.bef) { const z2 = m.hz + 1.5 * r.bef; s += `<rect x="${x0}" y="${Y(m.hz)}" width="${x1 - x0}" height="${Math.max(0, Math.min(Y(z2), Y(zmax)) - Y(m.hz))}" fill="#7b1fa2" fill-opacity=".10"/>` + txt(x1 - 3, Math.min(Y(z2), Y(zmax)) - 4, "1,5·bef", 'text-anchor="end"'); }
    const xe = X(-m.lx / 2), xd = X(m.lx / 2), ct = [];
    s += Cotas.linha(xe - 52, Y(0), xe - 52, Y(m.hz)) + Cotas.linha(xe - 18, Y(tp), xe - 18, Y(m.hz)) + Cotas.linha(xd + 30, Y(fg), xd + 30, Y(m.hz)) + Cotas.linha(xe, Y(m.hz) + 18, xd, Y(m.hz) + 18);
    ct.push({ campo: "hz", x: xe - 52, y: (Y(0) + Y(m.hz)) / 2, rot: "hz", un: "m" }, { campo: "t", x: xe - 18, y: Y(tp + m.t / 2), rot: "t", un: "m" }, { campo: "d", x: xd + 30, y: Y(fg + m.d / 2), rot: "d", un: "m" },
      { campo: m.circular ? "D" : "x", x: X(0), y: Y(m.hz) + 18, rot: m.circular ? "D" : "x", un: "m" }, { campo: m.circular ? "dc" : "cx", x: X(px), y: Y(zmin) + 14, rot: m.circular ? "dc" : "cx", un: "m" });
    if (m.na !== null && m.na < zmax) ct.push({ campo: "na", x: larg - 60, y: Y(m.na), rot: "NA", un: "m" });
    Cotas.desenhar(div, s + "</svg>", ct);
  }

  function planta(div, m, r) {
    const W = 620, H = 300, ly = m.ly || m.lx, e = Math.min((W - 200) / m.lx, (H - 80) / ly), X = (x) => W / 2 + x * e, Y = (y) => H / 2 - 8 + y * e;
    let s = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Planta da sapata"><defs><pattern id="hach" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="${G}" stroke-width="1"/></pattern></defs>`;
    s += m.circular ? `<circle cx="${X(0)}" cy="${Y(0)}" r="${m.lx / 2 * e}" fill="#dcdee2" stroke="#7b1fa2" stroke-width="1.8"/>` : `<rect x="${X(-m.lx / 2)}" y="${Y(-ly / 2)}" width="${m.lx * e}" height="${ly * e}" fill="#dcdee2" stroke="#7b1fa2" stroke-width="1.8"/>`;
    if (r && r.xef && !m.circular) {
      const yf = m.corrida ? ly : r.yef, ey = m.corrida ? 0 : r.ey;
      s += `<rect x="${X(r.ex - r.xef / 2)}" y="${Y(ey - yf / 2)}" width="${r.xef * e}" height="${yf * e}" fill="url(#hach)" stroke="${G}" stroke-width="1"/>`;
    }
    const px = m.px || 0, py = m.py || 0;
    s += m.circular ? `<circle cx="${X(0)}" cy="${Y(0)}" r="${m.dc / 2 * e}" fill="#fff" stroke="#7b1fa2" stroke-width="1.6"/>`
      : m.corrida ? `<rect x="${X(px - m.cx / 2)}" y="${Y(-ly / 2)}" width="${m.cx * e}" height="${ly * e}" fill="#fff" stroke="#7b1fa2" stroke-width="1.6"/>`
        : `<rect x="${X(px - m.cx / 2)}" y="${Y(py - m.cy / 2)}" width="${m.cx * e}" height="${m.cy * e}" fill="#fff" stroke="#7b1fa2" stroke-width="1.6"/>`;
    if (r) s += `<circle cx="${X(r.ex)}" cy="${Y(m.corrida ? 0 : r.ey)}" r="3.5" fill="#b71c1c"/>`;
    const ax = X(m.lx / 2) + 44;
    s += lin(ax, H / 2, ax + 34, H / 2, "#b71c1c", 1.4) + `<path d="M${ax + 40} ${H / 2}l-8 -4v8z" fill="#b71c1c"/>` + txt(ax + 30, H / 2 - 7, "+x") + lin(ax, H / 2, ax, H / 2 + 34, "#b71c1c", 1.4) + `<path d="M${ax} ${H / 2 + 40}l-4 -8h8z" fill="#b71c1c"/>` + txt(ax + 7, H / 2 + 38, "+y");
    const ct = [];
    if (m.circular) { s += Cotas.linha(X(-m.lx / 2), Y(ly / 2) + 16, X(m.lx / 2), Y(ly / 2) + 16); ct.push({ campo: "D", x: X(0), y: Y(ly / 2) + 16, rot: "D", un: "m" }); }
    else {
      s += Cotas.linha(X(-m.lx / 2), Y(ly / 2) + 16, X(m.lx / 2), Y(ly / 2) + 16); ct.push({ campo: "x", x: X(0), y: Y(ly / 2) + 16, rot: "x", un: "m" });
      if (!m.corrida) {
        s += Cotas.linha(X(-m.lx / 2) - 18, Y(-ly / 2), X(-m.lx / 2) - 18, Y(ly / 2));
        ct.push({ campo: "y", x: X(-m.lx / 2) - 18, y: Y(0), rot: "y", un: "m" }, { campo: "cx", x: X(px), y: Y(py - m.cy / 2) - 11, rot: "cx", un: "m" }, { campo: "cy", x: X(px + m.cx / 2) + 34, y: Y(py), rot: "cy", un: "m" });
        if ("px" in m) ct.push({ campo: "px", x: X(px), y: Y(py + m.cy / 2) + 12, rot: "px", un: "m" }, { campo: "py", x: X(px - m.cx / 2) - 34, y: Y(py), rot: "py", un: "m" });
      } else ct.push({ campo: "cx", x: X(px), y: Y(0), rot: "cx", un: "m" });
    }
    Cotas.desenhar(div, s + "</svg>", ct);
  }
  window.Desenho = { corte, planta, br };
})();
