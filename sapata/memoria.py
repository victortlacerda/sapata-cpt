"""Memória de cálculo da sapata por CPT (ABNT): dados, critérios, passo a passo, armadura e conferência no GEO5."""
from __future__ import annotations

import math
import time
from pathlib import Path


from .caso import GAMMA_W, GEOSTATICA, METODOS, ROTULOS, TIPOS
from .croquis import br
from .documento import Documento, para_docx, para_html, para_latex, para_pdf

REFS = [
    "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6118**: projeto de estruturas de concreto. Rio de Janeiro: ABNT, 2023.",
    "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6122**: projeto e execução de fundações. Rio de Janeiro: ABNT, 2022.",
    "BRIAUD, J. L.; MIRAN, J. **The cone penetrometer test**. Washington, DC: Federal Highway Administration, 1992. (Report FHWA-SA-91-043).",
    "CHEN, W. F.; DUAN, L. (ed.). **Bridge engineering handbook**. Boca Raton: CRC Press, 1999.",
    "FINE SPOL. S R. O. **GEO5 2024**: online help. Praha: Fine, 2024. Disponível em: https://www.finesoftware.eu/help/geo5/en/."]
REF_REC = ["SCHMERTMANN, J. H. Static cone to compute static settlement over sand. **Journal of the Soil Mechanics and Foundations Division**, New York, v. 96, n. 3, p. 1011-1043, 1970.",
           "SCHMERTMANN, J. H.; HARTMAN, J. P.; BROWN, P. R. Improved strain influence factor diagrams. **Journal of the Geotechnical Engineering Division**, New York, v. 104, n. 8, p. 1131-1135, 1978."]
REF_SK = ["PECK, R. B.; HANSON, W. E.; THORNBURN, T. H. **Foundation engineering**. 2. ed. New York: Wiley, 1974."]


def tx(v, casas=2):
    """Número para dentro de equação (vírgula sem espaço)."""
    return f"{v:.{casas}f}".replace(".", "{,}")


def ok(b):
    return "atende" if b else "não atende"


def fsx(v):
    return "sem força H" if math.isinf(v) else br(v)


