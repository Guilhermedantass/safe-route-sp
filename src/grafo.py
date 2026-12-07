"""Estrutura de grafo própria (lista de adjacência), carregada a partir do OSM."""
import math

import osmnx as ox


class Grafo:
    def __init__(self):
        self.coord = {}  # nó -> (lat, lon)
        self.adj = {}    # nó -> lista de [vizinho, comprimento_m, risco]

    def add_no(self, no, lat, lon):
        self.coord[no] = (lat, lon)
        self.adj.setdefault(no, [])

    def add_aresta(self, u, v, comprimento):
        self.adj[u].append([v, comprimento, 0.0])

    def arestas(self):
        for u, lista in self.adj.items():
            for aresta in lista:
                yield u, aresta

    def __len__(self):
        return len(self.adj)


def haversine(a, b):
    """Distância em metros entre dois pontos (lat, lon)."""
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def carregar_osm(caminho_graphml):
    """Lê o arquivo do OSMnx e converte para a nossa estrutura.
    Retorna também o grafo do OSMnx (usado só para buscas espaciais)."""
    G_osm = ox.load_graphml(caminho_graphml)
    g = Grafo()
    for no, d in G_osm.nodes(data=True):
        g.add_no(no, d["y"], d["x"])
    # multigrafo: entre u e v pode haver mais de um trecho; ficamos com o mais curto
    melhor = {}
    for u, v, d in G_osm.edges(data=True):
        if (u, v) not in melhor or d["length"] < melhor[(u, v)]:
            melhor[(u, v)] = d["length"]
    for (u, v), comp in melhor.items():
        g.add_aresta(u, v, comp)
    return g, G_osm


def grafo_de_json(dados):
    """Monta o grafo a partir da versão compacta gerada por exportar_web.py
    (docs/grafo.json): só posição das esquinas e comprimento dos trechos.
    Rua de mão dupla vem uma vez só e vira duas arestas.
    Guarda em g.por_trecho as arestas de cada trecho do arquivo, na mesma ordem,
    para receber o risco já calculado (docs/risco_<raio>.json)."""
    g = Grafo()
    for i, (lat, lon) in enumerate(dados["coord"]):
        g.add_no(i, lat, lon)
    g.por_trecho = []
    for u, v, comp in dados["mao_dupla"]:
        g.add_aresta(u, v, comp)
        g.add_aresta(v, u, comp)
        g.por_trecho.append((g.adj[u][-1], g.adj[v][-1]))
    for u, v, comp in dados["mao_unica"]:
        g.add_aresta(u, v, comp)
        g.por_trecho.append((g.adj[u][-1],))
    return g
