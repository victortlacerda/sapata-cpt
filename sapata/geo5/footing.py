"""GEO5 Spread Footing CPT: leva o caso, calcula e lê o relatório.

1. Sheeting Check: File > Import > GEO5 XML (perfil_xml.py) e Edit > Copy data;
2. Spread Footing CPT: Edit > Paste data into new project (configuração Brasil, solos e perfil);
3. na tela: Settings (método), CPT (importa os ensaios em GEF), Foundation, Geometry, Material, GWT e Load;
4. Analysis e Dimensioning;
5. File > Print document em texto; o programa confere que o relatório tem os dados do caso."""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

import win32api
import win32con
import win32gui
import win32process
from pywinauto.keyboard import send_keys

from ..caso import TIPOS
from . import driver as G
from . import gef, trava
from .perfil_xml import gerar_xml
from .tela import Preso, Tela, mostrado

INPUT = {"Settings": 2, "CPT": 3, "Foundation": 8, "Load - LC": 9, "Geometry": 10, "Material": 11, "GWT + NSF": 12}
METODO = {"meyerhof": 0, "schmertmann": 1, "skempton": 2}
GEOST = {"original": 0, "final": 1, "nao": 2}
TIPO = {"centrica": 0, "excentrica": 1, "corrida": 2, "circular": 5}       # posição na lista Type of foundation


def _limpo(b):
    return b.window_text().replace("&", "").strip()


def abrir(t, nome):
    t.quadro("%i", INPUT[nome] - (t.desvio if INPUT[nome] > 3 else 0), *((nome, "GWT") if nome.startswith("GWT") else (nome,)))


def ajustes(t, c):
    abrir(t, "Settings")
    d = t.ctrl("TEnvDropDown")
    t.lista(d[1], METODO[c["metodo"]])
    t.lista(d[2], 0 if c["horizontal"] == "drenado" else 1)
    t.marcar("Calculate settlement", c["recalque"])


def _um_nucleo(janela, sim):
    """Prende o GEO5 a um núcleo do processador, ou solta."""
    h = win32api.OpenProcess(0x0600, False, win32process.GetWindowThreadProcessId(janela)[1])      # consultar e alterar informações
    try:
        win32process.SetProcessAffinityMask(h, 1 << 2 if sim and (os.cpu_count() or 1) > 2 else win32process.GetProcessAffinityMask(h)[1])
    finally:
        h.Close()


def ensaios(t, c, destino):
    """Importa os ensaios. A janela "Adding or updating tests" às vezes não fecha, porque o cálculo em paralelo do GEO5 acaba antes
    de ela estar pronta. Com o GEO5 em um só núcleo isso é raro; se ocorrer, a janela é fechada e a importação, repetida."""
    for tentativa in range(3):
        _um_nucleo(t.g.main.handle, True)
        try:
            return _importar(t, c, destino)
        except Preso:
            w = t.g._visivel("TEnvProgressDlg")
            if w is None or tentativa == 2:
                raise
            win32gui.PostMessage(w.handle, win32con.WM_SYSCOMMAND, win32con.SC_CLOSE, 0)         # descarta só esta importação
            time.sleep(3)
        finally:
            _um_nucleo(t.g.main.handle, False)


def _importar(t, c, destino):
    abrir(t, "CPT")
    t.botao("Import").click()
    for i, k in enumerate(c["cpts"], 1):
        arq = gef.gerar(k, destino / f"cpt_{i:02d}.gef")
        w = t.janela(10, "Import (CPT)")
        if w is None:
            raise G.ErroGeo5("A janela Import (CPT) não abriu")
        t.botao("Format GEF", w).click()
        t.g._dialogo_arquivo(arq)
        inf = t.janela(15, "Information")
        if inf is None:
            raise G.ErroGeo5(f"O GEO5 não importou o ensaio {k['nome']}")
        t.botao("OK", inf).click()
        time.sleep(1)
    ok = t.botao("OK", t.janela(10, "Import (CPT)"))
    ok.set_focus()
    time.sleep(0.6)
    send_keys("{ENTER}")              # tecla solta: ligado à fila de mensagens do GEO5 (clique ou type_keys), ele trava na janela de progresso
    time.sleep(1.5)
    t.esperar_progresso()
    t.erro()


def fundacao(t, c):
    f = c["fundacao"]
    abrir(t, "Foundation")
    t.lista(t.ctrl("TEnvDropDown")[0], TIPO[f["tipo"]])
    (hz, d, tt, s1, s2), (gama1,) = t.colunas()[:2]
    # nesta ordem nenhum passo fica inválido (o GEO5 recusa d > hz e t > d)
    t.digitar(hz, max(f["hz"], mostrado(d)))
    t.digitar(d, max(f["d"], mostrado(tt)))
    t.digitar(tt, f["t"])
    t.digitar(d, f["d"])
    t.digitar(hz, f["hz"])
    t.digitar(s1, f["s1"])
    t.digitar(s2, f["s2"])
    t.digitar(gama1, f["gama1"])


