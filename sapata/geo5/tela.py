"""Passos comuns nas telas do Spread Footing CPT: abrir um quadro, digitar e reler um campo, escolher numa lista."""
from __future__ import annotations

import time

from pywinauto.controls.hwndwrapper import InvalidWindowHandle

from . import driver as G

FIXOS = {"Frames", "Outputs", "Stage", "Edit", "File"}


class Preso(G.ErroGeo5):
    """O GEO5 não saiu da janela de progresso."""


def mostrado(campo):
    """Valor que a caixa mostra: o texto fica na moldura (TEnvTextInput) em volta do controle."""
    try:
        return float(campo.parent().window_text().replace(" ", "").replace(".", "").replace(",", "."))
    except ValueError:
        return None


class Tela:
    def __init__(self, g, pasta=None):
        self.g, self.raiz, self.pasta = g, None, pasta
        self.desvio = 0                     # quadros que o GEO5 escondeu no menu Input antes de Foundation

    # ---------------------------------------------------------------- quadros
    def medir_menu(self, k, nome, deslocado, desvio):
        """Se o item k abre o quadro `deslocado` em vez de `nome`, o menu está `desvio` posições mais curto."""
        self.desvio = 0
        try:
            self.quadro("%i", k, nome, *deslocado)
        except G.ErroGeo5:
            pass
        if self.aberto()[0] in deslocado:
            self.desvio = desvio

    def aberto(self):
        for _ in range(5):
            try:
                for c in self.g.main.descendants():
                    if c.class_name() == "TEnvToolPane" and c.is_visible() and c.window_text() not in FIXOS:
                        return c.window_text().strip(), c
            except InvalidWindowHandle:
                time.sleep(0.4)
        return "", None

    def quadro(self, menu, k, *nomes):
        """Abre o item k do menu e confere o nome do quadro. Só procura para trás: depois dos quadros vêm os comandos de fase."""
        for i in (k, k, k - 1, k - 2):
            if i < 1:
                continue
            if not self.g._menu([menu], self.g._popup_aberto):
                raise G.ErroGeo5(f"O menu do quadro {nomes[0]} não abriu")
            self.g.main.type_keys("{DOWN}" * i + "{ENTER}", set_foreground=True)
            t0 = time.time()
            while time.time() - t0 < 6:
                time.sleep(0.4)
                self.erro()
                nome, painel = self.aberto()
                if nome in nomes:
                    self.raiz = painel
                    time.sleep(0.4)
                    return
        raise G.ErroGeo5(f"O quadro {nomes[0]} não abriu (aberto: {self.aberto()[0]})")

    def esperar_progresso(self, limite=25):
        """Espera a janela de progresso fechar: mexer na tela com ela aberta trava a importação dos ensaios."""
        t0 = quieto = time.time()
        while time.time() - quieto < 1.2:
            if self.g._visivel("TEnvProgressDlg") is not None:
                quieto = time.time()
            if time.time() - t0 > limite:
                raise Preso("O GEO5 travou ao importar o ensaio (Adding or updating tests)")
            time.sleep(0.2)

    # ---------------------------------------------------------------- controles
    def ctrl(self, classe, raiz=None):
        for tentativa in range(5):
            try:
                cs = [c for c in (raiz or self.raiz).descendants() if c.class_name() == classe and c.is_visible()]
                return sorted(cs, key=lambda c: (c.rectangle().top, c.rectangle().left))
            except InvalidWindowHandle:
                if tentativa == 4:
                    raise
                time.sleep(0.4)

    def colunas(self, raiz=None, ativos=False):
        """Campos por coluna, da esquerda para a direita, cada uma de cima para baixo."""
        cs = self.campos(raiz, ativos)
        cols = []
        for x in sorted({c.rectangle().right for c in cs}):
            if not cols or x - cols[-1] > 6:
                cols.append(x)
        return [[c for c in cs if 0 <= c.rectangle().right - x <= 6] for x in cols]

    def campos(self, raiz=None, ativos=True):
        return [c for c in self.ctrl("TEnvTextInputControl", raiz) if c.is_enabled() or not ativos]

    def botao(self, texto, raiz=None):
        for _ in range(12):                              # a janela aparece antes dos botões
            for c in self.ctrl("TEnvButton", raiz):
                if c.window_text().replace("&", "").strip() == texto:
                    return c
            time.sleep(0.4)
        raise G.ErroGeo5(f"Não achei o botão {texto}")

    def marcar(self, texto, ligado, raiz=None):
        """Caixa de marcar pelo texto: o estado sai da imagem (o controle do GEO5 não informa)."""
        c = None
        for _ in range(12):
            c = next((x for x in self.ctrl("TEnvCheckBox", raiz) if x.window_text().strip() == texto), None)
            if c is not None:
                break
            time.sleep(0.4)
        if c is None:
            raise G.ErroGeo5(f"Não achei a opção {texto}")
        for _ in range(3):
            if marcada(c) == ligado:
                return
            c.set_focus()
            time.sleep(0.2)
            c.type_keys("{SPACE}", set_foreground=False)
            time.sleep(0.8)
        raise G.ErroGeo5(f"A opção {texto} não mudou")

    def lista(self, d, item):
        d.set_focus()
        time.sleep(0.2)
        for tecla in ["{HOME}"] + ["{DOWN}"] * item:
            d.type_keys(tecla, set_foreground=False)
            time.sleep(0.3)
        time.sleep(0.4)

    def texto(self, campo, s):
        campo.click()
        time.sleep(0.15)
        campo.type_keys("{HOME}+{END}{DEL}" + G._escapar(s).replace(" ", "{SPACE}") + "{TAB}", set_foreground=True, with_spaces=True)
        time.sleep(0.3)

    def digitar(self, campo, v, casas=2):
        """Digita e relê a caixa: com o PC ocupado o GEO5 perde teclas e fica com o valor antigo."""
        x = None
        for k in range(4):
            campo.click()
            time.sleep(0.15)
            campo.type_keys("{HOME}+{END}{DEL}^a{BACKSPACE}" + f"{v:.{casas}f}".replace(".", ",") + "{TAB}", set_foreground=True)
            time.sleep(0.35)
            self.erro()
            x = mostrado(campo)
            if x is not None and abs(x - round(v, casas)) < 0.51 * 10 ** -min(casas, 2):
                return
        raise G.ErroGeo5(f"O GEO5 ficou com {x} num campo em que o app digitou {v:.{casas}f}")

    # ---------------------------------------------------------------- janelas
    def janela(self, espera=8, titulo=None):
        t0 = time.time()
        while time.time() - t0 < espera:
            try:
                ws = self.g.app.windows()
            except InvalidWindowHandle:
                time.sleep(0.2)
                continue
            for w in ws:
                try:
                    if w.is_visible() and w.handle != self.g.main.handle and w.class_name() != "TApplication" and (titulo is None or titulo in w.window_text()):
                        return w
                except InvalidWindowHandle:
                    pass
            time.sleep(0.2)
        return None

    def erro(self):
        m = self.g._visivel("TMsgBox")
        if m is not None:
            txt = " ".join(c.window_text() for c in m.descendants() if c.window_text() and "OK" not in c.window_text()).strip()
            if self.pasta:                              # o texto do aviso é desenhado: só a imagem mostra
                try:
                    from .foto import foto
                    foto(m.handle, str(self.pasta / "aviso_geo5.png"))
                    txt = txt or f"veja {self.pasta / 'aviso_geo5.png'}"
                except Exception:  # noqa: BLE001
                    pass
            self.g._responder(m, ("OK",))
            raise G.ErroGeo5(f"O GEO5 mostrou uma mensagem: {txt[:300]}")


def marcada(c):
    from .foto import foto
    im = foto(c.handle).convert("L")
    h = min(im.height, 17)
    dentro = im.crop((3, 3, h - 4, h - 4))
    return min(dentro.getdata()) < 110
