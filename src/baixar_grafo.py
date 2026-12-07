"""Baixa do OpenStreetMap as ruas (rede a pé) do município de São Paulo.
Salva também o contorno do município, que a página interativa desenha para
mostrar onde dá para clicar.

Uso:
  python src/baixar_grafo.py              # ruas + contorno (cidade inteira: ~15-30 min)
  python src/baixar_grafo.py --so-area    # só o contorno (rápido)
"""
import os
import sys

import osmnx as ox

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUGAR = "São Paulo, São Paulo, Brazil"
GRAFO = os.path.join(RAIZ, "data", "sp.graphml")
AREA = os.path.join(RAIZ, "data", "area.geojson")


def baixar_area():
    gdf = ox.geocode_to_gdf(LUGAR)
    gdf["nome"] = "São Paulo"
    with open(AREA, "w", encoding="utf-8") as f:
        f.write(gdf[["nome", "geometry"]].to_json())
    print(f"Contorno: {gdf.loc[0, 'display_name']} -> {AREA}")
    return gdf.loc[0, "geometry"]


def baixar_ruas(poligono):
    ox.settings.requests_timeout = 600
    G = ox.graph_from_polygon(poligono, network_type="walk")
    ox.save_graphml(G, GRAFO)
    print(f"{len(G.nodes)} nós, {len(G.edges)} arestas -> {GRAFO}")


if __name__ == "__main__":
    os.makedirs(os.path.join(RAIZ, "data"), exist_ok=True)
    poligono = baixar_area()
    if "--so-area" not in sys.argv:
        baixar_ruas(poligono)
