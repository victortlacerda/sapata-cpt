"""Leitura e conferência das entradas. Campo obrigatório que falta vira erro com o nome do campo na tela."""
from __future__ import annotations

import copy
import math

GAMMA_W = 10.0             # kN/m³, o valor da configuração do GEO5
METODOS = {"meyerhof": "Meyerhof", "schmertmann": "Schmertmann", "skempton": "Skempton"}
TIPOS = {  # nome no GEO5 (Type of foundation), nome em português, campos de geometria
    "centrica": ("centric spread footing", "Sapata isolada centrada", ("x", "y", "cx", "cy")),
    "excentrica": ("eccentric spread footing", "Sapata isolada excêntrica", ("x", "y", "cx", "cy", "px", "py")),
    "corrida": ("strip footing", "Sapata corrida", ("x", "cx", "L")),
    "circular": ("circular spread footing", "Sapata circular", ("D", "dc")),
}
ROTULOS = {"x": "Comprimento da sapata, x", "y": "Largura da sapata, y", "cx": "Pilar na direção x, cx", "cy": "Pilar na direção y, cy",
           "px": "Afastamento do eixo do pilar em x, px", "py": "Afastamento do eixo do pilar em y, py",
           "L": "Comprimento da sapata corrida (Spread footing length)", "D": "Diâmetro da sapata", "dc": "Diâmetro do pilar"}
GEOSTATICA = {"original": "do terreno original (original ground)", "final": "do terreno acabado (finished grade)", "nao": "não considerada (not specified)"}


class ErroCaso(ValueError):
    pass


def num(v, nome, minimo=None, estrito=False, opcional=False):
    if v is None or (isinstance(v, str) and not v.strip()):
        if opcional:
            return None
        raise ErroCaso(f"Falta preencher: {nome}")
    try:
        x = float(str(v).strip().replace(",", "."))
    except ValueError:
        raise ErroCaso(f"{nome}: “{v}” não é um número") from None
    if not math.isfinite(x):
        raise ErroCaso(f"{nome}: valor inválido")
    if minimo is not None and (x < minimo or (estrito and x <= minimo)):
        raise ErroCaso(f"{nome}: tem de ser {'maior que' if estrito else 'no mínimo'} {minimo:g}")
    return x


def ler_cpt_texto(texto):
    """Tabela colada ou arquivo de texto: profundidade (m), qc (MPa) e, se houver, fs (kPa). Aceita ; tab ou espaço,
    vírgula ou ponto decimal. Linhas sem dois números (cabeçalho) são puladas."""
    pts = []
    for ln in str(texto).splitlines():
        ln = ln.strip()
        if not ln:
            continue
        sep = ";" if ";" in ln else ("\t" if "\t" in ln else None)
        ps = [p.strip() for p in (ln.split(sep) if sep else ln.split()) if p.strip()]
        if len(ps) == 1 and "," in ln and "." in ln:          # csv com ponto decimal
            ps = [p.strip() for p in ln.split(",")]
        try:
            v = [float(p.replace(",", ".")) for p in ps[:3]]
        except ValueError:
            continue
        if len(v) >= 2:
            pts.append(v)
    return pts


def _cpt(k, e):
    nome = str(e.get("nome") or f"CPT {k}").strip()
    pts = e.get("pontos")
    if isinstance(pts, str):
        pts = ler_cpt_texto(pts)
    if not pts or len(pts) < 2:
        raise ErroCaso(f"{nome}: o ensaio precisa de pelo menos duas leituras de profundidade e qc")
    out, ant = [], -1.0
    for p in pts:
        d = num(p[0], f"{nome}, profundidade", 0)
        q = num(p[1], f"{nome}, qc", 0)
        f = num(p[2], f"{nome}, fs", 0) if len(p) > 2 and p[2] is not None else 0.0
        if d <= ant:
            raise ErroCaso(f"{nome}: as profundidades têm de crescer (veja {d:g} m)")
        ant = d
        out.append([d, q, f])
    return {"nome": nome, "dh": num(e.get("dh") or 0, f"{nome}, cota da boca do ensaio dh"), "pontos": out}


