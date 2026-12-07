"""Gera a versão estática da página interativa em docs/ (publicada no GitHub Pages).

Uso:
  python src/exportar_web.py

O GitHub Pages só serve arquivos, sem rodar servidor.py. Por isso a página
roda o mesmo Python no navegador com o Pyodide: algoritmos.py, risco.py,
grafo.py, main.py e servidor.py vão para docs/py/ sem alteração, e o grafo
e as ocorrências vão em JSON (o navegador não tem osmnx nem pandas).
"""
import json
import os
import shutil

from grafo import carregar_osm
from risco import ler_ocorrencias

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(RAIZ, "docs")
MODULOS = ["algoritmos.py", "grafo.py", "risco.py", "main.py", "servidor.py"]


def main():
    os.makedirs(os.path.join(DOCS, "py"), exist_ok=True)

    g, _ = carregar_osm(os.path.join(RAIZ, "data", "centro_sp.graphml"))
    nos = list(g.coord)
    indice = {no: i for i, no in enumerate(nos)}
    grafo = {
        "coord": [[round(lat, 7), round(lon, 7)] for lat, lon in (g.coord[n] for n in nos)],
        "arestas": [[indice[u], indice[a[0]], round(a[1], 2)] for u, a in g.arestas()],
    }
    pontos = ler_ocorrencias(os.path.join(RAIZ, "data", "ocorrencias_centro.csv"))
    with open(os.path.join(DOCS, "grafo.json"), "w") as f:
        json.dump(grafo, f, separators=(",", ":"))
    with open(os.path.join(DOCS, "ocorrencias.json"), "w") as f:
        json.dump([[round(lat, 6), round(lon, 6)] for lat, lon in pontos], f, separators=(",", ":"))
    shutil.copy(os.path.join(RAIZ, "data", "area.geojson"), os.path.join(DOCS, "area.geojson"))

    for m in MODULOS:
        shutil.copy(os.path.join(RAIZ, "src", m), os.path.join(DOCS, "py", m))

    with open(os.path.join(RAIZ, "web", "index.html"), encoding="utf-8") as f:
        pagina = f.read()
    marca = "const ESTATICO = false;"
    assert marca in pagina, f"web/index.html precisa conter {marca!r}"
    with open(os.path.join(DOCS, "index.html"), "w", encoding="utf-8") as f:
        f.write(pagina.replace(marca, "const ESTATICO = true;"))

    print(f"{len(nos)} nós, {len(grafo['arestas'])} arestas, {len(pontos)} ocorrências -> {DOCS}")


if __name__ == "__main__":
    main()
