# Safe Route - São Paulo

> **Repositório do projeto final de Estrutura de Dados II.**
> Ruas de São Paulo passam por um grafo e furtos e roubos de celular registrados pela SSP-SP definem o risco de cada trecho. Dijkstra e A* encontram rotas que equilibram distância e segurança.

**Página interativa** -> https://guilhermedantass.github.io/safe-route-sp/

**Mapa estático** -> https://guilhermedantass.github.io/safe-route-sp/mapa.html

**Vídeo de apresentação (até 15 min)** -> `https://youtu.be/LINK-DO-VIDEO`

## Equipe

| Nome completo | Matrícula | Participação no trabalho |
| --- | --- | --- |
| Elison Guilherme Dantas Martins | 20230022131 | Coleta e preparação dos dados, implementação dos algoritmos, página web e apresentação |
| João Victor do Nascimento Ribeiro de Andrade| 20230071207 | Idealização do projeto e dos requisitos, organização do grupo e das responsabilidades dos membros |
| Paulo Vinícius de Mendonça Carvalho | 20250070708 | Idealização e teste do projeto, edição e adequação para o envio |

## O problema

Uma pessoa pode circular a pé pela cidade escolhendo apenas o caminho mais curto ou considerando a ocorrência de crimes no trajeto. Este projeto modela as vias de São Paulo como um grafo ponderado e compara as duas decisões.

1. Qual é o menor caminho entre dois pontos da cidade?
2. Como a rota muda quando distância e risco passam a ser considerados juntos?
3. Quanto trabalho o A* economiza em relação ao Dijkstra para chegar a uma resposta semelhante?

Cada aresta recebe:

```text
peso = comprimento * (1 + alfa * risco)
```

O parâmetro `alfa` controla o trade-off. Com `alfa = 0`, o algoritmo minimiza apenas a distância. Valores maiores priorizam trechos mais seguros.

## O que a página permite

A página publicada em `docs/` roda inteira no navegador, sem executar um servidor Python.

| Recurso | O que o visitante faz | Conteúdo da disciplina |
| --- | --- | --- |
| Origem e destino | Digita endereços, escolhe uma sugestão ou clica no mapa | Modelagem do problema |
| Rota curta | Calcula o menor caminho considerando apenas a distância | Dijkstra e A* |
| Rota segura | Ajusta o parâmetro `alfa` e a escala do raio de risco | Função de custo ponderada |
| Comparação | Visualiza distância, risco médio e nós visitados pelos algoritmos | Análise de algoritmos |
| Animar a busca | Acompanha a ordem real de visita dos nós pelo Dijkstra e pelo A* | Fila de prioridades e árvores de busca |

## Resultados

O grafo publicado é formado pela malha viária compactada usada pela página.

| Medida | Valor |
| --- | --- |
| Nós do grafo | 216.901 |
| Arestas do grafo | 614.332 |
| Ocorrências usadas | 133.259 |
| Escalas de raio disponíveis | 50 m, 100 m, 200 m e 300 m |

Dijkstra e A* são implementados diretamente no projeto, com uma fila de prioridades baseada em `heapq`. A* usa a distância em linha reta até o destino como heurística. Como o risco não reduz o comprimento físico de uma aresta, essa heurística continua admissível.

## Estrutura do repositório

```text
.
├── README.md
├── requirements.txt
├── data/
│   ├── ocorrencias_sp.csv
│   └── area.geojson
├── src/
│   ├── grafo.py
│   ├── algoritmos.py
│   ├── risco.py
│   ├── preparar_dados.py
│   ├── baixar_grafo.py
│   ├── main.py
│   ├── servidor.py
│   └── exportar_web.py
├── web/
│   ├── index.html
│   └── worker.js
└── docs/
    ├── index.html
    ├── mapa.html
    ├── grafo.json
    ├── risco_50.json
    ├── risco_100.json
    ├── risco_200.json
    ├── risco_300.json
    ├── area.geojson
    ├── worker.js
    └── py/
```

## Como reproduzir

### Instalação

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### Página interativa local

```bash
.venv/bin/python src/servidor.py
```

Depois, acesse http://localhost:8000. O servidor pode ser encerrado com `Ctrl+C`.

