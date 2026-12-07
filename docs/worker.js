// Versão do GitHub Pages: roda o Python de src/ no navegador (Pyodide), fora da
// thread da página, para o mapa não travar enquanto o grafo da cidade é montado.
// Recebe um caminho "/api/..." e devolve [código, dados] em JSON, como o servidor.py.
importScripts("https://cdn.jsdelivr.net/pyodide/v0.29.0/full/pyodide.js");

const progresso = texto => postMessage({ progresso: texto });
// a mesma marca de versão com que a página abriu o worker (worker.js?v=...)
const VERSAO = new URL(self.location.href).search;
const texto = async arq => {
  const r = await fetch(arq + VERSAO);
  if (!r.ok) throw new Error(`${arq}: ${r.status}`);
  return r.text();
};

async function iniciar() {
  progresso("Carregando o Python no navegador…");
  const py = await loadPyodide();
  py.FS.mkdirTree("/app");
  for (const m of ["algoritmos.py", "grafo.py", "risco.py", "main.py", "servidor.py"])
    py.FS.writeFile(`/app/${m}`, await texto(`py/${m}`));
  progresso("Baixando as ruas e as ocorrências da cidade…");
  const [grafo, pontos, area] = await Promise.all([texto("grafo.json"), texto("ocorrencias.json"), texto("area.geojson")]);
  py.globals.set("GRAFO_JSON", grafo);
  py.globals.set("PONTOS_JSON", pontos);
  py.globals.set("AREA_JSON", area);
  progresso("Montando o grafo e medindo o risco de cada rua…");
  return py.runPython(`
import json, sys, types
sys.path.insert(0, "/app")
# osmnx, pandas e folium só servem para ler os arquivos originais e gerar mapa.html;
# aqui os dados já chegam em JSON, então bastam módulos vazios para os imports
for nome in ("osmnx", "pandas", "folium"):
    sys.modules[nome] = types.ModuleType(nome)
from grafo import Grafo
from servidor import Estado, Handler

dados = json.loads(GRAFO_JSON)
g = Grafo()
for i, (lat, lon) in enumerate(dados["coord"]):
    g.add_no(i, lat, lon)
for u, v, comp in dados["mao_dupla"]:  # ruas a pé: quase todas valem nos dois sentidos
    g.add_aresta(u, v, comp)
    g.add_aresta(v, u, comp)
for u, v, comp in dados["mao_unica"]:
    g.add_aresta(u, v, comp)
del dados, GRAFO_JSON

estado = Estado.__new__(Estado)
estado.preparar(g, [tuple(p) for p in json.loads(PONTOS_JSON)], json.loads(AREA_JSON))
del PONTOS_JSON

class Requisicao(Handler):
    """Handler do servidor.py sem socket: guarda a resposta em vez de enviá-la."""
    estado = estado
    def __init__(self, caminho):
        self.path = caminho
    def _json(self, codigo, dados):
        self.resposta = json.dumps([codigo, dados], separators=(",", ":"))

def api(caminho):
    r = Requisicao(caminho)
    r.do_GET()
    return r.resposta
api
`);
}

const pronto = iniciar();
onmessage = async e => {
  try {
    const api = await pronto;
    postMessage({ resposta: api(e.data) });
  } catch (err) {
    postMessage({ falha: String(err) });
  }
};
