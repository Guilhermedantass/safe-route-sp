# Rota mais curta x rota mais segura — São Paulo (capital)

Trabalho de Estrutura de Dados 2 (grafos). Ruas do OpenStreetMap viram um grafo;
furtos e roubos de celular registrados pela SSP-SP viram o risco de cada trecho;
Dijkstra e A* (implementados à mão) encontram a rota mais curta e a mais segura.

**Página online:** https://guilhermedantass.github.io/safe-route-sp/ (a mesma página interativa do `servidor.py`, rodando o Python no navegador)  
**Mapa estático:** https://guilhermedantass.github.io/safe-route-sp/mapa.html (Praça da Sé → Praça da República, gerado por `src/main.py`)

## Instalação (uma vez)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Dados (uma vez)

O repositório já traz tudo o que a página interativa precisa: as ocorrências
filtradas (`data/ocorrencias_sp.csv`) e o grafo da cidade em versão compacta
(`docs/grafo.json`, 11 MB), com o risco de cada rua já calculado
(`docs/risco_<raio>.json`). Depois de instalar, `servidor.py` já funciona.

O grafo completo do OSMnx (`data/sp.graphml`, ~280 MB) fica de fora por passar do
limite do GitHub. Ele só é necessário para `main.py` e para atualizar as ruas
(passo 1: ~5 min, ~4,5 GB de RAM). Os passos 2 e 3 servem para atualizar as ocorrências.

```bash
# 1. Ruas e contorno do município de São Paulo (OpenStreetMap; a cidade inteira demora)
.venv/bin/python src/baixar_grafo.py

# 2. Boletins de ocorrência da SSP-SP (108 MB)
mkdir -p data/ssp
curl -L -o data/ssp/CelularesSubtraidos_2025.xlsx \
  https://www.ssp.sp.gov.br/assets/estatistica/transparencia/baseDados/celularesSub/CelularesSubtraidos_2025.xlsx

# 3. Filtra as ocorrências da cidade e remove BOs duplicados (~2 min)
.venv/bin/python src/preparar_dados.py data/ssp/CelularesSubtraidos_2025.xlsx
```

## Página interativa

```bash
.venv/bin/python src/servidor.py     # depois abra http://localhost:8000  (Ctrl+C para parar)
```

Digite os endereços de origem e destino (com sugestões enquanto digita) ou
clique no mapa. Os pontos podem ser arrastados; o controle de α e a escala do risco recalculam a rota na hora.
O painel mostra distância, risco médio e nós visitados por Dijkstra e A*.
O botão **"Animar a busca"** abre dois mapas lado a lado e desenha, na ordem
real das visitas, a árvore de busca do Dijkstra e a do A* para a rota atual.

Links diretos (bons para a apresentação):

- `http://localhost:8000/?o=-23.5265,-46.6420&d=-23.5690,-46.6200`: abre com a rota Bom Retiro → Cambuci calculada
- acrescente `&anim=curta` ou `&anim=segura` para abrir direto na animação

## Publicar no GitHub Pages

O GitHub Pages só serve arquivos, então a página online não usa o `servidor.py`:
o [Pyodide](https://pyodide.org) roda no navegador (num Web Worker, `web/worker.js`)
os mesmos `algoritmos.py`, `risco.py` e `servidor.py`, e o grafo e as ocorrências
vão em JSON. O risco de cada rua, que não depende de onde o visitante clica, é
calculado antes por `exportar_web.py` (com o mesmo `risco.py`) para os quatro raios
do seletor; o navegador só baixa o resultado. As rotas são calculadas no próprio
navegador pelo `algoritmos.py`. Depois de
mudar o código ou os dados:

```bash
.venv/bin/python src/exportar_web.py   # regenera docs/ (página, py/, grafo.json, risco_<raio>.json; precisa de data/sp.graphml)
.venv/bin/python src/main.py && cp mapa.html docs/mapa.html   # se quiser atualizar o mapa estático
git add docs src web && git commit -m "Atualiza página" && git push
```

A planilha da SSP não é necessária para isso: só `preparar_dados.py` a lê.

## Rodar pelo terminal

```bash
.venv/bin/python src/main.py                     # padrão: alfa 5, raio 100 m
.venv/bin/python src/main.py --alfa 10           # prioriza mais a segurança
.venv/bin/python src/main.py --raio 50           # risco na escala da rua (300 = da região)
.venv/bin/python src/main.py --demo              # crimes FICTÍCIOS, só para testar o código
```

Depois abra `mapa.html` no navegador.

| Opção | O que faz | Padrão |
|---|---|---|
| `--alfa` | peso da segurança: `peso = comprimento × (1 + alfa × risco)`. 0 = só distância | 5 |
| `--raio` | raio (m) em volta de cada trecho usado para contar as ocorrências | 100 |
| `--ocorrencias` | CSV gerado por `preparar_dados.py` | `data/ocorrencias_sp.csv` |
| `--demo` | usa ocorrências sorteadas (não são dados reais) | desligado |

Origem e destino (Praça da Sé → Praça da República) ficam em `src/main.py`
(`PRACA_DA_SE`, `PRACA_DA_REPUBLICA`).

## Arquivos

- `src/grafo.py` — grafo em lista de adjacência + distância haversine
- `src/algoritmos.py` — Dijkstra e A* com heap binário
- `src/risco.py` — risco por raio (grade espacial) normalizado por percentil
- `src/preparar_dados.py` — limpa a planilha da SSP
- `src/baixar_grafo.py` — baixa as ruas e o contorno dos distritos (`--so-area`: só o contorno)
- `src/main.py` — compara as rotas e gera `mapa.html`
- `src/servidor.py` + `web/index.html` — página interativa (Leaflet)
- `src/exportar_web.py` + `web/worker.js` — versão do GitHub Pages em `docs/`
  (`servidor.py` também usa `docs/grafo.json` quando não há `data/sp.graphml`, ou quando o JSON é mais novo)

A busca de endereços usa o [Photon](https://photon.komoot.io), geocodificador
gratuito feito sobre o OpenStreetMap. Só o texto digitado (ou o ponto clicado,
para mostrar o nome da rua) é enviado a ele.

## Limitações dos dados

A SSP avisa que a base de celulares subtraídos não é estatística oficial: é bruta,
só contém crimes registrados em BO e parte dos registros não tem coordenada.
