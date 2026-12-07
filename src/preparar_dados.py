"""Converte a planilha bruta da SSP-SP num CSV só com as ocorrências da cidade de São Paulo.

Fonte: SSP-SP, Transparência > Consultas > "Celulares subtraídos"
  https://www.ssp.sp.gov.br/assets/estatistica/transparencia/baseDados/celularesSub/CelularesSubtraidos_2025.xlsx

A base é bruta: um mesmo BO aparece em várias linhas (uma por objeto/vínculo).
Aqui cada BO vira uma única ocorrência.

Uso:
  python src/preparar_dados.py data/ssp/CelularesSubtraidos_2025.xlsx
"""
import csv
import os
import sys

import geopandas as gpd
import openpyxl
from shapely import Point
from shapely.prepared import prep

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARGEM = 0.002  # graus (~200 m) em volta do contorno: ruas da divisa também contam o que está do outro lado
DESTINO = os.path.join(RAIZ, "data", "ocorrencias_sp.csv")


def main(caminho_xlsx):
    # contorno do município, salvo por baixar_grafo.py
    area = gpd.read_file(os.path.join(RAIZ, "data", "area.geojson")).geometry.union_all().buffer(MARGEM)
    dentro = prep(area)
    lon_min, lat_min, lon_max, lat_max = area.bounds

    wb = openpyxl.load_workbook(caminho_xlsx, read_only=True)
    ws = next(w for w in wb.worksheets if w.title.upper().startswith("CELULAR"))
    linhas = ws.iter_rows(values_only=True)
    cab = {nome: i for i, nome in enumerate(next(linhas))}

    vistos = set()
    saida = []
    total = sem_coord = 0
    for r in linhas:
        total += 1
        try:
            lat, lon = float(r[cab["LATITUDE"]]), float(r[cab["LONGITUDE"]])
        except (TypeError, ValueError):
            sem_coord += 1
            continue
        if not (lat_min <= lat <= lat_max and lon_min <= lon <= lon_max) or not dentro.contains(Point(lon, lat)):
            continue
        bo = (r[cab["ID_DELEGACIA"]], r[cab["ANO_BO"]], r[cab["NUM_BO"]])
        if bo in vistos:
            continue
        vistos.add(bo)
        hora = r[cab["HORA_OCORRENCIA"]]
        saida.append({
            "lat": lat,
            "lon": lon,
            "data": str(r[cab["DATA_OCORRENCIA_BO"]])[:10],
            "hora": hora.hour if hasattr(hora, "hour") else "",
            "rubrica": r[cab["RUBRICA"]],
            "local": r[cab["DESCR_TIPOLOCAL"]],
        })

    with open(DESTINO, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(saida[0]))
        w.writeheader()
        w.writerows(saida)
    print(f"Linhas lidas: {total} | sem coordenada: {sem_coord}")
    print(f"BOs únicos na cidade: {len(saida)} -> {DESTINO}")


if __name__ == "__main__":
    main(sys.argv[1])