def geometria(t, c):
    g, nomes = c["geometria"], TIPOS[c["fundacao"]["tipo"]][2]
    abrir(t, "Geometry")
    tipo = c["fundacao"]["tipo"]
    if tipo == "circular":
        t.lista(next(d for d in t.ctrl("TEnvDropDown") if d.rectangle().left > t.ctrl("TEnvDropDown")[0].rectangle().right), 1)        # Column shape: circle
        time.sleep(0.5)
        col = t.colunas()
        t.digitar(col[-1][0], g["D"], 3)
        t.digitar(col[0][0], g["dc"])
        return
    col = t.colunas()
    if tipo == "centrica":
        for nome, campo in zip(nomes, col[0]):
            t.digitar(campo, g[nome], 3 if nome in ("x", "y") else 2)
        return
    # excêntrica e corrida: o GEO5 recebe o pilar e as abas (a de um lado, b do outro) e soma x e y
    t.digitar(col[0][2], g["cx"])
    if tipo == "corrida":
        aba = (g["x"] - g["cx"]) / 2
        for campo, v, casas in zip(col[1], (aba, aba, g["L"]), (3, 3, 2)):
            t.digitar(campo, v, casas)
        return
    t.digitar(col[0][3], g["cy"])
    px, py = g["px"], g["py"]
    for campo, v in zip(col[1], ((g["x"] - g["cx"]) / 2 + px, (g["y"] - g["cy"]) / 2 + py, (g["x"] - g["cx"]) / 2 - px, (g["y"] - g["cy"]) / 2 - py)):
        t.digitar(campo, v, 3)


def agua(t, c):
    abrir(t, "GWT + NSF")
    t.marcar("Ground water", c["na"] is not None)
    if c["na"] is not None:
        t.digitar(t.campos()[0], c["na"])


def _esforcos(c):
    """Na sapata corrida a janela New load só tem N, My e Hx."""
    return ("N", "My", "Hx") if c["fundacao"]["tipo"] == "corrida" else ("N", "Mx", "My", "Hx", "Hy")


def cargas(t, c):
    abrir(t, "Load - LC")
    t.botao("Add").click()
    for q in c["cargas"]:
        w = t.janela(8, "New load")
        if w is None:
            raise G.ErroGeo5("A janela New load não abriu")
        cs = t.campos(w)
        t.texto(cs[0], q["nome"])
        for x, n in zip(cs[1:], _esforcos(c)):
            t.digitar(x, q[n])
        t.botao("Add", w).click()
        time.sleep(0.8)
        t.erro()
    for _ in range(4):
        w = t.janela(1, "New load")
        if w is None:
            break
        t.botao("Cancel", w).click()
        time.sleep(0.8)


def _analise(t, k, *nomes):
    t.quadro("%a", k, *nomes)
    time.sleep(1.5)


def analise(t, c):
    k = c["criterios"]
    _analise(t, 1, "Bearing cap.")
    ds = t.ctrl("TEnvDropDown")
    if len(c["cpts"]) > 1:                      # maior aproveitamento, média, depois os ensaios
        nomes = [x["nome"] for x in c["cpts"]]
        t.lista(ds[1], {"critico": 0, "media": 1}.get(c["analise_para"], 2 + nomes.index(c["analise_para"]) if c["analise_para"] in nomes else 0))
    cs = t.campos(ativos=False)
    val = [(k["SFv"], 2), (k["SFh"], 2), (k["psi"] if c["horizontal"] == "drenado" else k["a"], 2), (k["e_adm"], 3)]
    if c["metodo"] == "schmertmann" or c["fundacao"]["s2"]:
        val.append((k["phi"], 2))
    if c["recalque"]:
        val.append((k["t"], 3))
        t.lista(ds[2], GEOST[k["geostatica"]])
    if c["metodo"] == "skempton":
        val.append((k["Nk"], 2))
    if len(cs) != len(val):
        raise G.ErroGeo5(f"O quadro Analysis tem {len(cs)} campos e o app esperava {len(val)}")
    for campo, (v, casas) in zip(cs, val):
        t.digitar(campo, v, casas)


def armadura(t, c, r):
    _analise(t, 2, "Dimensioning")
    a, arm = c["armadura"], r["armadura"]
    for col, e in zip(t.colunas(ativos=True), ("x", "y")):
        v = arm[e] if arm else None
        if v and v["n"]:
            for campo, (x, casas) in zip(col, ((v["n"], 2), (a["cob"], 1), (v["fi"], 1))):
                t.digitar(campo, x, casas)