def _capacidade(d, c, r):
    v, f, k = r["cv"], c["fundacao"], c["criterios"]
    s = v["sol"]
    b, l, dd = s["bef"], s["lef"], f["d"]
    corr = f["tipo"] == "corrida"
    bl = 0.0 if corr else b / l
    d.h(2, "Capacidade de carga")
    d.p(f"Método de {METODOS[c['metodo']]}, carga {v['carga']}, ensaio {v['cpt']}. As médias de qc são tomadas no perfil medido, com reta entre as leituras.")
    inc = ""
    if v["b_incl"] != 1 or v["g_incl"] != 1:
        d.eq(rf"b_i=(1-\eta\,\tan\varphi)^2={tx(v['b_incl'], 3)}\qquad g_i=(1-\tan\beta)^2={tx(v['g_incl'], 3)}")
        inc = rf"\cdot{tx(v['b_incl'], 3)}\cdot{tx(v['g_incl'], 3)}"
    if c["metodo"] == "meyerhof":
        d.eq(r"R_d=q_c\,\frac{b_{ef}}{40}\left(C_{w1}+C_{w2}\,\frac{d}{b_{ef}}\right)R_i")
        d.p("A fórmula foi escrita em pés; em metros, o divisor 40 vira 40 × 0,3048 = 12,192.")
        d.lista([f"qc = {br(v['qc'] / 1000)} MPa: média de {br(f['hz'])} m a {br(f['hz'] + 1.5 * b)} m de profundidade (1,5·bef abaixo da base).",
                 "Sem nível d'água: Cw1 = Cw2 = 1." if math.isinf(v["hg"]) else f"Nível d'água a {br(v['hg'])} m do terreno acabado: Cw1 = {br(v['Cw1'], 3)} e Cw2 = {br(v['Cw2'], 3)}, interpolados entre 0,5 e 1.",
                 f"H/V = {br(s['HV'], 3)} e d/bef = {br(v['db'])}: fator de inclinação Ri = {br(v['Ri'], 3)}, interpolado na tabela do método."])
        d.eq(rf"R_d={tx(v['qc'], 0)}\cdot\frac{{{tx(b, 3)}}}{{12{{,}}192}}\left({tx(v['Cw1'], 3)}+{tx(v['Cw2'], 3)}\cdot{tx(v['db'], 3)}\right)\cdot{tx(v['Ri'], 3)}{inc}={tx(v['Rd'])}\ kPa")
        return
    d.eq(rf"q_c=\sqrt{{q_{{c1}}\,q_{{c2}}}}=\sqrt{{{tx(v['qc1'] / 1000)}\cdot{tx(v['qc2'] / 1000)}}}={tx(v['qc'] / 1000)}\ MPa")
    d.p(f"qc1 é a média da base até 0,5·bef ({br(f['hz'])} a {br(f['hz'] + .5 * b)} m) e qc2, de 0,5·bef a 1,5·bef ({br(f['hz'] + .5 * b)} a {br(f['hz'] + 1.5 * b)} m). O peso específico na base é γ = {br(v['gama'])} kN/m³ e a tensão efetiva na base, contada do terreno acabado, é q0 = {br(v['q0'])} kPa.")
    if c["metodo"] == "schmertmann":
        d.eq(rf"N_q=N_\gamma=1{{,}}25\,\frac{{q_c}}{{95{{,}}76}}=1{{,}}25\cdot\frac{{{tx(v['qc'], 0)}}}{{95{{,}}76}}={tx(v['N'])}")
        d.p(f"O divisor 95,76 kPa converte qc para tsf, a unidade do método. Fatores com φ = {br(k['phi'], 1)}° e m = {br(v['m'], 3)}:")
        d.tab(["Fator", "Expressão", "Termo q", "Termo γ"],
              [["Inclinação da carga, i", "(1 − H/V)^m; (1 − H/V)^(m+1)", br(v["iq"], 3), br(v["ig"], 3)], ["Forma, s", "1 + (bef/lef)·tan φ; 1 − 0,4·bef/lef", br(v["sq"], 3), br(v["sg"], 3)],
               ["Profundidade, d", "1 + 2·tan φ·(1 − sen φ)²·d/bef", br(v["dq"], 3), "–"], ["Base inclinada, b", "(1 − η·tan φ)²", br(v["b_incl"], 3), br(v["b_incl"], 3)],
               ["Terreno inclinado, g", "(1 − tan β)²", br(v["g_incl"], 3), br(v["g_incl"], 3)], ["Produto, K", "", br(v["Kq"], 3), br(v["Kg"], 3)]], titulo="Fatores de correção")
        d.eq(r"R_d=K_q\,q_0\,N_q+\frac{1}{2}\,K_\gamma\,\gamma\,b_{ef}\,N_\gamma")
        d.eq(rf"R_d={tx(v['Kq'], 3)}\cdot{tx(v['q0'])}\cdot{tx(v['N'])}+\frac{{1}}{{2}}\cdot{tx(v['Kg'], 3)}\cdot{tx(v['gama'])}\cdot{tx(b, 3)}\cdot{tx(v['N'])}={tx(v['Rd'])}\ kPa")
        return
    d.eq(rf"S_u=\frac{{q_c-\sigma_{{v0}}}}{{N_k}}=\frac{{{tx(v['qc'], 0)}-{tx(v['sv0'])}}}{{{tx(k['Nk'])}}}={tx(v['Su'])}\ kPa")
    d.p(f"σv0 é a média das tensões verticais efetivas na base e a 1,5·bef abaixo dela. Nc = {br(v['Nc'], 3)}, das curvas de Skempton para d/bef = {br(v['db'])} e bef/lef = {br(bl)}.")
    d.eq(rf"K_c=1-1{{,}}3\,\frac{{H}}{{V}}={tx(v['Kc'], 3)}")
    d.eq(rf"R_d=K_c\,N_c\,S_u+q_0={tx(v['Kc'], 3)}\cdot{tx(v['Nc'], 3)}\cdot{tx(v['Su'])}{inc}+{tx(v['q0'])}={tx(v['Rd'])}\ kPa")


