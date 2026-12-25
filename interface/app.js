"use strict";
const $ = (id) => document.getElementById(id), br = Desenho.br, esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const TIPOS = {
  centrica: ["Sapata isolada centrada (centric spread footing)", ["x", "y", "cx", "cy"]], excentrica: ["Sapata isolada excêntrica (eccentric spread footing)", ["x", "y", "cx", "cy", "px", "py"]],
  corrida: ["Sapata corrida (strip footing)", ["x", "cx", "L"]], circular: ["Sapata circular (circular spread footing)", ["D", "dc"]] };
const ROT = { L: "Comprimento da sapata corrida, Spread footing length (m)", x: "x: comprimento da sapata (m)", y: "y: largura da sapata (m)", cx: "c<sub>x</sub>: pilar na direção x (m)", cy: "c<sub>y</sub>: pilar na direção y (m)", px: "p<sub>x</sub>: afastamento do pilar em x (m)", py: "p<sub>y</sub>: afastamento do pilar em y (m)", D: "D: diâmetro da sapata (m)", dc: "d<sub>c</sub>: diâmetro do pilar (m)" };
const FIG = {
  centrica: '<rect x="14" y="8" width="52" height="40" fill="#dcdee2" stroke="#7b1fa2"/><rect x="33" y="21" width="14" height="14" fill="#fff" stroke="#7b1fa2"/>', excentrica: '<rect x="14" y="8" width="52" height="40" fill="#dcdee2" stroke="#7b1fa2"/><rect x="16" y="21" width="14" height="14" fill="#fff" stroke="#7b1fa2"/>',
  corrida: '<path d="M14 0v56M66 0v56" stroke="#7b1fa2" fill="none"/><rect x="14" y="0" width="52" height="56" fill="#dcdee2"/><rect x="33" y="0" width="14" height="56" fill="#fff" stroke="#7b1fa2"/>', circular: '<circle cx="40" cy="28" r="24" fill="#dcdee2" stroke="#7b1fa2"/><circle cx="40" cy="28" r="7" fill="#fff" stroke="#7b1fa2"/>' };
const CAMPOS = { "": ["nome", "obra", "autor", "metodo", "horizontal", "recalque", "analise_para", "na"], fundacao: ["hz", "d", "t", "s1", "s2", "gama1"], material: ["gama", "fck", "fyk"],
  criterios: ["SFv", "SFh", "e_adm", "psi", "a", "phi", "Nk", "geostatica", "s_adm"], armadura: ["dimensionar", "gama_f", "cob", "fi_x", "n_x", "fi_y", "n_y"] };
let caso = null, ultimo = null, pedido = 0, relogio = null;

const mostrar = (v) => v === null || v === undefined ? "" : typeof v === "number" ? String(v).replace(".", ",") : v;
const valor = (e) => e.type === "checkbox" ? e.checked : e.value;
const numero = (v) => { const x = parseFloat(String(v ?? "").replace(",", ".")); return Number.isFinite(x) ? x : null; };

function campo(id, obj, chave) {
  const e = $("f_" + id); if (!e) return;
  if (e.type === "checkbox") e.checked = !!obj[chave]; else e.value = mostrar(obj[chave]);
  const f = () => { obj[chave] = valor(e); mudou(); };
  e.oninput = f; e.onchange = f;
}

function abrirCaso(c) {
  caso = JSON.parse(JSON.stringify(c));
  for (const k of ["fundacao", "geometria", "material", "criterios", "armadura"]) caso[k] = caso[k] || {};
  for (const k of ["cpts", "camadas", "cargas"]) caso[k] = caso[k] || [];
  caso.cpts.forEach((x) => { if (Array.isArray(x.pontos)) x.pontos = x.pontos.map((p) => p.map(mostrar).join(" ")).join("\n"); });
  montar();
}

