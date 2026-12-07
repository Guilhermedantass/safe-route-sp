"""Dijkstra e A* implementados à mão, com heap binário (heapq).

Peso de cada aresta: comprimento * (1 + alfa * risco)
  alfa = 0  -> caminho mais curto
  alfa > 0  -> troca distância por segurança

As duas funções devolvem (caminho, visitados). `visitados` é um dicionário
nó -> pai no momento em que o nó foi fechado (retirado do heap pela 1ª vez).
Como dicionários do Python preservam a ordem de inserção, ele guarda a ordem
exata da busca e a árvore de busca, usadas na animação da página.
"""
import heapq

from grafo import haversine


def peso(comprimento, risco, alfa):
    return comprimento * (1 + alfa * risco)


def _reconstruir(pai, origem, destino):
    if destino not in pai and destino != origem:
        return None
    caminho = [destino]
    while caminho[-1] != origem:
        caminho.append(pai[caminho[-1]])
    return caminho[::-1]


def dijkstra(g, origem, destino, alfa=0.0):
    dist = {origem: 0.0}
    pai = {}
    visitados = {}
    heap = [(0.0, origem)]
    while heap:
        d, u = heapq.heappop(heap)
        if u in visitados:
            continue  # entrada velha no heap (lazy deletion)
        visitados[u] = pai.get(u)  # origem tem pai None
        if u == destino:
            break
        for v, comp, risco in g.adj[u]:
            nd = d + peso(comp, risco, alfa)
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                pai[v] = u
                heapq.heappush(heap, (nd, v))
    return _reconstruir(pai, origem, destino), visitados


def a_estrela(g, origem, destino, alfa=0.0):
    """Heurística: distância em linha reta até o destino.
    É admissível porque peso >= comprimento >= linha reta (risco >= 0)."""
    alvo = g.coord[destino]
    h = lambda n: haversine(g.coord[n], alvo)
    custo = {origem: 0.0}
    pai = {}
    visitados = {}
    heap = [(h(origem), origem)]
    while heap:
        _, u = heapq.heappop(heap)
        if u in visitados:
            continue
        visitados[u] = pai.get(u)  # origem tem pai None
        if u == destino:
            break
        for v, comp, risco in g.adj[u]:
            nc = custo[u] + peso(comp, risco, alfa)
            if nc < custo.get(v, float("inf")):
                custo[v] = nc
                pai[v] = u
                heapq.heappush(heap, (nc + h(v), v))
    return _reconstruir(pai, origem, destino), visitados


def metricas(g, caminho):
    """Distância total (m) e risco acumulado (risco * comprimento) de um caminho."""
    dist = risco_total = 0.0
    for u, v in zip(caminho, caminho[1:]):
        for w, comp, risco in g.adj[u]:
            if w == v:
                dist += comp
                risco_total += risco * comp
                break
    return dist, risco_total