def _recalque(d, c, r, figs):
    q = r["cr"]
    d.h(1, "Recalque")
    d.p(f"Método de Schmertmann, com a carga de serviço {q['carga']} e o ensaio {q['cpt']}.")
    d.eq(r"s=C_1\,C_2\,\sigma_{ol}\sum\frac{I_{zi}\,h_i}{\chi\,q_{ci}}")
    if q["sol"] <= 0:
        d.p("A tensão de serviço não passa da tensão geostática na base: o recalque calculado é zero.")
        return
    d.p(f"A tensão de contato em serviço é {br(q['sigma'])} kPa. A tensão geostática na base, {GEOSTATICA[c['criterios']['geostatica']].split(' (')[0]}, é {br(q['s_or'])} kPa.")
    d.eq(rf"\sigma_{{ol}}={tx(q['sigma'])}-{tx(q['s_or'])}={tx(q['sol'])}\ kPa")
    d.eq(rf"C_1=1-0{{,}}5\,\frac{{\sigma_{{or}}}}{{\sigma_{{ol}}}}={tx(q['C1'], 3)}\geq 0{{,}}5\qquad C_2=1+0{{,}}2\,\log\frac{{{tx(q['t'])}}}{{0{{,}}1}}={tx(q['C2'], 3)}")
    d.p(f"O fator de influência tem dois diagramas: o da sapata quadrada, com pico em bef/2 = {br(q['b'] / 2)} m, e o da sapata corrida, com pico em bef = {br(q['b'])} m abaixo da base. Os picos são:")
    d.eq(rf"I_{{zp1}}=0{{,}}5+0{{,}}1\sqrt{{\frac{{\sigma_{{ol}}}}{{\sigma_{{zp1}}}}}}=0{{,}}5+0{{,}}1\sqrt{{\frac{{{tx(q['sol'])}}}{{{tx(q['szp1'])}}}}}={tx(q['Izp1'], 3)}\qquad I_{{zp2}}=0{{,}}5+0{{,}}1\sqrt{{\frac{{{tx(q['sol'])}}}{{{tx(q['szp2'])}}}}}={tx(q['Izp2'], 3)}")
    d.p("O diagrama da quadrada parte de 0,1 e termina em 2·bef; o da corrida parte de 0,2 e termina em 4·bef. "
        + (f"Com lef/bef = {br(q['l'] / q['b'], 1)}, de 10 para cima, vale o segundo" if q["lb"] >= 10 else f"Para lef/bef = {br(q['lb'])}, Iz é interpolado entre os dois em cada profundidade") + f", e o fator de forma é χ = {br(q['chi'], 3)}. A soma vai até {br(q['zf'])} m abaixo da base.")
    d.img(figs.get("recalque"), "Fator de influência e recalque acumulado com a profundidade")
    ft = q["fatias"]
    n = 12
    if len(ft) <= n:
        lin = [[f"{br(x['z0'])} a {br(x['z1'])}", br(x["h"], 3), br(x["Iz"], 3), br(x["qc"] / 1000), f"{x['parcela'] * 1e6:.2f}".replace(".", ",")] for x in ft]
        nota = "Profundidades abaixo da base."
    else:                                       # muitas leituras: agrupa em faixas, somando as parcelas
        lin, dz = [], q["zf"] / n
        for i in range(n):
            g = [x for x in ft if i * dz <= (x["z0"] + x["z1"]) / 2 < (i + 1) * dz]
            if g:
                h = sum(x["h"] for x in g)
                lin.append([f"{br(g[0]['z0'])} a {br(g[-1]['z1'])}", br(h, 3), br(sum(x["Iz"] * x["h"] for x in g) / h, 3), br(sum(x["qc"] * x["h"] for x in g) / h / 1000), f"{sum(x['parcela'] for x in g) * 1e6:.2f}".replace(".", ",")])
        nota = f"Profundidades abaixo da base. O cálculo usa os {len(ft)} trechos entre leituras; a tabela os reúne em faixas, com Iz e qc médios."
    d.tab(["Trecho (m)", "h (m)", "Iz", "qc (MPa)", "Iz·h/(χ·qc) (10⁻⁶ m/kPa)"], lin, nota, "Soma das parcelas do recalque")
    d.eq(rf"s={tx(q['C1'], 3)}\cdot{tx(q['C2'], 3)}\cdot{tx(q['sol'])}\cdot{tx(q['soma'] * 1e6)}\cdot 10^{{-6}}={tx(q['s'] * 1000, 1)}\ mm")
    a = c["criterios"]["s_adm"]
    d.p(f"Admissível {br(a, 1)} mm: **{ok(q['s'] * 1000 <= a)}**." if a else "O recalque admissível não foi informado; o valor fica para avaliação do projetista.")


