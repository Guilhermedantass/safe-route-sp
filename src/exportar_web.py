"""Gera a versão estática da página interativa em docs/ (publicada no GitHub Pages).

Uso:
  python src/exportar_web.py

O GitHub Pages só serve arquivos, sem rodar servidor.py. Por isso a página
roda o mesmo Python no navegador com o Pyodide (web/worker.js): algoritmos.py,
risco.py, grafo.py, main.py e servidor.py vão para docs/py/ sem alteração, e o
grafo e as ocorrências vão em JSON (o navegador não tem osmnx nem pandas).
"""
import hashlib
import json
import os
import shutil

from grafo import carregar_osm, grafo_de_json
from risco import aplicar_risco, ler_ocorrencias

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(RAIZ, "docs")
MODULOS = ["algoritmos.py", "grafo.py", "risco.py", "main.py", "servidor.py"]
RAIOS = [50, 100, 200, 300]  # os mesmos do seletor da página


def main():
    os.makedirs(os.path.join(DOCS, "py"), exist_ok=True)

    g, _ = carregar_osm(os.path.join(RAIZ, "data", "sp.graphml"))
    nos = list(g.coord)
    indice = {no: i for i, no in enumerate(nos)}
    # rua de mão dupla (mesmo comprimento nos dois sentidos) vai uma vez só: o arquivo cai quase pela metade
    comp = {(u, a[0]): round(a[1], 1) for u, a in g.arestas()}
    mao_dupla, mao_unica = [], []
    for (u, v), c in comp.items():
        if comp.get((v, u)) == c:
            if indice[u] < indice[v]:
                mao_dupla.append([indice[u], indice[v], c])
        else:
            mao_unica.append([indice[u], indice[v], c])
    pontos = ler_ocorrencias(os.path.join(RAIZ, "data", "ocorrencias_sp.csv"))
    grafo = {
        "coord": [[round(lat, 6), round(lon, 6)] for lat, lon in (g.coord[n] for n in nos)],
        "mao_dupla": mao_dupla,
        "mao_unica": mao_unica,
        "ocorrencias": len(pontos),
    }
    with open(os.path.join(DOCS, "grafo.json"), "w") as f:
        json.dump(grafo, f, separators=(",", ":"))

    # Risco calculado aqui, uma vez, com o mesmo risco.py, sobre o grafo exatamente como a
    # página o monta. Assim o navegador não refaz a conta (era a parte mais lenta da abertura)
    # e não precisa baixar as ocorrências. Guarda k, com risco = k / número de arestas.
    g2 = grafo_de_json(json.loads(json.dumps(grafo)))
    n = sum(len(a) for a in g2.adj.values())
    for raio in RAIOS:
        aplicar_risco(g2, pontos, raio=raio)
        ks = []
        for arestas in g2.por_trecho:
            k = round(arestas[0][2] * n)
            assert all(a[2] == k / n for a in arestas), "os dois sentidos de uma rua deveriam ter o mesmo risco"
            ks.append(k)
        with open(os.path.join(DOCS, f"risco_{raio}.json"), "w") as f:
            json.dump(ks, f, separators=(",", ":"))
    antigo = os.path.join(DOCS, "ocorrencias.json")  # versões antigas da página baixavam as ocorrências
    if os.path.exists(antigo):
        os.remove(antigo)
    shutil.copy(os.path.join(RAIZ, "data", "area.geojson"), os.path.join(DOCS, "area.geojson"))

    for m in MODULOS:
        shutil.copy(os.path.join(RAIZ, "src", m), os.path.join(DOCS, "py", m))
    shutil.copy(os.path.join(RAIZ, "web", "worker.js"), os.path.join(DOCS, "worker.js"))

    with open(os.path.join(RAIZ, "web", "index.html"), encoding="utf-8") as f:
        pagina = f.read()
    # versão = resumo do conteúdo de tudo o que a página baixa: muda quando qualquer arquivo muda
    resumo = hashlib.sha1()
    for arq in (["grafo.json", "area.geojson", "worker.js"] + [f"risco_{r}.json" for r in RAIOS]
                + [f"py/{m}" for m in MODULOS]):
        with open(os.path.join(DOCS, arq), "rb") as f:
            resumo.update(f.read())
    versao = resumo.hexdigest()[:10]
    for marca, nova in (("const ESTATICO = false;", "const ESTATICO = true;"),
                        ('const VERSAO = "";', f'const VERSAO = "{versao}";')):
        assert marca in pagina, f"web/index.html precisa conter {marca!r}"
        pagina = pagina.replace(marca, nova)
    with open(os.path.join(DOCS, "index.html"), "w", encoding="utf-8") as f:
        f.write(pagina)

    arestas = 2 * len(mao_dupla) + len(mao_unica)
    print(f"{len(nos)} nós, {arestas} arestas ({len(mao_unica)} de mão única), {len(pontos)} ocorrências -> {DOCS}")


if __name__ == "__main__":
    main()