function montar() {
  montarCpts(); montarCamadas(); montarCargas(); montarTipo(); opcoesCpt();
  for (const [g, ks] of Object.entries(CAMPOS)) ks.forEach((k) => campo(k, g ? caso[g] : caso, k));
  campo("tempo", caso.criterios, "t"); mudou();
}

function opcoesCpt() {
  const s = $("f_analise_para"), v = caso.analise_para || "critico";
  s.innerHTML = '<option value="critico">o de maior aproveitamento (highest utilisation)</option><option value="media">a média dos ensaios (average from all tests)</option>' + caso.cpts.map((c) => `<option>${esc(c.nome)}</option>`).join("");
  s.value = v; if (s.value !== v) { s.value = "critico"; caso.analise_para = "critico"; }
}

function montarCpts() {
  $("cpts").innerHTML = caso.cpts.map((c, i) => `<div class="cpt"><div class="campos"><label>Nome do ensaio<input type="text" data-i="${i}" data-k="nome" value="${esc(c.nome)}"></label>
    <label>d<sub>h</sub>: boca acima do terreno original (m)<input type="text" inputmode="decimal" data-i="${i}" data-k="dh" value="${esc(mostrar(c.dh || 0))}"><span class="dica">Vertical offset of the origin.</span></label></div>
    <label>Leituras: profundidade, q<sub>c</sub>, f<sub>s</sub><textarea rows="8" data-i="${i}" data-k="pontos" spellcheck="false">${esc(c.pontos)}</textarea></label>
    <button data-arq="${i}">Abrir arquivo de texto</button> ${caso.cpts.length > 1 ? `<button data-tira="${i}">Remover ensaio</button>` : ""}</div>`).join("");
  $("cpts").querySelectorAll("[data-k]").forEach((e) => e.addEventListener("input", () => { caso.cpts[e.dataset.i][e.dataset.k] = e.value; if (e.dataset.k === "nome") opcoesCpt(); mudou(); }));
  $("cpts").querySelectorAll("[data-tira]").forEach((b) => b.onclick = () => { caso.cpts.splice(+b.dataset.tira, 1); montarCpts(); opcoesCpt(); mudou(); });
  $("cpts").querySelectorAll("[data-arq]").forEach((b) => b.onclick = () => {
    const f = document.createElement("input"); f.type = "file"; f.accept = ".txt,.csv,.dat";
    f.onchange = async () => { if (f.files[0]) { caso.cpts[+b.dataset.arq].pontos = await f.files[0].text(); montarCpts(); mudou(); } }; f.click();
  });
}

// planilha .xlsx: o servidor lê e devolve um ensaio por aba preenchida
async function importarPlanilha(arq) {
  const av = $("aviso-planilha"), diz = (t, c) => { av.textContent = t; av.className = c; };
  try {
    const b64 = await new Promise((ok, falha) => { const l = new FileReader(); l.onload = () => ok(l.result.split(",")[1] || ""); l.onerror = () => falha(l.error); l.readAsDataURL(arq); });
    const es = (await api("/api/ler_planilha", { arquivo: b64 })).ensaios;
    if (!confirm(`Trocar os ensaios que estão na tela pelos ${es.length} da planilha (${es.map((e) => e.nome).join(", ")})?`)) return;
    caso.cpts = es.map((e) => ({ nome: e.nome, dh: e.dh, pontos: e.pontos.map((p) => p.map(mostrar).join("\t")).join("\n") })); montarCpts(); opcoesCpt(); mudou();
    diz("Importado: " + es.map((e) => `${e.nome} (${e.pontos.length} leituras)`).join(", ") + ".", "ok");
  } catch (e) { diz(e.message, "nok"); }
}