### Executar no terminal

```bash
.venv/bin/python src/main.py
.venv/bin/python src/main.py --alfa 10
.venv/bin/python src/main.py --raio 50
.venv/bin/python src/main.py --demo
```

Por padrão, a rota entre a Praça da Sé e a Praça da República é comparada com `alfa = 5` e `raio = 100 m`. A opção `--demo` usa ocorrências fictícias apenas para testes.

| Opção | O que faz | Padrão |
| --- | --- | --- |
| `--alfa` | Peso da segurança na aresta | `5` |
| `--raio` | Raio usado para contar ocorrências | `100 m` |
| `--ocorrencias` | CSV de ocorrências | `data/ocorrencias_sp.csv` |
| `--demo` | Usa ocorrências fictícias | desativado |

### Atualizar os dados

O grafo completo do OSMnx é necessário apenas para atualizar o grafo publicado.

```bash
# 1. Baixar ruas e contorno de São Paulo
.venv/bin/python src/baixar_grafo.py

# 2. Preparar uma nova planilha da SSP-SP
.venv/bin/python src/preparar_dados.py data/ssp/CelularesSubtraidos_2025.xlsx

# 3. Regerar a versão publicada no navegador
.venv/bin/python src/exportar_web.py

# 4. Atualizar o mapa estático, se necessário
.venv/bin/python src/main.py
cp mapa.html docs/mapa.html
```

O arquivo `data/sp.graphml` não é versionado por ultrapassar o limite de tamanho do GitHub.

## Como publicar a página

1. Envie o repositório para o GitHub.
2. Abra **Settings -> Pages**.
3. Em **Build and deployment**, escolha **Deploy from a branch**.
4. Selecione o ramo `main` e a pasta `/docs`.
5. Aguarde a publicação e atualize os links no topo deste README.

No GitHub Pages, o servidor não é executado. O [Pyodide](https://pyodide.org) roda os módulos Python no navegador, enquanto `docs/grafo.json` e os arquivos `docs/risco_<raio>.json` fornecem os dados já processados.

## Dados e licenças

| Item | Origem | Licença |
| --- | --- | --- |
| Ruas e contorno | [OpenStreetMap](https://www.openstreetmap.org/copyright), baixado pelo OSMnx | ODbL |
| Ocorrências | Base "Celulares subtraídos" da [SSP-SP](https://www.ssp.sp.gov.br/) | Verificar as condições de uso da fonte |
| Leaflet | [Leaflet](https://leafletjs.com/) | BSD-2-Clause |
| Folium | [Folium](https://github.com/python-visualization/folium) | MIT |
| Código deste repositório | Autores | Licença não informada |

## Limitações

- A base da SSP-SP não é uma estatística oficial e contém boletins registrados, não todos os crimes ocorridos.
- Parte dos registros não possui coordenadas válidas e não é incluída no cálculo.
- O risco é uma aproximação espacial obtida pela contagem de ocorrências em torno de cada trecho.
- O grafo representa a malha viária disponível no momento da coleta e pode mudar em atualizações futuras.
- Os resultados variam com o parâmetro `alfa` e com o raio espacial usado.
- A busca de endereços envia o texto digitado ou o ponto selecionado ao Photon, um geocodificador baseado no OpenStreetMap.

## Declaração de uso de IA

O uso de IA deve ser declarado. Esta tabela pode ser preenchida e revisada pela equipe.

| Modelo | Etapa | Como foi usado | Como o resultado foi revisado |
| --- | --- | --- | --- |
| Claude Opus 5.5 | Todo o projeto | Codificação e documentação baseado nos requisitos definidos para o projeto | Teste de interação manual para validação da qualidade do projeto e dos requisitos |
| GitHub Copilot (Auto) | Revisão para entrega | Verificação para garantir que nada passou batido antes do envio | Também aplicamos uma verificação manual da lista de conferência de entrega |

## Lista de conferência da entrega

- [-] README com nome completo dos integrantes e a divisão do trabalho
- [-] Link da página web funcionando
- [-] Link do vídeo de até 15 minutos
- [-] Declaração de uso de IA preenchida
- [-] Instruções para reproduzir os resultados
- [-] Submissão feita com o link deste repositório