def normalizar(e):
    e = copy.deepcopy(e)
    c = {k: str(e.get(k) or "").strip() for k in ("nome", "obra", "autor")}
    c["nome"] = c["nome"] or "Sapata"
    if e.get("metodo") not in METODOS:
        raise ErroCaso("Escolha o método da capacidade de carga (Type of analysis)")
    c["metodo"] = e["metodo"]
    c["horizontal"] = e.get("horizontal")
    if c["horizontal"] not in ("drenado", "nao_drenado"):
        raise ErroCaso("Escolha a análise horizontal (Bearing capacity in the horizontal direction)")
    c["recalque"] = bool(e.get("recalque"))
    c["cpts"] = [_cpt(i, x) for i, x in enumerate(e.get("cpts") or [], 1)]
    if not c["cpts"]:
        raise ErroCaso("Informe pelo menos um ensaio CPT")
    nomes = [x["nome"] for x in c["cpts"]]
    if len(set(nomes)) != len(nomes):
        raise ErroCaso("Dois ensaios CPT têm o mesmo nome")
    c["analise_para"] = e.get("analise_para") or "critico"
    if c["analise_para"] not in ("critico", "media", *nomes):
        raise ErroCaso(f"Analysis for: não existe o ensaio {c['analise_para']}")
    c["camadas"], z = [], 0.0
    ls = e.get("camadas") or []
    if not ls:
        raise ErroCaso("Informe pelo menos uma camada de solo (Profile, Soils)")
    for i, x in enumerate(ls, 1):
        n = str(x.get("nome") or f"Camada {i}").strip()
        ult = i == len(ls)
        esp = num(x.get("espessura"), f"{n}, espessura", 0, True, opcional=ult)
        g, gs = num(x.get("gamma"), f"{n}, γ", 0, True), num(x.get("gamma_sat"), f"{n}, γsat", 0, True)
        if gs < g:
            raise ErroCaso(f"{n}: γsat tem de ser maior ou igual a γ")
        c["camadas"].append({"nome": n, "espessura": esp, "gamma": g, "gamma_sat": gs, "z_topo": z, "z_base": math.inf if ult else z + esp})
        z += esp or 0
    if len({x["nome"] for x in c["camadas"]}) != len(c["camadas"]):
        raise ErroCaso("Duas camadas têm o mesmo nome")
    c["na"] = num(e.get("na"), "Nível d'água", 0, opcional=True)
    f = e.get("fundacao") or {}
    if f.get("tipo") not in TIPOS:
        raise ErroCaso("Escolha o tipo de fundação (Type of foundation)")
    c["fundacao"] = {"tipo": f["tipo"], "hz": num(f.get("hz"), "hz: profundidade desde o terreno original", 0, True),
                     "d": num(f.get("d"), "d: profundidade desde o terreno acabado", 0, True),
                     "t": num(f.get("t"), "t: altura da sapata", 0, True),
                     "s1": num(f.get("s1") or 0, "s1: inclinação do terreno acabado", 0), "s2": num(f.get("s2") or 0, "s2: inclinação da base", 0),
                     "gama1": num(f.get("gama1"), "γ1: peso específico do reaterro", 0)}
    f = c["fundacao"]
    if f["d"] < f["t"]:
        raise ErroCaso("d tem de ser maior ou igual a t: o topo da sapata fica acima do terreno acabado")
    if f["d"] > f["hz"] + 1e-9:
        raise ErroCaso("d não pode passar de hz. Com aterro acima do terreno original, inclua o aterro como primeira camada e use hz = d")
    if f["s1"] >= 45 or f["s2"] >= 45:
        raise ErroCaso("s1 e s2 têm de ser menores que 45°")
    g = e.get("geometria") or {}
    c["geometria"] = {k: num(g.get(k), ROTULOS[k], None if k in ("px", "py") else 0, k not in ("px", "py")) for k in TIPOS[f["tipo"]][2]}
    g = c["geometria"]
    for lado, pil, af in (("x", "cx", "px"), ("y", "cy", "py")):
        if lado in g and g[pil] / 2 + abs(g.get(af, 0)) > g[lado] / 2 + 1e-9:
            raise ErroCaso(f"O pilar sai para fora da sapata na direção {lado}")
    if "D" in g and g["dc"] > g["D"]:
        raise ErroCaso("O pilar é maior que a sapata")
    m = e.get("material") or {}
    c["material"] = {"gama": num(m.get("gama"), "Peso específico do concreto", 0, True), "fck": num(m.get("fck"), "fck", 0, True),
                     "fyk": num(m.get("fyk"), "fyk", 0, True)}
    c["cargas"] = []
    for i, x in enumerate(e.get("cargas") or [], 1):
        n = str(x.get("nome") or f"Carga {i}").strip()
        tipo = x.get("tipo") or "projeto"
        if tipo not in ("projeto", "servico"):
            raise ErroCaso(f"{n}: o tipo da carga é projeto (Design) ou serviço (Service)")
        c["cargas"].append({"nome": n, "tipo": tipo, "N": num(x.get("N"), f"{n}, N", 0, True),
                            **{k: num(x.get(k) or 0, f"{n}, {k}") for k in ("Mx", "My", "Hx", "Hy")}})
    if f["tipo"] == "corrida" and any(x["Mx"] or x["Hy"] for x in c["cargas"]):
        raise ErroCaso("Na sapata corrida as cargas são por metro e só há N, My e Hx: deixe Mx e Hy em zero")
    if not any(x["tipo"] == "projeto" for x in c["cargas"]):
        raise ErroCaso("Informe pelo menos uma carga de projeto (Design)")
    if c["recalque"] and not any(x["tipo"] == "servico" for x in c["cargas"]):
        raise ErroCaso("O recalque usa cargas de serviço: informe pelo menos uma (Service)")
    if len({x["nome"] for x in c["cargas"]}) != len(c["cargas"]):
        raise ErroCaso("Duas cargas têm o mesmo nome")
    k = e.get("criterios") or {}
    dren, ph = c["horizontal"] == "drenado", c["metodo"] == "schmertmann" or f["s2"] > 0
    c["criterios"] = {"SFv": num(k.get("SFv"), "SFv: fator de segurança vertical", 0, True), "SFh": num(k.get("SFh"), "SFh: fator de segurança horizontal", 0, True),
                      "e_adm": num(k.get("e_adm"), "Excentricidade admissível", 0, True),
                      "psi": num(k.get("psi"), "ψ: atrito entre a base e o solo", 0, opcional=not dren),
                      "a": num(k.get("a"), "a: adesão entre a base e o solo", 0, opcional=dren),
                      "phi": num(k.get("phi"), "φ: ângulo de atrito na base", 0, opcional=not ph),
                      "Nk": num(k.get("Nk"), "Nk: fator de cone", 0, True, opcional=c["metodo"] != "skempton"),
                      "t": num(k.get("t"), "t: tempo do recalque em anos", 0, True, opcional=not c["recalque"]),
                      "geostatica": k.get("geostatica") or ("original" if not c["recalque"] else None),
                      "s_adm": num(k.get("s_adm"), "Recalque admissível", 0, True, opcional=True)}
    if c["criterios"]["geostatica"] not in GEOSTATICA:
        raise ErroCaso("Escolha a tensão geostática (Geostatic stress)")
    a = e.get("armadura") or {}
    c["armadura"] = None
    if a.get("dimensionar"):
        if f["tipo"] == "circular":
            raise ErroCaso("A armadura da sapata circular não está incluída no cálculo manual; desmarque o dimensionamento")
        if f["s2"]:
            raise ErroCaso("A armadura com base inclinada não está incluída no cálculo manual; desmarque o dimensionamento")
        c["armadura"] = {"cob": num(a.get("cob"), "Cobrimento da armadura (mm)", 0, True), "gama_f": num(a.get("gama_f"), "γf das cargas na armadura", 1),
                         "fi_x": num(a.get("fi_x"), "Diâmetro das barras na direção x (mm)", 0, True), "n_x": num(a.get("n_x"), "Número de barras na direção x", 1, opcional=True),
                         "fi_y": num(a.get("fi_y"), "Diâmetro das barras na direção y (mm)", 0, True, opcional=f["tipo"] == "corrida"),
                         "n_y": num(a.get("n_y"), "Número de barras na direção y", 1, opcional=True)}
    return c
