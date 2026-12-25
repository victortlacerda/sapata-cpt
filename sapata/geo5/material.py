"""Quadro Material: peso próprio, concreto (fck) e aço (fyk) pelos botões User def."""
from __future__ import annotations

import time

from . import driver as G

K = 11                      # posição de Material no menu Input


def _num(s):
    try:
        return float(s.strip().replace(".", "").replace(",", "."))
    except ValueError:
        return None


def material(t, c):
    m = c["material"]
    t.quadro("%i", K - t.desvio, "Material")
    t.digitar(t.campos()[0], m["gama"])
    # Concrete, Longitudinal steel e Transverse steel, da esquerda para a direita
    for i, nome, v in ((0, f"C{m['fck']:g}", m["fck"]), (1, f"CA-{m['fyk'] / 10:g}", m["fyk"])):
        _definir(t, i, nome.replace(".", ","), v)


def _lido(t, d):
    ls = [x.window_text() for x in t.ctrl("TEnvCellTextInput", d)] or [x.window_text() for x in t.ctrl("TEnvTextInputEx", d)[1:]]
    return _num(ls[0]) if ls else None


def _definir(t, i, nome, v):
    """Abre, confere o valor gravado e só redigita se faltar."""
    lido = None
    for tentativa in range(5):
        t.quadro("%i", K - t.desvio, "Material")
        bs = [b for b in t.ctrl("TEnvButton") if b.window_text().replace("&", "").strip() == "User def."]
        if len(bs) <= i:
            time.sleep(1)
            continue
        bs[i].click()
        d = t.janela(10)
        if d is None:
            continue
        time.sleep(0.6)
        campos = t.campos(d)
        campos[0].click()
        campos[0].type_keys("^a{BACKSPACE}" + G._escapar(nome) + "{TAB}", set_foreground=True)
        time.sleep(0.6)
        lido = _lido(t, d)
        if lido is not None and abs(lido - v) < 0.01:
            t.botao("OK", d).click()
            time.sleep(0.8)
            t.erro()
            return
        if tentativa == 0:                                  # fct,m e Ecm acompanham o fck
            for x in t.ctrl("TEnvCheckBox", d):
                if "Recalculate" in x.window_text():
                    x.click()
                    time.sleep(0.4)
                    campos[0].click()
                    campos[0].type_keys("{TAB}", set_foreground=True)
                    time.sleep(0.4)
        cel = [x for x in t.ctrl("TEnvCellTextInputControl", d)] or t.campos(d)[1:]
        if cel:
            cel[0].type_keys("^a{BACKSPACE}" + f"{v:.2f}".replace(".", ",") + "{TAB}", set_foreground=True)
            time.sleep(0.6)
        t.botao("OK", d).click()
        time.sleep(0.8)
        t.erro()
    raise G.ErroGeo5(f"O GEO5 não aceitou {nome} no quadro Material (ficou {lido})")
