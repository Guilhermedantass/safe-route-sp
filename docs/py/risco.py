"""Atribui um risco a cada aresta a partir de ocorrências (lat, lon).

Fonte real: base "Celulares subtraídos" da SSP-SP, preparada por
preparar_dados.py em data/ocorrencias_centro.csv.
A opção --demo usa pontos SORTEADOS, só para testar o código. Não são dados reais.
"""
import math
import random
from bisect import bisect_left
from collections import defaultdict

import pandas as pd


def ler_ocorrencias(caminho):
    """Lê o CSV gerado por preparar_dados.py (ou outro CSV/XLSX com colunas
    de latitude e longitude) e devolve lista de (lat, lon) válidos.
    Se houver a coluna 'rubrica', mantém só furtos e roubos."""
    if caminho.endswith((".xlsx", ".xls")):
        df = pd.read_excel(caminho)
    else:
        df = pd.read_csv(caminho, sep=None, engine="python", encoding="utf-8")
    if "rubrica" in df.columns:
        df = df[df["rubrica"].str.startswith(("Furto", "Roubo"), na=False)]
    col_lat = next(c for c in df.columns if "LAT" in c.upper())
    col_lon = next(c for c in df.columns if "LON" in c.upper())
    pts = []
    for lat, lon in zip(df[col_lat], df[col_lon]):
        try:
            lat, lon = float(str(lat).replace(",", ".")), float(str(lon).replace(",", "."))
        except ValueError:
            continue
        if lat != 0 and lon != 0:  # a SSP às vezes usa 0 para "sem coordenada"
            pts.append((lat, lon))
    return pts


def ocorrencias_demo(g, n=1500, n_focos=6, semente=42):
    """Gera pontos FICTÍCIOS concentrados em alguns focos (só para teste)."""
    rnd = random.Random(semente)
    nos = list(g.coord.values())
    focos = rnd.sample(nos, n_focos)
    pts = []
    for _ in range(n):
        lat, lon = rnd.choice(focos)
        pts.append((rnd.gauss(lat, 0.0012), rnd.gauss(lon, 0.0012)))
    return pts


class GradeEspacial:
    """Hash espacial: divide o plano em células quadradas de lado `celula` metros.
    Para achar os pontos a até R metros de um local (R <= celula), basta olhar
    a célula do local e as 8 vizinhas, em vez de comparar com todos os pontos."""

    def __init__(self, pontos_xy, celula):
        self.celula = celula
        self.celulas = defaultdict(list)
        for x, y in pontos_xy:
            self.celulas[(int(x // celula), int(y // celula))].append((x, y))

    def contar_no_raio(self, x, y, raio):
        cx, cy = int(x // self.celula), int(y // self.celula)
        r2 = raio * raio
        total = 0
        for i in (cx - 1, cx, cx + 1):
            for j in (cy - 1, cy, cy + 1):
                for px, py in self.celulas.get((i, j), ()):
                    if (px - x) ** 2 + (py - y) ** 2 <= r2:
                        total += 1
        return total


def _projetor(lat0):
    """Converte (lat, lon) em metros num plano local (equiretangular).
    Na escala de um bairro o erro é desprezível."""
    kx = 111_320 * math.cos(math.radians(lat0))
    ky = 110_540
    return lambda lat, lon: (lon * kx, lat * ky)


def aplicar_risco(g, pontos, raio=100.0):
    """Risco de cada trecho = quão perigosa é a vizinhança dele.

    1. Conta as ocorrências a até `raio` metros do ponto médio do trecho.
       Isso absorve o erro das coordenadas e não depende do comprimento do trecho.
    2. Normaliza por percentil: risco = fração dos trechos com contagem menor.
       Fica espalhado em [0, 1] e um único ponto extremo não achata os outros.
    """
    lat0 = sum(c[0] for c in g.coord.values()) / len(g.coord)
    proj = _projetor(lat0)
    grade = GradeEspacial((proj(lat, lon) for lat, lon in pontos), celula=raio)

    contagem = {}
    for u, aresta in g.arestas():
        v = aresta[0]
        (lat1, lon1), (lat2, lon2) = g.coord[u], g.coord[v]
        x, y = proj((lat1 + lat2) / 2, (lon1 + lon2) / 2)
        contagem[(u, v)] = grade.contar_no_raio(x, y, raio)

    ordenadas = sorted(contagem.values())
    n = len(ordenadas)
    for u, aresta in g.arestas():
        aresta[2] = bisect_left(ordenadas, contagem[(u, aresta[0])]) / n
    return contagem