function tabela(id, lista, cols, minimo) {
  const tb = $(id).tBodies[0];
  tb.innerHTML = lista.map((l, i) => "<tr>" + cols.map(([k, t]) => `<td>${t === "tipo" ? `<select data-i="${i}" data-k="tipo"><option value="projeto">projeto (Design)</option><option value="servico">serviço (Service)</option></select>`
    : `<input type="text" ${t === "n" ? 'inputmode="decimal"' : ""} aria-label="${k}" data-i="${i}" data-k="${k}" value="${esc(mostrar(l[k]))}" ${k === "espessura" && i === lista.length - 1 ? 'placeholder="sem fim"' : ""}>`}</td>`).join("") + `<td>${lista.length > minimo ? `<button data-tira="${i}" title="Remover">×</button>` : ""}</td></tr>`).join("");
  tb.querySelectorAll("[data-k]").forEach((e) => { if (e.tagName === "SELECT") e.value = lista[e.dataset.i].tipo || "projeto"; e.addEventListener("input", () => { lista[e.dataset.i][e.dataset.k] = e.value; mudou(); }); });
  tb.querySelectorAll("[data-tira]").forEach((b) => b.onclick = () => { lista.splice(+b.dataset.tira, 1); tabela(id, lista, cols, minimo); mudou(); });
}
const montarCamadas = () => tabela("camadas", caso.camadas, [["nome"], ["espessura", "n"], ["gamma", "n"], ["gamma_sat", "n"]], 1);
const montarCargas = () => tabela("cargas", caso.cargas, [["nome"], ["tipo", "tipo"], ["N", "n"], ["Mx", "n"], ["My", "n"], ["Hx", "n"], ["Hy", "n"]], 1);

function montarTipo() {
  $("tipos").innerHTML = Object.keys(TIPOS).map((k) => `<button data-tipo="${k}" class="${caso.fundacao.tipo === k ? "ativa" : ""}" title="${TIPOS[k][0]}" aria-label="${TIPOS[k][0]}"><svg viewBox="0 0 80 56">${FIG[k]}</svg></button>`).join("");
  $("tipos").querySelectorAll("button").forEach((b) => b.onclick = () => {
    const g = caso.geometria, novo = b.dataset.tipo, L = numero(g.x) || numero(g.D), p = numero(g.cx) || numero(g.dc);
    const base = { x: L, y: L, cx: p, cy: p, px: 0, py: 0, D: L, dc: p, L: g.L || "" };
    for (const k of TIPOS[novo][1]) if (g[k] === undefined || g[k] === "") g[k] = base[k];
    caso.fundacao.tipo = novo; if (novo === "circular") caso.armadura.dimensionar = false; montar();
  });
  const t = TIPOS[caso.fundacao.tipo]; $("tipo-nome").textContent = t ? t[0] : "";
  $("campos-geo").innerHTML = (t ? t[1] : []).map((k) => `<label>${k === "x" && caso.fundacao.tipo === "corrida" ? "x: largura da sapata (m)" : ROT[k]}<input id="f_${k}" type="text" inputmode="decimal"></label>`).join("");
  (t ? t[1] : []).forEach((k) => campo(k, caso.geometria, k));
}

function visiveis() {
  const s2 = numero(caso.fundacao.s2) > 0, ver = { drenado: caso.horizontal === "drenado", nao_drenado: caso.horizontal !== "drenado", phi: caso.metodo === "schmertmann" || s2, skempton: caso.metodo === "skempton",
    recalque: !!caso.recalque, armadura: !!caso.armadura.dimensionar, ay: caso.fundacao.tipo !== "corrida" };
  document.querySelectorAll("[data-se]").forEach((e) => { e.hidden = !ver[e.dataset.se]; });
}

async function api(u, corpo) {
  const r = await fetch(u, corpo ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) } : undefined), j = await r.json();
  if (!r.ok) throw new Error(j.erro || "Falha no programa"); return j;
}

function mudou() { visiveis(); clearTimeout(relogio); relogio = setTimeout(calcular, 250); }

async function calcular() {
  const n = ++pedido;
  try {
    const r = await api("/api/calcular", { caso }); if (n !== pedido) return;
    ultimo = r; $("erro").hidden = true; desenhar(); resultado(r);
  } catch (e) { if (n === pedido) { $("erro").textContent = e.message; $("erro").hidden = false; $("veredito").textContent = ""; $("resultado").innerHTML = "<p class='dica'>O resultado aparece quando os dados estiverem completos.</p>"; } }
}