def _armadura(d, c, r, figs):
    a, m, e = r["armadura"], c["material"], c["armadura"]
    d.h(1, "Armadura e punção")
    d.p(f"NBR 6118:2023, fck = {br(m['fck'], 0)} MPa, fyk = {br(m['fyk'], 0)} MPa, cobrimento de {br(e['cob'], 0)} mm e γf = {br(e['gama_f'])} sobre as cargas de projeto. "
        "A sapata trabalha como balanço a partir da face do pilar, com a tensão de contato descontada do peso da sapata e do reaterro.")
    vs = [v for v in (a["x"], a["y"]) if v]
    if any(v["n"] is None for v in vs):
        d.p("**A altura da sapata é pequena para o momento na face do pilar. Aumente t e calcule de novo.**")
        return
    d.eq(r"x=\frac{d-\sqrt{d^2-\frac{2\,M_d}{b\,\alpha_c\,\eta_c\,f_{cd}}}}{\lambda}\qquad A_s=\frac{\lambda\,x\,b\,\alpha_c\,\eta_c\,f_{cd}}{f_{yd}}")
    d.tab(["Direção", "Balanço (m)", "Md (kN·m)", "d (m)", "As calc. (cm²)", "As mín. (cm²)", "Barras", "Esp. (cm)", "As (cm²)", "Resultado"],
          [[v["eixo"], br(v["balanco"]), br(v["Md"]), br(v["d"], 3), br(v["As"]), br(v["As_min"]), f"{v['n']:.0f} φ {v['fi']:g}".replace(".", ","), br(v["esp"] * 100, 1), br(v["As_efe"]), ok(v["ok"])] for v in vs],
          "As mín. pela taxa da Tabela 17.3 da norma sobre a seção bruta. Espaçamento máximo de 20 cm ou 2·h. Na sapata corrida, valores por metro.", "Armadura inferior")
    d.img(figs.get("armadura"), "Armadura da sapata")
    p = a["puncao"]
    if p:
        d.h(2, "Punção")
        fa = p["face"]
        d.p(f"Altura útil média d = {br(p['d'], 3)} m e taxa ρ = {br(p['rho'] * 100, 3)} %. No contorno do pilar, com toda a carga e os momentos My = {br(fa['My'])} kN·m e Mx = {br(fa['Mx'])} kN·m:")
        d.eq(rf"\tau_{{Sd}}=\frac{{F_{{Sd}}}}{{u_0\,d}}+\sum\frac{{K\,M_{{Sd}}}}{{W_p\,d}}=\frac{{{tx(fa['F'])}}}{{{tx(fa['u'])}\cdot{tx(p['d'], 3)}}}+{tx(fa['tau'] - fa['F'] / fa['u'] / p['d'], 0)}={tx(fa['tau'], 0)}\ kPa\leq\tau_{{Rd2}}=0{{,}}27\,\alpha_v\,f_{{cd}}={tx(fa['rd'], 0)}\ kPa")
        q = p["contorno"]
        if q:
            d.p(f"Os contornos entre 0,5·d e 2·d da face foram verificados, com desconto da reação do solo dentro de cada um. O mais solicitado fica a {br(q['dist'])} m do pilar (u = {br(q['u'])} m, FSd = {br(q['F'])} kN):")
            d.eq(r"\tau_{Rd1}=0{,}13\left(1+\sqrt{\frac{20}{d}}\right)(100\,\rho\,f_{ck})^{1/3}\,\frac{2\,d}{a}")
            d.eq(rf"\tau_{{Sd}}=\frac{{F_{{Sd}}}}{{u\,d}}+\sum\frac{{K\,(M_{{Sd}}+F_{{Sd}}\,e_u)}}{{W_p\,d}}={tx(q['tau'], 0)}\ kPa\leq\tau_{{Rd1}}={tx(q['rd'], 0)}\ kPa")
            d.p("O contorno que passa da borda da sapata fica aberto e vai em linha reta até a borda. A distância eu, do pilar ao centroide do contorno, "
                f"soma o momento FSd·eu ao do pilar, a favor da segurança (aqui eu,x = {br(abs(q['ex']))} m e eu,y = {br(abs(q['ey']))} m)."
                if q["aberto"] else "O contorno fica inteiro dentro da sapata e é centrado no pilar: eu = 0.")
        else:
            d.p("O contorno a 0,5·d da face já sai da sapata: a sapata é rígida e só o contorno do pilar é verificado.")
        d.p(f"Punção sem armadura transversal: **{ok(p['ok'])}**.")
    q = a["cortante"]
    if q:
        d.h(2, "Força cortante")
        d.eq(rf"V_{{Sd}}={tx(q['V'])}\ kN/m\leq V_{{Rd1}}=0{{,}}25\,f_{{ctd}}\,k\,(1{{,}}2+40\,\rho_1)\,d={tx(q['Vrd'])}\ kN/m")
        d.p(f"Seção a uma distância d da face da parede, sem armadura transversal (19.4.1): **{ok(q['ok'])}**.")


