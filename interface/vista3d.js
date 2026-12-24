// Vista 3D da sapata, no estilo da do GEO5: bloco de solo cortado, sapata e pilar em cinza, camadas em cores, nível d'água em azul
// e o ensaio CPT ao lado. Canvas 2D com projeção própria. Vista3D.desenhar(canvas, modelo)
"use strict";
(function () {
  const SOLOS = ["#f6dd8a", "#dcb98a", "#c9d3a0", "#d9c3d6", "#b9cfd9", "#e6c4b0"];
  const st = { giro: 35, altura: 24, zoom: 1, m: null, cv: null };
  const rad = (g) => g * Math.PI / 180;

  function desenhar(cv, m) {
    if (!st.cv) {
      st.cv = cv; let ant = null;
      cv.addEventListener("pointerdown", (e) => { ant = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); });
      cv.addEventListener("pointermove", (e) => {
        if (!ant) return;
        st.giro = (st.giro + (e.clientX - ant[0]) * 0.4) % 360;
        st.altura = Math.max(-10, Math.min(85, st.altura + (e.clientY - ant[1]) * 0.4));
        ant = [e.clientX, e.clientY]; render();
      });
      cv.addEventListener("pointerup", () => { ant = null; });
      cv.addEventListener("wheel", (e) => { e.preventDefault(); st.zoom = Math.max(0.5, Math.min(5, st.zoom * (e.deltaY < 0 ? 1.1 : 0.9))); render(); }, { passive: false });
      cv.addEventListener("dblclick", () => { Object.assign(st, { giro: 35, altura: 24, zoom: 1 }); render(); });
      new ResizeObserver(render).observe(cv);
    }
    st.m = m; render();
  }

  // x para a direita, y para o fundo, z para baixo. O bloco de solo é cortado no plano y = 0 (meio da sapata), à frente.
  function render() {
    const m = st.m, cv = st.cv; if (!m || !cv || !cv.clientWidth) return;
    const W = cv.clientWidth, Hh = cv.clientHeight, dpr = window.devicePixelRatio || 1;
    cv.width = W * dpr; cv.height = Hh * dpr;
    const g = cv.getContext("2d"); g.scale(dpr, dpr); g.lineJoin = "round";
    const c = Math.cos(rad(st.giro)), s = Math.sin(rad(st.giro)), ca = Math.cos(rad(st.altura)), sa = Math.sin(rad(st.altura));
    const P = ([x, y, z]) => [x * c - y * s, z * ca - (x * s + y * c) * sa], prof = ([x, y, z]) => (x * s + y * c) * ca + z * sa;
    const lx = m.lx, ly = m.ly, fg = m.hz - m.d, topo = m.hz - m.t, X = Math.max(lx, ly) * 0.5 + 0.9 * Math.max(lx, m.hz), Y = m.corrida ? 2.2 * lx : Math.max(lx, ly) * 0.5 + 0.9 * Math.max(ly, m.hz);
    const zb = m.hz + 1.1 * Math.min(lx, ly || lx), F = [];
    const face = (pts, cor, borda, lw, plus) => F.push({ pts: pts.map(P), cor, borda, lw, d: pts.reduce((a, p) => a + prof(p), 0) / pts.length - (plus || 0) });
    // fundo da cava e paredes de trás do bloco de solo, por camada
    const zt = fg;
    m.camadas.forEach((k, i) => {
      const a = Math.max(k.z_topo, zt), b = Math.min(k.z_base === null ? 1e9 : k.z_base, zb); if (b <= a) return;
      const cor = SOLOS[i % SOLOS.length];
      if (s > 0) face([[-X, 0, a], [-X, Y, a], [-X, Y, b], [-X, 0, b]], cor, "#8a6d3b", 0.8); else face([[X, 0, a], [X, Y, a], [X, Y, b], [X, 0, b]], cor, "#8a6d3b", 0.8);
      if (c < 0) face([[-X, Y, a], [X, Y, a], [X, Y, b], [-X, Y, b]], cor, "#8a6d3b", 0.8);
    });
    // terreno acabado
    const ch = m.circular ? null : m.cx / 2;
    if (sa > 0) face([[-X, 0, zt], [X, 0, zt], [X, Y, zt], [-X, Y, zt]], "#e9d9a0", "#8a6d3b", 0.8, -1e3);
    F.sort((a, b) => b.d - a.d);
    // corte da frente (y = 0): camadas, sapata e pilar em vermelho, como no GEO5
    const C = [], ret = (x0, x1, z0, z1, cor, borda, lw) => C.push({ pts: [[x0, 0, z0], [x1, 0, z0], [x1, 0, z1], [x0, 0, z1]].map(P), cor, borda, lw });
    m.camadas.forEach((k, i) => { const a = Math.max(k.z_topo, zt), b = Math.min(k.z_base === null ? 1e9 : k.z_base, zb); if (b > a) ret(-X, X, a, b, SOLOS[i % SOLOS.length], "#8a6d3b", 0.8); });
    if (fg > 0) C.push({ linha: [[-X, 0, 0], [X, 0, 0]].map(P), borda: "#2e7d32", lw: 1.4, tr: [6, 4] });
    if (m.na !== null && m.na < zb) C.push({ linha: [[-X, 0, m.na], [X, 0, m.na]].map(P), borda: "#1565c0", lw: 1.8 });
    const px = m.px || 0, h0 = Math.min(0, zt) - 0.35 * Math.max(lx, m.d), col = (m.cx || m.lx * 0.2) / 2, S = [];
    // sapata e pilar inteiros, à frente do corte (metade de trás fica dentro do solo)
    const caixa = (x0, x1, y0, y1, z0, z1, claro) => {
      const q = []; const f = (pts, cor) => q.push({ pts: pts.map(P), cor, borda: "#5d1049", lw: 1.1, d: pts.reduce((a, p) => a + prof(p), 0) / 4 });
      f(s < 0 ? [[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]] : [[x0, y0, z0], [x0, y1, z0], [x0, y1, z1], [x0, y0, z1]], "#a9acb2");
      f(c > 0 ? [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]] : [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], claro);
      if (sa >= 0) f([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]], "#dcdee2"); else f([[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], "#8f9299");
      q.sort((a, b) => b.d - a.d); S.push(...q);
    };
    const cil = (x, r, z0, z1, claro) => {
      const n = 40, q = [];
      for (let i = 0; i < n; i++) {
        const a = 2 * Math.PI * i / n, b = 2 * Math.PI * (i + 1) / n, p = (t, z) => [x + r * Math.cos(t), r * Math.sin(t), z], md = (a + b) / 2;
        if (Math.cos(md) * s + Math.sin(md) * c > 0) continue;
        const v = Math.round(150 + 55 * Math.abs(Math.cos(md - 0.9)));
        q.push({ pts: [p(a, z0), p(b, z0), p(b, z1), p(a, z1)].map(P), cor: `rgb(${v},${v},${v + 4})`, borda: `rgb(${v},${v},${v + 4})`, lw: 0.6 });
      }
      const tampa = []; for (let i = 0; i < n; i++) tampa.push(P([x + r * Math.cos(2 * Math.PI * i / n), r * Math.sin(2 * Math.PI * i / n), sa >= 0 ? z0 : z1]));
      q.push({ pts: tampa, cor: "#dcdee2", borda: "#5d1049", lw: 1.1 }); S.push(...q);
    };
    if (m.circular) { cil(0, lx / 2, topo, m.hz, "#c0c3c9"); cil(0, m.dc / 2, h0, topo, "#c0c3c9"); }
    else {
      const y0 = m.corrida ? -0.35 * lx : -ly / 2, y1 = m.corrida ? Y : ly / 2, py = m.py || 0;
      caixa(-lx / 2, lx / 2, y0, y1, topo, m.hz, "#c0c3c9");
      caixa(px - col, px + col, m.corrida ? y0 : py - m.cy / 2, m.corrida ? y1 : py + m.cy / 2, h0, topo, "#c0c3c9");
    }
    const tudo = [...F, ...(c >= 0 ? [...C, ...S] : [...S, ...C])];
    const todos = tudo.flatMap((q) => q.pts || q.linha), xs = todos.map((p) => p[0]), ys = todos.map((p) => p[1]);
    const [ax, bx, ay, by] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const k = st.zoom * Math.min((W - 24) / (bx - ax), (Hh - 24) / (by - ay)), Q = ([x, y]) => [W / 2 + (x - (ax + bx) / 2) * k, Hh / 2 + (y - (ay + by) / 2) * k];
    for (const q of tudo) {
      g.beginPath(); (q.pts || q.linha).forEach((p, i) => { const [x, y] = Q(p); i ? g.lineTo(x, y) : g.moveTo(x, y); });
      g.setLineDash(q.tr || []);
      if (q.pts) { g.closePath(); g.fillStyle = q.cor; g.fill(); }
      g.strokeStyle = q.borda; g.lineWidth = q.lw; g.stroke();
    }
    g.setLineDash([]); g.strokeStyle = g.fillStyle = "#111"; g.lineWidth = 1.5; g.font = "12px Segoe UI, Arial";
    const o = [px, m.corrida ? -0.35 * lx : (m.py || 0), h0], cs = 0.45 * Math.max(lx, m.d);
    for (const [v, n] of [[[cs, 0, 0], "+x"], [[0, -cs, 0], "+y"]]) seta(g, Q(P(o)), Q(P([o[0] + v[0], o[1] + v[1], o[2]])), n);
    g.strokeStyle = g.fillStyle = "#b71c1c"; g.lineWidth = 2; seta(g, Q(P([o[0], m.corrida ? o[1] : o[1], h0 - cs])), Q(P(o)), "", "N");
  }

  function seta(g, a, b, n, n0) {
    const t = Math.atan2(b[1] - a[1], b[0] - a[0]);
    g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke();
    g.beginPath(); g.moveTo(...b); g.lineTo(b[0] - 9 * Math.cos(t - 0.4), b[1] - 9 * Math.sin(t - 0.4)); g.lineTo(b[0] - 9 * Math.cos(t + 0.4), b[1] - 9 * Math.sin(t + 0.4)); g.fill();
    if (n) g.fillText(n, b[0] + 5, b[1] + 4); if (n0) g.fillText(n0, a[0] + 6, a[1] + 10);
  }
  window.Vista3D = { desenhar, SOLOS };
})();
