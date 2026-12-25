"""Servidor local da interface (http://127.0.0.1:porta). Só atende o próprio computador."""
from __future__ import annotations

import json
import math
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import calculo, caso as C, fluxo, planilha_ensaios as PE

RAIZ = Path(__file__).resolve().parent.parent
INTERFACE = RAIZ / "interface"
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".png": "image/png",
         ".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
         ".json": "application/json; charset=utf-8", ".txt": "text/plain; charset=utf-8"}
BOCA = "acima"             # sentido positivo de dh neste app
ESTADO = {"rodando": False, "log": [], "resultado": None, "erro": None}
TRAVA = threading.Lock()


def limpo(o):
    """JSON não tem infinito: vira null."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {str(k): limpo(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [limpo(v) for v in o]
    return o.item() if hasattr(o, "item") else o


def modelo(c, r):
    """O que os desenhos da interface precisam."""
    f, g, s = c["fundacao"], c["geometria"], r["sapata"]
    m = {"lx": s["lx"], "ly": s["ly"], **{k: f[k] for k in ("hz", "d", "t")}, "na": c["na"], "corrida": f["tipo"] == "corrida", "circular": f["tipo"] == "circular",
         "camadas": [{k: x[k] for k in ("nome", "z_topo", "z_base")} for x in c["camadas"]]}
    return {**m, **{k: v for k, v in g.items() if k not in ("x", "y")}}


def resumo(caso):
    c = C.normalizar(caso)
    r = calculo.calcular(c)
    v, crit = r["cv"], None
    if v:
        so = v["sol"]
        crit = {**{k: so.get(k) for k in ("V", "sigma", "bef", "xef", "yef", "ex", "ey")}, "carga": v["carga"], "cpt": v["cpt"], "Rd": v["Rd"], "FS": v["FS"], "qc": v["qc"],
                "zf": c["fundacao"]["hz"] + (r["cr"]["zf"] if r["cr"] else 1.5 * so["bef"])}
    e = r["exc"]
    return {"ok": r["ok"], "verificacoes": r["verificacoes"], "avisos": r["avisos"], "exc": max(e["ex_rel"], e["ey_rel"], e["et_rel"]), "critico": crit,
            "FSh": r["ch"] and r["ch"]["FS"], "recalque": r["cr"] and r["cr"]["s"] * 1000, "exigido": {k: c["criterios"][k] for k in ("SFv", "SFh", "e_adm", "s_adm")},
            "armadura": r["armadura"], "modelo": modelo(c, r), "cpts": c["cpts"]}


def _rodar(d):
    try:
        r = fluxo.executar(d["caso"], geo5=bool(d.get("geo5")), formatos=d.get("formatos") or ("pdf", "docx"),
                           log=lambda s: ESTADO["log"].append(str(s)))
        base = Path(r["pasta"])
        ESTADO["resultado"] = {"ok": r["ok"], "pasta": r["pasta"], "comparacao": r["comparacao"],
                               "arquivos": {k: f"/resultados/{base.name}/{Path(v).name}" for k, v in r["arquivos"].items()}}
    except Exception as e:  # noqa: BLE001
        ESTADO["erro"] = str(e)
        if not isinstance(e, C.ErroCaso):
            ESTADO["log"].append(traceback.format_exc())
    finally:
        ESTADO["rodando"] = False


class Tratador(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _enviar(self, b, tipo, cod=200, nome=None):
        self.send_response(cod)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        if nome:
            self.send_header("Content-Disposition", f'attachment; filename="{nome}"')
        self.end_headers()
        self.wfile.write(b)

    def _json(self, obj, cod=200):
        self._enviar(json.dumps(limpo(obj), ensure_ascii=False, default=str).encode("utf-8"), TIPOS[".json"], cod)

    def _local(self):
        """Só pedidos feitos ao próprio endereço local (impede outra página de usar o servidor)."""
        h = (self.headers.get("Host") or "").split(":")[0]
        o = self.headers.get("Origin")
        return h in ("127.0.0.1", "localhost") and (not o or urlparse(o).hostname in ("127.0.0.1", "localhost"))

    def do_GET(self):
        if not self._local():
            return self.send_error(403)
        u = unquote(urlparse(self.path).path)
        if u == "/api/exemplos":
            return self._json([{"nome": p.stem, "caso": json.loads(p.read_text(encoding="utf-8"))} for p in sorted((RAIZ / "exemplos").glob("*.json"))])
        if u == "/api/planilha_padrao_CPT.xlsx":
            try:
                return self._enviar(PE.modelo("cpt", BOCA), PE.TIPO_XLSX, nome=PE.NOME_MODELO["cpt"])
            except PE.ErroPlanilha as e:
                return self._json({"erro": str(e)}, 500)
        if u == "/api/estado":
            return self._json(ESTADO)
        raiz, rel = (fluxo.RESULTADOS, u[len("/resultados/"):]) if u.startswith("/resultados/") else (INTERFACE, u.strip("/") or "index.html")
        arq = (raiz / rel).resolve()
        if arq.is_relative_to(raiz.resolve()) and arq.is_file() and arq.suffix in TIPOS:
            return self._enviar(arq.read_bytes(), TIPOS[arq.suffix])
        self.send_error(404)

    def do_POST(self):
        if not self._local():
            return self.send_error(403)
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            u = urlparse(self.path).path
            if u == "/api/ler_planilha":
                return self._json({"ensaios": PE.ler_base64(d.get("arquivo"), "cpt", BOCA)})
            if u == "/api/calcular":
                return self._json(resumo(d["caso"]))
            if u == "/api/executar":
                C.normalizar(d["caso"])
                with TRAVA:
                    if ESTADO["rodando"]:
                        return self._json({"erro": "Já há um cálculo rodando"}, 409)
                    ESTADO.update(rodando=True, log=[], resultado=None, erro=None)
                threading.Thread(target=_rodar, args=(d,), daemon=True).start()
                return self._json({"ok": True})
        except (C.ErroCaso, PE.ErroPlanilha, KeyError, ValueError, TypeError, ArithmeticError) as e:
            return self._json({"erro": str(e)}, 400)
        self.send_error(404)


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = False            # no Windows, True deixaria dois programas na mesma porta


def servir(porta=8798, abrir=True):
    for p in range(porta, porta + 20):         # outro programa pode estar usando a porta: tenta a seguinte
        try:
            srv = Servidor(("127.0.0.1", p), Tratador)
            break
        except OSError:
            continue
    else:
        raise SystemExit(f"As portas {porta} a {porta + 19} estão em uso. Rode com --porta outro número.")
    url = f"http://127.0.0.1:{p}/"
    print(f"Sapata a partir de CPT: {url} (feche esta janela para encerrar)", flush=True)
    if abrir:
        webbrowser.open(url)
    srv.serve_forever()
