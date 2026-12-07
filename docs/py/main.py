"""Rota mais curta x rota mais segura em São Paulo (capital).

Uso:
  python src/main.py                 # dados reais da SSP (data/ocorrencias_sp.csv)
  python src/main.py --alfa 10       # prioriza mais a segurança
  python src/main.py --demo          # ocorrências fictícias, só para testar o código
"""
import argparse
import os
import time

import folium

from algoritmos import a_estrela, dijkstra, metricas
from grafo import carregar_osm
from risco import aplicar_risco, ler_ocorrencias, ocorrencias_demo

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Pontos de referência (lat, lon)
PRACA_DA_SE = (-23.5503, -46.6339)
PRACA_DA_REPUBLICA = (-23.5434, -46.6427)


def no_mais_proximo(g, lat, lon):
    return min(g.coord, key=lambda n: (g.coord[n][0] - lat) ** 2 + (g.coord[n][1] - lon) ** 2)


def cronometrar(f, *args):
    t = time.perf_counter()
    r = f(*args)
    return r, (time.perf_counter() - t) * 1000


def cor_risco(r):
    if r < 0.25:
        return "#2e7d32"
    if r < 0.5:
        return "#f9a825"
    if r < 0.75:
        return "#ef6c00"
    return "#c62828"


def gerar_mapa(g, rota_curta, rota_segura, saida):
    # Fundos da Esri: funcionam sem chave de API e com o HTML aberto direto do disco
    # (OpenStreetMap dá 403 em file://; CARTO agora exige chave)
    esri = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
    m = folium.Map(location=PRACA_DA_SE, zoom_start=15, tiles=None)
    folium.TileLayer(esri.format("World_Street_Map"), name="Ruas (com nomes)",
                     attr="Tiles &copy; Esri &mdash; Esri, HERE, Garmin, OpenStreetMap contributors").add_to(m)
    folium.TileLayer(esri.format("Canvas/World_Light_Gray_Base"), name="Cinza (destaca o risco)",
                     attr="Tiles &copy; Esri &mdash; Esri, HERE, Garmin").add_to(m)
    # só os trechos da metade mais perigosa, e só em volta das rotas (a cidade inteira não cabe num HTML)
    pontos = [g.coord[n] for n in rota_curta + rota_segura]
    margem = 0.01  # graus, ~1 km
    lat_min, lat_max = min(p[0] for p in pontos) - margem, max(p[0] for p in pontos) + margem
    lon_min, lon_max = min(p[1] for p in pontos) - margem, max(p[1] for p in pontos) + margem
    perto = lambda c: lat_min <= c[0] <= lat_max and lon_min <= c[1] <= lon_max
    for u, (v, _, r) in g.arestas():
        if r >= 0.5 and perto(g.coord[u]):
            folium.PolyLine([g.coord[u], g.coord[v]], color=cor_risco(r), weight=2, opacity=0.6).add_to(m)
    folium.PolyLine([g.coord[n] for n in rota_curta], color="#1565c0", weight=6,
                    tooltip="Mais curta").add_to(m)
    folium.PolyLine([g.coord[n] for n in rota_segura], color="#6a1b9a", weight=6, dash_array="8",
                    tooltip="Mais segura").add_to(m)
    folium.Marker(g.coord[rota_curta[0]], tooltip="Origem", icon=folium.Icon(color="green")).add_to(m)
    folium.Marker(g.coord[rota_curta[-1]], tooltip="Destino", icon=folium.Icon(color="red")).add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    m.save(saida)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ocorrencias", default=os.path.join(RAIZ, "data", "ocorrencias_sp.csv"),
                   help="CSV gerado por preparar_dados.py")
    p.add_argument("--demo", action="store_true", help="usar ocorrências FICTÍCIAS (teste)")
    p.add_argument("--alfa", type=float, default=5.0, help="peso da segurança (0 = só distância)")
    p.add_argument("--raio", type=float, default=100.0, help="raio (m) usado para medir o risco de cada trecho")
    args = p.parse_args()

    if not args.demo and not os.path.exists(args.ocorrencias):
        p.error(f"{args.ocorrencias} não existe. Rode antes: "
                "python src/preparar_dados.py data/ssp/CelularesSubtraidos_2025.xlsx")

    g, G_osm = carregar_osm(os.path.join(RAIZ, "data", "sp.graphml"))
    print(f"Grafo: {len(g)} nós, {sum(len(a) for a in g.adj.values())} arestas")

    if args.demo:
        pontos = ocorrencias_demo(g)
        print(f"ATENÇÃO: usando {len(pontos)} ocorrências FICTÍCIAS de demonstração")
    else:
        pontos = ler_ocorrencias(args.ocorrencias)
        print(f"Ocorrências reais (SSP-SP, furtos e roubos de celular): {len(pontos)}")
    aplicar_risco(g, pontos, raio=args.raio)

    origem = no_mais_proximo(g, *PRACA_DA_SE)
    destino = no_mais_proximo(g, *PRACA_DA_REPUBLICA)

    print("\nAlgoritmo        alfa   nós visitados   tempo (ms)   distância (m)   risco")
    resultados = {}
    for nome, alg in [("Dijkstra", dijkstra), ("A*", a_estrela)]:
        for alfa in (0.0, args.alfa):
            (caminho, vis), ms = cronometrar(alg, g, origem, destino, alfa)
            d, r = metricas(g, caminho)
            resultados[(nome, alfa)] = caminho
            print(f"{nome:<15} {alfa:>5.1f}   {len(vis):>13}   {ms:>10.1f}   {d:>13.0f}   {r:>5.1f}")

    curta, segura = resultados[("A*", 0.0)], resultados[("A*", args.alfa)]
    (d0, r0), (d1, r1) = metricas(g, curta), metricas(g, segura)
    if r0 > 0:
        print(f"\nRota segura: {100 * (d1 / d0 - 1):+.1f}% de distância, {100 * (r1 / r0 - 1):+.1f}% de risco")

    print("\nTrade-off (A*):   alfa   distância (m)   risco   risco médio")
    for alfa in (0, 1, 2, 5, 10, 20, 50):
        caminho, _ = a_estrela(g, origem, destino, alfa)
        d, r = metricas(g, caminho)
        print(f"{'':<17}{alfa:>4}   {d:>13.0f}   {r:>5.0f}   {r / d:>11.2f}")

    saida = os.path.join(RAIZ, "mapa.html")
    gerar_mapa(g, curta, segura, saida)
    print(f"Mapa salvo em {saida}")


if __name__ == "__main__":
    main()