def rodar(c, r, destino, pasta_exe=None, log=print):
    """c: caso normalizado; r: resultado do cálculo manual (barras adotadas). Devolve os resultados lidos."""
    from .material import material
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    xml = gerar_xml(c, destino / "perfil_entrada.xml")
    pasta = {"pasta": pasta_exe} if pasta_exe else {}
    fotos = {}
    with trava.usar(log):
        sc = G.Geo5("sheeting_check", log=log, **pasta)
        try:
            sc.abrir()
            sc.importar_xml(xml)
            sc.copiar_dados()
        finally:
            sc.fechar()
        def foto(nome):
            try:
                from .foto import foto as tirar
                im = tirar(g.main.handle)
                im.crop((8, 8, im.width - 8, im.height - 8)).save(destino / f"geo5_{nome}.png")
                fotos[nome] = str(destino / f"geo5_{nome}.png")
            except Exception as e:  # noqa: BLE001
                log(f"  (print {nome} não saiu: {e})")
        for tentativa in range(4):
            g = G.Geo5("spread_footing_cpt", log=log, **pasta)
            try:
                g.abrir()
                g.colar_dados_novo()
                log("Preenchendo o Spread Footing CPT")
                t = Tela(g, destino)
                ajustes(t, c)
                ensaios(t, c, destino)
                break
            except Preso as e:                  # os dados do perfil continuam na área de transferência
                g.fechar()
                if tentativa == 3:
                    raise
                log(f"  ({e}; abrindo de novo)")
            except Exception:
                foto("erro")
                g.fechar()
                raise
        try:
            foto("cpt")
            t.medir_menu(INPUT["Foundation"], "Foundation", ("GWT", "GWT + NSF"), 4)        # em Meyerhof sem recalque não há Profile, Soils e Assign
            fundacao(t, c)
            foto("fundacao")
            geometria(t, c)
            foto("geometria")
            material(t, c)
            agua(t, c)
            cargas(t, c)
            log("Analysis e Dimensioning")
            analise(t, c)
            foto("analise")
            if c["armadura"]:
                armadura(t, c, r)
                foto("armadura")
            arq = g.exportar_relatorio(destino / "spread_footing_cpt_relatorio.txt")
            try:
                g.salvar_como(destino / "spread_footing_cpt.gpc")
            except Exception as e:  # noqa: BLE001
                log(f"  (projeto do GEO5 não salvo: {e})")
        except Exception:
            foto("erro")
            raise
        finally:
            g.fechar()
    txt = G.ler_relatorio(arq)
    conferir_entrada(c, txt)
    return {**ler_relatorio(txt), "fotos": fotos, "relatorio": str(arq)}


# ------------------------------------------------------------------ relatório
def _f(x):
    return float(x.strip().replace(".", "").replace(",", ".")) if "," in x else float(x)


def _v(sim, txt):
    """Valor de uma linha 'descrição <tab> símbolo <tab> = <tab> valor' ou 'símbolo = valor'."""
    m = re.search(rf"(?:^|[\t ]){re.escape(sim)}\s*=\s*(-?[\d.,]*\d)", txt, re.M)
    return _f(m.group(1)) if m else None


def _r(rot, txt):
    m = re.search(rf"{rot}[^\n=]*=\s*(-?[\d.,]*\d)", txt)
    return _f(m.group(1)) if m else None


def ler_relatorio(txt):
    a, d = txt.find("\nAnalysis No."), txt.find("\nDimensioning No.")
    if a < 0:
        raise G.ErroGeo5("O relatório do Spread Footing CPT veio sem o quadro Analysis")
    an, di = txt[a:d if d > 0 else None], txt[d:] if d > 0 else ""
    h = an.find("Horizontal bearing capacity check")
    v, hz = an[:h], an[h:]
    m = re.search(r"Most unfavorable load case No\. \d+\. \(([^)]*)\)\s*\nAnalysis for : ([^\n]*)", v)
    out = {n: _v(s, v) for n, s in (("qc", "qc"), ("qc1", "qc1"), ("qc2", "qc2"), ("Cw1", "cw1"), ("Cw2", "cw2"), ("Ri", "Ri"), ("N", "Nq"), ("Kq", "Kq"), ("Kg", "Kγ"),
                                     ("Su", "Su"), ("Kc", "Kc"), ("Nc", "Nc"), ("lef", "lef"), ("bef", "bef"), ("s_or", "σor"), ("sol", "σol"), ("C1", "c1"), ("C2", "c2"),
                                     ("chi", "χ"), ("Izp1", "Izp1"), ("Izp2", "Izp2"), ("ex_rel", "ex"), ("ey_rel", "ey"), ("et_rel", "et"), ("sigma", "σ"), ("Rd", "Rd"), ("s", "ss"))}
    out.update(carga=m.group(1).strip() if m else None, cpt=m.group(2).strip() if m else None, FS_v=_r("Safety factor", v), Rdh=_v("Rdh", hz), H=_v("H", hz), FS_h=_r("Safety factor", hz))
    out["armadura"] = _armadura(di) if di else None
    return out


