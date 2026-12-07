"""Servidor local da página interativa: clique no mapa para escolher origem e destino.

Uso:
  python src/servidor.py            # depois abra http://localhost:8000
  python src/servidor.py --porta 8080

Os cálculos usam exatamente o mesmo grafo e os mesmos algoritmos de main.py.
Servidor de uma thread só: o risco do grafo é trocado quando o raio muda,
e assim nunca há duas requisições mexendo nele ao mesmo tempo.
"""
import argparse
import json
import os
import time
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from algoritmos import a_estrela, dijkstra, metricas
from grafo import carregar_osm, grafo_de_json, haversine
from main import no_mais_proximo
from risco import aplicar_risco, ler_ocorrencias

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGINA = os.path.join(RAIZ, "web", "index.html")
GRAPHML = os.path.join(RAIZ, "data", "sp.graphml")
GRAFO_JSON = os.path.join(RAIZ, "docs", "grafo.json")
DISTANCIA_MAXIMA = 300  # m: clique mais longe que isso de qualquer rua do grafo é recusado
CELULA = 0.005  # graus (~500 m): lado da célula da grade de esquinas


class Estado:
    def __init__(self):
        area = None  # contorno do município (gerado por baixar_grafo.py)
        caminho_area = os.path.join(RAIZ, "data", "area.geojson")
        if os.path.exists(caminho_area):
            with open(caminho_area, encoding="utf-8") as f:
                area = json.load(f)
        pontos = ler_ocorrencias(os.path.join(RAIZ, "data", "ocorrencias_sp.csv"))

        # O .graphml (~280 MB) não vai para o GitHub. Sem ele, ou se o docs/grafo.json
        # for mais novo (gerado a partir dele), usa a versão compacta, que abre bem mais rápido
        # e já traz o risco calculado por exportar_web.py.
        usar_json = os.path.exists(GRAFO_JSON) and (
            not os.path.exists(GRAPHML) or os.path.getmtime(GRAFO_JSON) >= os.path.getmtime(GRAPHML))
        if usar_json:
            print("Grafo: docs/grafo.json (risco já calculado por exportar_web.py)")
            with open(GRAFO_JSON) as f:
                g = grafo_de_json(json.load(f))

            def carregar_risco(raio):
                caminho = os.path.join(RAIZ, "docs", f"risco_{raio:g}.json")
                if not os.path.exists(caminho):
                    return False  # raio sem arquivo: calcula com risco.py
                with open(caminho) as f:
                    aplicar_risco_pronto(g, json.load(f))
                return True
            self.preparar(g, pontos, area, carregar_risco=carregar_risco)
        else:
            print("Grafo: data/sp.graphml")
            g, _ = carregar_osm(GRAPHML)
            self.preparar(g, pontos, area)

    def preparar(self, g, pontos, area, n_ocorrencias=None, carregar_risco=None):
        """Separado do __init__ para a versão do navegador (Pyodide), que monta o
        grafo a partir de JSON e não recebe as ocorrências (o risco já vem pronto)."""
        self.g, self.pontos, self.area = g, pontos, area
        self.n_ocorrencias = len(pontos) if n_ocorrencias is None else n_ocorrencias
        self.carregar_risco = carregar_risco
        # grade de esquinas para achar a mais próxima de um clique sem olhar as ~200 mil
        self.grade = defaultdict(list)
        for no, (lat, lon) in g.coord.items():
            self.grade[(int(lat // CELULA), int(lon // CELULA))].append(no)
        self.riscos = {}  # raio -> risco de cada aresta, na ordem de g.arestas()
        self.perigosos = {}  # raio -> trechos da metade mais perigosa
        self.curtas = {}  # (origem, destino, raio) -> resultado da rota mais curta (não depende do α)
        self.raio = None
        self.usar_raio(100)

    def usar_raio(self, raio):
        """Calcula o risco uma vez por raio e guarda; trocar de raio depois é só copiar."""
        if raio == self.raio:
            return
        if raio in self.riscos:
            for (_, aresta), r in zip(self.g.arestas(), self.riscos[raio]):
                aresta[2] = r
        else:
            if not (self.carregar_risco and self.carregar_risco(raio)):
                aplicar_risco(self.g, self.pontos, raio=raio)
            self.riscos[raio] = [aresta[2] for _, aresta in self.g.arestas()]
            self.perigosos[raio] = self._trechos_perigosos()
        self.raio = raio

    def limites(self):
        lats = [c[0] for c in self.g.coord.values()]
        lons = [c[1] for c in self.g.coord.values()]
        return [[min(lats), min(lons)], [max(lats), max(lons)]]

    def _trechos_perigosos(self):
        """Trechos da metade mais perigosa (cada rua uma vez, não nos dois sentidos)."""
        g = self.g
        vistos, saida = set(), []
        for u, (v, _, r) in g.arestas():
            if r >= 0.5 and (v, u) not in vistos:
                vistos.add((u, v))
                (la1, lo1), (la2, lo2) = g.coord[u], g.coord[v]
                saida.append((la1, lo1, la2, lo2, r))
        return saida

    def trechos_perigosos(self, minimo=0.5, caixa=None):
        """Trechos com risco >= minimo dentro da caixa (lat_s, lon_o, lat_n, lon_l) da tela.
        A cidade inteira tem centenas de milhares; o mapa só desenha o que aparece."""
        saida = []
        for la1, lo1, la2, lo2, r in self.perigosos[self.raio]:
            if r < minimo:
                continue
            if caixa and not (caixa[0] <= la1 <= caixa[2] and caixa[1] <= lo1 <= caixa[3]):
                continue
            saida.append([round(la1, 5), round(lo1, 5), round(la2, 5), round(lo2, 5), round(r, 2)])
        return saida

    def no_mais_proximo(self, lat, lon):
        """Esquina mais próxima olhando só a célula do ponto e as 8 vizinhas.
        Como a célula (~500 m) é maior que DISTANCIA_MAXIMA, qualquer esquina
        aceitável está nessas 9 células."""
        ci, cj = int(lat // CELULA), int(lon // CELULA)
        candidatos = [no for i in (ci - 1, ci, ci + 1) for j in (cj - 1, cj, cj + 1)
                      for no in self.grade.get((i, j), ())]
        if not candidatos:  # longe de tudo: busca completa (o ponto será recusado em _nos)
            return no_mais_proximo(self.g, lat, lon)
        coord = self.g.coord
        return min(candidatos, key=lambda n: (coord[n][0] - lat) ** 2 + (coord[n][1] - lon) ** 2)

    def _nos(self, origem, destino):
        """Esquinas do grafo mais próximas dos pontos clicados (com validação)."""
        g = self.g
        o, d = self.no_mais_proximo(*origem), self.no_mais_proximo(*destino)
        for nome, ponto, no in (("Origem", origem, o), ("Destino", destino, d)):
            if haversine(ponto, g.coord[no]) > DISTANCIA_MAXIMA:
                raise ValueError(f"{nome} longe demais de uma rua a pé: escolha um ponto dentro da cidade de São Paulo.")
        if o == d:
            raise ValueError("Origem e destino caíram na mesma esquina.")
        return o, d

    def busca(self, origem, destino, alfa):
        """Árvore de busca de cada algoritmo, na ordem em que os nós foram visitados.
        Cada item é [lat_pai, lon_pai, lat, lon] (a origem aparece como [lat, lon])."""
        g = self.g
        o, d = self._nos(origem, destino)
        arred = lambda c: [round(c[0], 5), round(c[1], 5)]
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
            if chave == "curta" and (o, d, self.raio) in self.curtas:
                resultado["curta"] = self.curtas[(o, d, self.raio)]  # mexer no α não muda a rota mais curta
                continue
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
            if chave == "curta":
                if len(self.curtas) > 100:
                    self.curtas.clear()
                self.curtas[(o, d, self.raio)] = info
        return resultado


def aplicar_risco_pronto(g, ks):
    """Risco calculado antes por exportar_web.py (com risco.py): para cada trecho de
    g.por_trecho, k tal que risco = k / número de arestas, o mesmo valor exato do percentil."""
    n = sum(len(arestas) for arestas in g.adj.values())
    for arestas, k in zip(g.por_trecho, ks):
        for aresta in arestas:
            aresta[2] = k / n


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
                                 "ocorrencias": e.n_ocorrencias, "nos": len(e.g)})
            elif url.path == "/api/risco":
                e.usar_raio(float(q.get("raio", 100)))
                caixa = [float(x) for x in q["caixa"].split(",")] if "caixa" in q else None
                self._json(200, e.trechos_perigosos(float(q.get("minimo", 0.5)), caixa))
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
