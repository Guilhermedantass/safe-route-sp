"""Servidor local da página interativa: clique no mapa para escolher origem e destino.

Uso:
  python src/servidor.py            # depois abra http://localhost:8000
  python src/servidor.py --porta 8080

Os cálculos usam exatamente o mesmo grafo e os mesmos algoritmos de main.py.
Servidor de uma thread só: o risco do grafo é recalculado quando o raio muda,
e assim nunca há duas requisições mexendo nele ao mesmo tempo.
"""
import argparse
import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from algoritmos import a_estrela, dijkstra, metricas
from grafo import carregar_osm, haversine
from main import no_mais_proximo
from risco import aplicar_risco, ler_ocorrencias

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGINA = os.path.join(RAIZ, "web", "index.html")
DISTANCIA_MAXIMA = 300  # m: clique mais longe que isso de qualquer rua do grafo é recusado


class Estado:
    def __init__(self):
        self.g, _ = carregar_osm(os.path.join(RAIZ, "data", "centro_sp.graphml"))
        self.pontos = ler_ocorrencias(os.path.join(RAIZ, "data", "ocorrencias_centro.csv"))
        caminho_area = os.path.join(RAIZ, "data", "area.geojson")
        self.area = None  # contorno dos distritos (gerado por baixar_grafo.py)
        if os.path.exists(caminho_area):
            with open(caminho_area, encoding="utf-8") as f:
                self.area = json.load(f)
        self.raio = None
        self.usar_raio(100)

    def usar_raio(self, raio):
        if raio != self.raio:
            aplicar_risco(self.g, self.pontos, raio=raio)
            self.raio = raio

    def limites(self):
        lats = [c[0] for c in self.g.coord.values()]
        lons = [c[1] for c in self.g.coord.values()]
        return [[min(lats), min(lons)], [max(lats), max(lons)]]

    def trechos_perigosos(self):
        """Trechos da metade mais perigosa, para desenhar a camada de risco."""
        g = self.g
        vistos, saida = set(), []
        for u, (v, _, r) in g.arestas():
            if r >= 0.5 and (v, u) not in vistos:
                vistos.add((u, v))
                saida.append([*g.coord[u], *g.coord[v], round(r, 3)])
        return saida

    def _nos(self, origem, destino):
        """Esquinas do grafo mais próximas dos pontos clicados (com validação)."""
        g = self.g
        o, d = no_mais_proximo(g, *origem), no_mais_proximo(g, *destino)
        for nome, ponto, no in (("Origem", origem, o), ("Destino", destino, d)):
            if haversine(ponto, g.coord[no]) > DISTANCIA_MAXIMA:
                raise ValueError(f"{nome} fora da área: clique dentro do contorno dos distritos.")
        if o == d:
            raise ValueError("Origem e destino caíram na mesma esquina.")
        return o, d

    def busca(self, origem, destino, alfa):
        """Árvore de busca de cada algoritmo, na ordem em que os nós foram visitados.
        Cada item é [lat_pai, lon_pai, lat, lon] (a origem aparece como [lat, lon])."""
        g = self.g
        o, d = self._nos(origem, destino)
        arred = lambda c: [round(c[0], 6), round(c[1], 6)]
        resultado = {}
        for nome, alg in (("dijkstra", dijkstra), ("astar", a_estrela)):
            caminho, visitados = alg(g, o, d, alfa)
            arvore = [arred(g.coord[u]) if pai is None else arred(g.coord[pai]) + arred(g.coord[u])
                      for u, pai in visitados.items()]
            resultado[nome] = {"arvore": arvore, "caminho": [arred(g.coord[n]) for n in caminho or []]}
        resultado["total_nos"] = len(g)
        return resultado

    def rota(self, origem, destino, alfa):
        g = self.g
        o, d = self._nos(origem, destino)

        resultado = {}
        for chave, a in (("curta", 0.0), ("segura", alfa)):
            info = {}
            for nome, alg in (("dijkstra", dijkstra), ("astar", a_estrela)):
                t = time.perf_counter()
                caminho, visitados = alg(g, o, d, a)
                info[nome] = {"visitados": len(visitados), "ms": round((time.perf_counter() - t) * 1000, 2)}
            if caminho is None:
                raise ValueError("Não existe caminho entre esses pontos no grafo.")
            dist, risco = metricas(g, caminho)
            # perfil da rota: [comprimento, risco] de cada trecho, na ordem do percurso
            perfil = []
            for u, v in zip(caminho, caminho[1:]):
                comp, r = next((c, r) for w, c, r in g.adj[u] if w == v)
                perfil.append([round(comp, 1), round(r, 3)])
            info.update({
                "perfil": perfil,
                "coords": [g.coord[n] for n in caminho],
                "distancia": round(dist),
                "risco_medio": round(risco / dist, 3) if dist else 0,
            })
            resultado[chave] = info
        return resultado


class Handler(BaseHTTPRequestHandler):
    estado = None

    def _json(self, codigo, dados):
        corpo = json.dumps(dados).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        e = self.estado
        try:
            if url.path in ("/", "/index.html"):
                with open(PAGINA, "rb") as f:
                    corpo = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)
            elif url.path == "/api/info":
                self._json(200, {"limites": e.limites(), "area": e.area,
                                 "ocorrencias": len(e.pontos), "nos": len(e.g)})
            elif url.path == "/api/risco":
                e.usar_raio(float(q.get("raio", 100)))
                self._json(200, e.trechos_perigosos())
            elif url.path == "/api/rota":
                e.usar_raio(float(q.get("raio", 100)))
                origem = (float(q["olat"]), float(q["olon"]))
                destino = (float(q["dlat"]), float(q["dlon"]))
                self._json(200, e.rota(origem, destino, float(q.get("alfa", 5))))
            elif url.path == "/api/busca":
                e.usar_raio(float(q.get("raio", 100)))
                origem = (float(q["olat"]), float(q["olon"]))
                destino = (float(q["dlat"]), float(q["dlon"]))
                self._json(200, e.busca(origem, destino, float(q.get("alfa", 0))))
            else:
                self._json(404, {"erro": "não encontrado"})
        except (KeyError, ValueError) as err:
            self._json(400, {"erro": str(err)})

    def log_message(self, *args):
        pass  # sem log a cada requisição


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--porta", type=int, default=8000)
    args = p.parse_args()
    print("Carregando grafo e ocorrências...")
    Handler.estado = Estado()
    print(f"Pronto. Abra http://localhost:{args.porta}  (Ctrl+C para parar)")
    HTTPServer(("127.0.0.1", args.porta), Handler).serve_forever()


if __name__ == "__main__":
    main()