function desenhar() {
  if (!ultimo) return; const m = ultimo.modelo, r = ultimo.critico;
  Vista3D.desenhar($("v3d"), m); Desenho.corte($("corte"), m, ultimo.cpts, r); Desenho.planta($("planta"), m, r);
}
window.addEventListener("resize", desenhar);

function resultado(r) {
  $("veredito").innerHTML = r.ok ? '<span class="ok">atende</span>' : '<span class="nok">não atende</span>';
  const l = (a, b, c, ok) => `<tr><td>${a}</td><td>${b}</td><td>${c}</td><td>${ok === undefined ? "" : ok ? '<span class="ok">atende</span>' : '<span class="nok">não atende</span>'}</td></tr>`, v = r.verificacoes, k = r.exigido, c = r.critico;
  const fs = (x) => x === null ? "sem força H" : br(x);
  let h = "<table><thead><tr><th>Verificação</th><th>calculado</th><th>exigido</th><th></th></tr></thead><tbody>" + l("Excentricidade", br(r.exc, 3), "≤ " + br(k.e_adm, 3), v.excentricidade);
  if (c) h += l("Capacidade vertical, FS = R<sub>d</sub>/σ", br(c.FS), "≥ " + br(k.SFv), v.vertical) + l("Capacidade horizontal, FS = R<sub>dh</sub>/H", fs(r.FSh), "≥ " + br(k.SFh), v.horizontal);
  if (r.recalque !== null) h += l("Recalque (mm)", br(r.recalque, 1), k.s_adm ? "≤ " + br(k.s_adm, 1) : "sem limite dado", k.s_adm ? v.recalque : undefined);
  const a = r.armadura;
  if (a) {
    for (const e of ["x", "y"]) if (a[e] && a[e].n) h += l(`Armadura ${e}: ${br(a[e].n, 0)} φ ${mostrar(a[e].fi)} mm`, br(a[e].As_efe) + " cm²", "≥ " + br(a[e].As_req) + " cm²", a[e].ok);
    if (a.puncao && a.puncao.contorno) h += l("Punção, τ<sub>Sd</sub> (kPa)", br(a.puncao.contorno.tau, 0), "≤ " + br(a.puncao.contorno.rd, 0), a.puncao.ok);
    if (a.cortante) h += l("Cortante, V<sub>Sd</sub> (kN/m)", br(a.cortante.V, 1), "≤ " + br(a.cortante.Vrd, 1), a.cortante.ok);
  }
  h += "</tbody></table>";
  if (c) h += `<p class="dica">Carga crítica ${esc(c.carga)}, ensaio ${esc(c.cpt)}: V = ${br(c.V, 1)} kN, σ = ${br(c.sigma, 1)} kPa, R<sub>d</sub> = ${br(c.Rd, 1)} kPa, b<sub>ef</sub> = ${br(c.bef)} m, q<sub>c</sub> médio = ${br(c.qc / 1000)} MPa.</p>`;
  $("resultado").innerHTML = h + r.avisos.map((x) => `<p class="aviso">${esc(x)}</p>`).join("");
}

