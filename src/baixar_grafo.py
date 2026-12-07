"""Baixa do OpenStreetMap as ruas (rede a pé) do Centro de SP:
os 8 distritos da Subprefeitura da Sé. Salva também o contorno dos distritos,
que a página interativa desenha para mostrar onde dá para clicar.

Uso:
  python src/baixar_grafo.py              # ruas + contorno
  python src/baixar_grafo.py --so-area    # só o contorno (rápido)
"""
import os
import sys

import osmnx as ox

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISTRITOS = ["Sé", "República", "Bela Vista", "Bom Retiro", "Cambuci",
             "Consolação", "Liberdade", "Santa Cecília"]
BAIRROS = [f"{d}, São Paulo, Brazil" for d in DISTRITOS]


def baixar_area():
    gdf = ox.geocode_to_gdf(BAIRROS)
    gdf["nome"] = DISTRITOS  # geocode_to_gdf devolve na mesma ordem da consulta
    destino = os.path.join(RAIZ, "data", "area.geojson")
    with open(destino, "w", encoding="utf-8") as f:
        f.write(gdf[["nome", "geometry"]].to_json())
    print(f"Contorno de {len(gdf)} distritos -> {destino}")


def baixar_ruas():
    G = ox.graph_from_place(BAIRROS, network_type="walk")
    destino = os.path.join(RAIZ, "data", "centro_sp.graphml")
    ox.save_graphml(G, destino)
    print(f"{len(G.nodes)} nós, {len(G.edges)} arestas -> {destino}")


if __name__ == "__main__":
    os.makedirs(os.path.join(RAIZ, "data"), exist_ok=True)
    baixar_area()
    if "--so-area" not in sys.argv:
        baixar_ruas()
