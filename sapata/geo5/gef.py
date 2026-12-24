"""Ensaio CPT no formato GEF (Geotechnical Exchange Format), que o quadro CPT do GEO5 lê pelo botão Import."""
from __future__ import annotations

from pathlib import Path


def gerar(cpt, destino):
    """cpt: ensaio normalizado (profundidade em m, qc em MPa, fs em kPa). No GEF, qc e fs vão em MPa."""
    pts = cpt["pontos"]
    nome = cpt["nome"].replace(",", " ").replace("#", " ")
    cab = ["#GEFID= 1, 1, 0", "#FILEOWNER= sapata-cpt", "#FILEDATE= 2024, 1, 1", "#PROJECTID= CPT, 1, -", "#COLUMN= 3",
           "#COLUMNINFO= 1, m, sondeerlengte, 1", "#COLUMNINFO= 2, MPa, conusweerstand, 2", "#COLUMNINFO= 3, MPa, wrijvingsweerstand, 3",
           f"#COMPANYID= sapata-cpt, -, 31", "#DATAFORMAT= ASCII", f"#LASTSCAN= {len(pts)}", "#ZID= 31000, 0.000, 0.01",
           "#XYID= 31000, 0.000, 0.000, 0.01, 0.01", f"#TESTID= {nome}", "#REPORTCODE= GEF-CPT-Report, 1, 1, 0, -",
           "#MEASUREMENTTEXT= 4, cone 15 cm2, conustype", "#MEASUREMENTVAR= 1, 1000, mm2, oppervlakte conuspunt",
           f"#MEASUREMENTVAR= 16, {pts[-1][0]:.3f}, m, einddiepte", "#COLUMNVOID= 1, -9999", "#COLUMNVOID= 2, -9999", "#COLUMNVOID= 3, -9999", "#EOH="]
    destino = Path(destino)
    destino.write_text("\r\n".join(cab + [f"{d:.3f} {q:.4f} {f / 1000:.5f}" for d, q, f in pts]) + "\r\n", encoding="ascii", errors="replace", newline="")
    return destino