def _md(b):
    m = re.search(r"Ultimate moment[^\n]*?([\d.,]+)\s*kNm\s*=\s*MSd", b)
    return _f(m.group(1)) if m else None


def _armadura(di):
    p = di.find("Spread footing for punching")
    fl, pu = di[:p], di[p:]
    out = {}
    partes = re.split(r"Verification of longitudinal reinforcement of foundation in the direction of ([xy])", fl)
    for e, b in zip(partes[1::2], partes[2::2]):
        out[e] = {"rho": _r("Reinforcement ratio", b), "x": _r("Position of neutral axis", b), "Mrd": _r("Ultimate moment", b), "Md": _md(b)}
    k = pu.find("Critical section")
    if p >= 0 and k > 0:
        a, b = pu[:k], pu[k:]
        out["puncao"] = {"u0": _v("u0", a), "tau0": _v("vEd,max", a), "rd2": _v("τRd2", a), "F0": _r("Force transferred by shear strength of foundation", a),
                         "F": _r("Force transferred by shear strength of foundation", b), "dist": _r("Distance of section from the column", b), "u": _v("u", b), "tau": _v("τSd", b), "rd1": _v("τRd2", b)}
    return out


def conferir_entrada(c, txt):
    """O relatório tem de ser do caso: se uma tecla se perdeu, o app para em vez de comparar outra sapata."""
    f, g, ruim = c["fundacao"], c["geometria"], []
    ent = txt[:max(0, txt.find("\nAnalysis No."))]

    def bate(nome, sim, v, casas=2):
        x = _v(sim, ent)
        if x is None or abs(x - round(v, casas)) > 0.51 * 10 ** -casas:
            ruim.append(f"{nome} = {x}")
    for n in ("hz", "d", "t", "s1", "s2"):
        if n == "s1" and not f[n] and _v(n, ent) is None:       # com carga não drenada o relatório não mostra s1
            continue
        bate(n, n, f[n])
    if f"Foundation type: {TIPOS[f['tipo']][0]}" not in ent:
        ruim.append("tipo de fundação")
    if f["tipo"] == "corrida":
        for rot, n in (("Strip footing width", "x"), ("Column width in the direction of x", "cx"), ("Overall strip footing length", "L")):
            x = _r(rot, ent)
            if x is None or abs(x - round(g[n], 2)) > 0.006:
                ruim.append(f"{n} = {x}")
    elif f["tipo"] == "circular":
        for rot, n in (("Spread footing diameter", "D"), ("Column diameter", "dc")):
            x = _r(rot, ent)
            if x is None or abs(x - round(g[n], 2)) > 0.006:
                ruim.append(f"{n} = {x}")
    else:
        for n in ("x", "y", "cx", "cy"):
            bate(n, n, g[n])
    m = re.search(r"Unit weight of soil above foundation = ([\d,]+)", ent)
    if not m or abs(_f(m.group(1)) - f["gama1"]) > 0.006:
        ruim.append("γ1")
    m = re.search(r"Unit weight γ = ([\d,]+)", ent)
    if not m or abs(_f(m.group(1)) - c["material"]["gama"]) > 0.006:
        ruim.append("γ do concreto")
    m = re.search(r"\nLoad\s*\n.*?\n((?:\d+\t[^\n]*\n)+)", ent, re.S)
    es = _esforcos(c)
    ls = [ln.split("\t")[-len(es):] for ln in m.group(1).splitlines()] if m else []
    if [[round(_f(x), 2) for x in ln] for ln in ls] != [[round(q[n], 2) for n in es] for q in c["cargas"]]:
        ruim.append(f"cargas {ls}")
    nomes = [n for n in (x["nome"] for x in c["camadas"]) if n not in ent]
    if nomes and "Soil parameters" in ent:                # em Meyerhof sem recalque o GEO5 não usa os solos
        ruim.append("solos " + ", ".join(nomes))
    m = re.search(r"Type of analysis : (\w+)", ent)
    if not m or m.group(1).lower() != c["metodo"]:
        ruim.append("Type of analysis")
    if ruim:
        raise G.ErroGeo5("O Spread Footing CPT não recebeu os dados do caso (" + "; ".join(ruim) + "). Rode de novo sem usar o teclado e o mouse.")