async function rodar(geo5) {
  const bs = [$("so-memoria"), $("com-geo5")], msg = $("msg-rodar"); $("arquivos").innerHTML = $("comparacao").innerHTML = "";
  try { await api("/api/executar", { caso, geo5 }); } catch (e) { msg.innerHTML = `<span class="nok">${esc(e.message)}</span>`; return; }
  bs.forEach((b) => b.disabled = true); $("log").hidden = false;
  const olhar = async () => {
    let s; try { s = await api("/api/estado"); } catch { msg.textContent = "Sem resposta do programa. A janela preta ainda está aberta?"; bs.forEach((b) => b.disabled = false); return; }
    $("log").textContent = s.log.join("\n"); $("log").scrollTop = 1e9;
    if (s.rodando) { msg.textContent = geo5 ? "Calculando. O GEO5 está sendo operado; não use o teclado nem o mouse." : "Calculando…"; setTimeout(olhar, 700); return; }
    bs.forEach((b) => b.disabled = false);
    if (s.erro) { msg.innerHTML = `<span class="nok">${esc(s.erro)}</span>`; return; }
    const r = s.resultado; msg.innerHTML = r.ok ? '<span class="ok">Pronto. A sapata atende a todas as verificações.</span>' : '<span class="nok">Pronto. A sapata não atende a todas as verificações.</span>';
    $("arquivos").innerHTML = Object.entries(r.arquivos).map(([k, u]) => `<a href="${esc(u)}" target="_blank">Memória em ${k.toUpperCase()}</a>`).join(" · ") + `<p class="dica">Pasta: ${esc(r.pasta)}</p>`;
    if (r.comparacao) $("comparacao").innerHTML = `<table><thead><tr><th>Grandeza</th><th>este cálculo</th><th>GEO5</th><th>diferença</th></tr></thead><tbody>` + r.comparacao.linhas.map((x) => `<tr><td>${esc(x.nome)}</td><td>${br(x.app, x.casas)}</td><td>${br(x.geo5, x.casas)}</td><td>${br(x.dif, 1)} %</td></tr>`).join("") + "</tbody></table>" + `<p>${r.comparacao.confere ? '<span class="ok">Os dois cálculos conferem.</span>' : '<span class="nok">Há diferença acima da tolerância.</span>'}</p>`;
  };
  olhar();
}

document.querySelectorAll("#abas button").forEach((b) => b.onclick = () => {
  document.querySelectorAll("#abas button").forEach((x) => x.classList.toggle("ativa", x === b));
  document.querySelectorAll(".aba").forEach((x) => { x.hidden = x.id !== "aba-" + b.dataset.aba; });
});
$("importar-planilha").onclick = () => $("arq-planilha").click(); $("arq-planilha").onchange = async (e) => { const f = e.target.files[0]; if (f) await importarPlanilha(f); e.target.value = ""; };
$("mais-cpt").onclick = () => { let n = caso.cpts.length + 1; while (caso.cpts.some((c) => c.nome === `CPT-0${n}`)) n++; caso.cpts.push({ nome: `CPT-0${n}`, dh: 0, pontos: "" }); montarCpts(); opcoesCpt(); mudou(); };
$("mais-camada").onclick = () => { caso.camadas.push({ nome: `Camada ${caso.camadas.length + 1}` }); montarCamadas(); mudou(); };
$("mais-carga").onclick = () => { caso.cargas.push({ nome: `Carga ${caso.cargas.length + 1}`, tipo: "projeto", Mx: 0, My: 0, Hx: 0, Hy: 0 }); montarCargas(); mudou(); };
$("so-memoria").onclick = () => rodar(false); $("com-geo5").onclick = () => rodar(true);
$("salvar").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(caso, null, 1)], { type: "application/json" })); a.download = (caso.nome || "sapata").replace(/[^\p{L}\p{N}_-]+/gu, "_") + ".json"; a.click(); URL.revokeObjectURL(a.href); };
$("abrir").onclick = () => $("arquivo").click();
$("arquivo").onchange = async (e) => { try { abrirCaso(JSON.parse(await e.target.files[0].text())); } catch { $("erro").textContent = "Não consegui ler esse arquivo. Escolha um caso salvo por este programa (.json)."; $("erro").hidden = false; } e.target.value = ""; };
api("/api/exemplos").then((l) => { $("exemplo").innerHTML = l.map((x, i) => `<option value="${i}">${esc(x.nome)}</option>`).join(""); $("exemplo").onchange = (e) => abrirCaso(l[+e.target.value].caso); if (l.length) abrirCaso(l[0].caso); });