def documento(c, r, figs, geo=None, comp=None):
    f, g, s, k, v = c["fundacao"], c["geometria"], r["sapata"], c["criterios"], r["verificacoes"]
    corr = f["tipo"] == "corrida"
    un = "/m" if corr else ""
    d = Documento("Memória de cálculo de sapata a partir de ensaio CPT", c["nome"], {"autor": c["autor"], "obra": c["obra"], "data": time.strftime("%d/%m/%Y"), "natureza": c["nome"]})
    # ---------------------------------------------------------------- 1
    d.h(1, "Objetivo e resultado")
    d.p("Esta memória verifica uma sapata com a resistência do solo medida em ensaio de penetração de cone (CPT): excentricidade, capacidade de carga vertical e horizontal"
        + (", recalque" if c["recalque"] else "") + (", armadura e punção" if r["armadura"] else "") + "." + (" Os valores são por metro de sapata." if corr else ""))
    cv, ch, cr, ex = r["cv"], r["ch"], r["cr"], r["exc"]
    lin = [["Excentricidade", br(max(ex["ex_rel"], ex["ey_rel"], ex["et_rel"]), 3), "≤ " + br(k["e_adm"], 3), ok(v["excentricidade"])]]
    if cv:
        lin += [["Capacidade de carga vertical (FS)", br(cv["FS"]), "≥ " + br(k["SFv"]), ok(v["vertical"])], ["Capacidade de carga horizontal (FS)", fsx(ch["FS"]), "≥ " + br(k["SFh"]), ok(v["horizontal"])]]
    if cr:
        lin.append(["Recalque (mm)", br(cr["s"] * 1000, 1), "≤ " + br(k["s_adm"], 1) if k["s_adm"] else "não informado", ok(v["recalque"]) if k["s_adm"] else "–"])
    if r["armadura"]:
        lin += [["Armadura de flexão", "ver seção de armadura", "NBR 6118", ok(v["armadura"])], ["Cortante" if corr else "Punção", "ver seção de armadura", "NBR 6118", ok(v["puncao"])]]
    d.tab(["Verificação", "Calculado", "Exigido", "Resultado"], lin, titulo="Resumo das verificações")
    d.p("**A sapata atende a todas as verificações.**" if r["ok"] else "**A sapata não atende a todas as verificações; ver os itens marcados na tabela.**")
    for a in r["avisos"]:
        d.p("**Aviso:** " + a)
    # ---------------------------------------------------------------- 2
    d.h(1, "Dados")
    d.h(2, "Sapata")
    d.p(f"{TIPOS[f['tipo']][1]} (no GEO5, {TIPOS[f['tipo']][0]}).")
    d.tab(["Significado", "Campo", "Valor"], [["Profundidade da base desde o terreno original", "hz", br(f["hz"]) + " m"], ["Profundidade da base desde o terreno acabado", "d", br(f["d"]) + " m"], ["Altura da sapata", "t", br(f["t"]) + " m"]]
          + [[ROTULOS[n].rsplit(",", 1)[0], n, br(x) + " m"] for n, x in g.items()] + ([["Inclinação do terreno acabado", "s1", br(f["s1"]) + "°"]] if f["s1"] else []) + ([["Inclinação da base", "s2", br(f["s2"]) + "°"]] if f["s2"] else [])
          + [["Peso específico do reaterro", "γ1", br(f["gama1"]) + " kN/m³"], ["Peso específico do concreto", "γ", br(c["material"]["gama"]) + " kN/m³"]], titulo="Dimensões e pesos")
    d.img(figs.get("corte"), "Corte da sapata")
    d.img(figs.get("3d"), "Vista 3D da sapata e do solo")
    d.h(2, "Solo e nível d'água")
    d.tab(["Camada", "z (m)", "γ (kN/m³)", "γsat (kN/m³)"], [[x["nome"], br(x["z_topo"]) + (" a " + br(x["z_base"]) if math.isfinite(x["z_base"]) else " em diante"), br(x["gamma"]), br(x["gamma_sat"])] for x in c["camadas"]],
          "Profundidades desde o terreno original.", "Camadas de solo")
    d.p("Sem nível d'água." if c["na"] is None else f"Nível d'água a {br(c['na'])} m do terreno original.")
    d.h(2, "Ensaios CPT")
    d.tab(["Ensaio", "Leituras", "Profundidade (m)", "qc mínimo (MPa)", "qc máximo (MPa)"], [[x["nome"], len(x["pontos"]), br(x["pontos"][-1][0]), br(min(p[1] for p in x["pontos"])), br(max(p[1] for p in x["pontos"]))] for x in c["cpts"]], titulo="Ensaios de cone")
    d.img(figs.get("ensaio"), "Resistência de ponta e médias usadas na capacidade de carga")
    d.p({"critico": "Cada ensaio foi calculado e vale o de maior aproveitamento.", "media": "O cálculo usa a média dos ensaios em cada profundidade."}.get(c["analise_para"], f"O cálculo usa o ensaio {c['analise_para']}."))
    d.h(2, "Cargas")
    d.tab(["Carga", "Tipo", f"N (kN{un})", f"Mx (kN·m{un})", f"My (kN·m{un})", f"Hx (kN{un})", f"Hy (kN{un})"], [[q["nome"], "projeto" if q["tipo"] == "projeto" else "serviço"] + [br(q[n]) for n in ("N", "Mx", "My", "Hx", "Hy")] for q in c["cargas"]],
          "Aplicadas no topo da sapata, no eixo do pilar, com os sinais do GEO5.", "Cargas")
    # ---------------------------------------------------------------- 3
    d.h(1, "Critérios")
    d.lista([f"Capacidade de carga vertical por {METODOS[c['metodo']]}, com qc do CPT, e fator de segurança global: Rd/σ ≥ {br(k['SFv'])}.",
             "Tensão de contato uniforme na área efetiva: lados reduzidos de duas vezes a excentricidade.",
             (f"Capacidade horizontal em condição drenada, com ψ = {br(k['psi'], 1)}°" if c["horizontal"] == "drenado" else f"Capacidade horizontal em condição não drenada, com a = {br(k['a'], 1)} kPa") + f" e fator de segurança {br(k['SFh'])}.",
             f"Excentricidade relativa de até {br(k['e_adm'], 3)} em cada direção e na soma vetorial."]
            + (["Recalque por Schmertmann, com o fator de influência de 1978."] if c["recalque"] else []) + (["Concreto armado pela NBR 6118."] if r["armadura"] else []))
    # ---------------------------------------------------------------- 4
    d.h(1, "Capacidade de carga e estabilidade")
    d.h(2, "Pesos e força na base")
    d.eq(rf"G=A\,t\,\gamma={tx(s['A'])}\cdot{tx(f['t'])}\cdot{tx(c['material']['gama'])}" + (rf"-{tx(s['A'])}\cdot{tx(s['sub_c'])}\cdot{tx(GAMMA_W)}" if s["sub_c"] else "") + rf"={tx(s['G'])}\ kN{un}")
    d.eq(rf"Z=(A-A_p)\,(d-t)\,\gamma_1=({tx(s['A'])}-{tx(s['Ac'])})\cdot{tx(s['ha'])}\cdot{tx(f['gama1'])}" + (rf"-({tx(s['A'])}-{tx(s['Ac'])})\cdot{tx(s['sub_a'])}\cdot{tx(GAMMA_W)}" if s["sub_a"] else "") + rf"={tx(s['Z'])}\ kN{un}")
    d.p("G é o peso da sapata e Z, o do reaterro; Ap é a área do pilar." + (" A parte abaixo do nível d'água entra com o alívio da água." if s["sub_c"] or s["sub_a"] else ""))
    if not cv:
        d.p("**Não há resultado de capacidade de carga: a resultante cai fora da base ou o ensaio não alcança a base. Revise os dados.**")
        d.referencias(REFS)
        return d
    so = cv["sol"]
    d.p(f"Carga crítica {so['carga']}:")
    d.eq(rf"V=N+G+Z={tx(so['N'])}+{tx(s['G'])}+{tx(s['Z'])}={tx(so['V'])}\ kN{un}")
    d.eq(rf"e_x=\frac{{-M_y+H_x\,t+N\,p_x}}{{V}}={tx(so['ex'], 3)}\ m\qquad e_y=\frac{{M_x+H_y\,t+N\,p_y}}{{V}}={tx(so['ey'], 3)}\ m" if not corr else rf"e_x=\frac{{-M_y+H_x\,t}}{{V}}={tx(so['ex'], 3)}\ m")
    if f["tipo"] == "circular":
        d.p(f"No círculo, a área efetiva é a região comprimida simétrica em relação à resultante, trocada por um retângulo de mesma área: bef = {br(so['bef'], 3)} m e lef = {br(so['lef'], 3)} m.")
    elif corr:
        d.eq(rf"b_{{ef}}=x-2\,|e_x|={tx(so['bef'], 3)}\ m")
    else:
        d.eq(rf"x_{{ef}}=x-2\,|e_x|={tx(so['xef'], 3)}\ m\qquad y_{{ef}}=y-2\,|e_y|={tx(so['yef'], 3)}\ m")
    d.eq(rf"\sigma=\frac{{V}}{{A_{{ef}}}}=\frac{{{tx(so['V'])}}}{{{tx(so['Aef'], 3)}}}={tx(so['sigma'])}\ kPa")
    d.img(figs.get("planta"), "Planta com a área efetiva da carga crítica")
    d.h(2, "Excentricidade")
    d.tab(["Carga", "ex/x", "" if corr else "ey/y", "total"] if not corr else ["Carga", "ex/x", "total"], [[q["carga"], br(q["ex_rel"], 3)] + ([] if corr else [br(q["ey_rel"], 3)]) + [br(q["et_rel"], 3)] for q in r["solicitacoes"]], f"Limite {br(k['e_adm'], 3)}.", "Excentricidades relativas")
    _capacidade(d, c, r)
    d.eq(rf"FS=\frac{{R_d}}{{\sigma}}=\frac{{{tx(cv['Rd'])}}}{{{tx(so['sigma'])}}}={tx(cv['FS'])}")
    d.p(f"Exigido {br(k['SFv'])}: **{ok(v['vertical'])}**.")
    if len(r["vertical"]) > 1:
        d.tab(["Carga", "Ensaio", "σ (kPa)", "qc (MPa)", "Rd (kPa)", "FS"], [[q["carga"], q["cpt"], br(q["sol"]["sigma"]), br(q["qc"] / 1000), br(q["Rd"]), br(q["FS"])] for q in r["vertical"]], titulo="Capacidade de carga por carga e ensaio")
    d.h(2, "Capacidade horizontal")
    hs = ch["sol"]
    d.eq(rf"H=\sqrt{{H_x^2+H_y^2}}={tx(hs['H'])}\ kN{un}")
    if c["horizontal"] == "drenado":
        d.eq(rf"R_{{dh}}=V\,\tan\psi={tx(hs['V'])}\cdot\tan {tx(k['psi'], 1)}^\circ={tx(ch['Rdh'])}\ kN{un}")
    else:
        d.eq(rf"R_{{dh}}=\min(0{{,}}4\,V;\ A_{{ef}}\,a)=\min({tx(.4 * hs['V'])};\ {tx(hs['Aef'] * k['a'])})={tx(ch['Rdh'])}\ kN{un}")
    d.p(f"FS = Rdh/H = {fsx(ch['FS'])}, na carga {ch['carga']}. Exigido {br(k['SFh'])}: **{ok(v['horizontal'])}**.")
    if cr:
        _recalque(d, c, r, figs)
    if r["armadura"]:
        _armadura(d, c, r, figs)
    if geo:
        d.h(1, "Conferência no GEO5")
        d.p("O mesmo caso foi calculado no GEO5 2024, módulo Spread Footing CPT, configuração Brasil. O programa preenche os quadros do GEO5, importa os ensaios, roda a análise e lê o relatório.")
        for n, leg in (("cpt", "Quadro CPT"), ("fundacao", "Quadro Foundation"), ("geometria", "Quadro Geometry"), ("analise", "Quadro Analysis"), ("armadura", "Quadro Dimensioning")):
            d.img(geo["fotos"].get(n), f"GEO5 Spread Footing CPT: {leg}", "GEO5 2024, Fine")
        d.tab(["Grandeza", "Este cálculo", "GEO5", "Diferença"], [[x["nome"], br(x["app"], x["casas"]), br(x["geo5"], x["casas"]), br(x["dif"], 1) + " %"] for x in comp["linhas"]], comp["nota"], "Este cálculo × GEO5")
        d.p("**Os dois cálculos conferem dentro da tolerância.**" if comp["confere"] else "**Há diferença acima da tolerância: " + "; ".join(comp["fora"]) + ".**")
    d.referencias(sorted(REFS + (REF_REC if cr else []) + (REF_SK if c["metodo"] == "skempton" else [])))
    return d


def gerar(c, r, figs, pasta, geo=None, comp=None, formatos=("pdf", "docx"), log=print):
    pasta = Path(pasta)
    d = documento(c, r, figs, geo, comp)
    out = {"html": str(para_html(d, pasta / "memoria.html"))}
    if "pdf" in formatos:
        pdf, _ = para_pdf(para_latex(d, pasta / "latex", "memoria"), pasta / "memoria.html", log)
        if pdf:
            alvo = pasta / "memoria.pdf"
            alvo.write_bytes(Path(pdf).read_bytes())
            out["pdf"] = str(alvo)
    if "docx" in formatos:
        w = para_docx(d, pasta / "memoria.docx", log)
        if w:
            out["docx"] = str(w)
    return out


