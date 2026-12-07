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
  progresso("Baixando as ruas da cidade…");
  const [grafo, area] = await Promise.all([texto("grafo.json"), texto("area.geojson")]);
  py.globals.set("GRAFO_JSON", grafo);
  py.globals.set("AREA_JSON", area);
  py.globals.set("VERSAO", VERSAO);
  progresso("Montando o grafo…");
  return py.runPython(`
import json, sys, types
sys.path.insert(0, "/app")
# osmnx, pandas e folium só servem para ler os arquivos originais e gerar mapa.html;
# aqui os dados já chegam em JSON, então bastam módulos vazios para os imports
for nome in ("osmnx", "pandas", "folium"):
    sys.modules[nome] = types.ModuleType(nome)
from pyodide.http import open_url
from grafo import grafo_de_json
from servidor import Estado, Handler, aplicar_risco_pronto

dados = json.loads(GRAFO_JSON)
g = grafo_de_json(dados)
n_ocorrencias = dados["ocorrencias"]
del dados, GRAFO_JSON

def carregar_risco(raio):
    """Risco já calculado por exportar_web.py: baixa só o arquivo do raio pedido."""
    try:
        ks = json.load(open_url(f"risco_{raio:g}.json{VERSAO}"))  # num worker, pedido síncrono é permitido
    except Exception:
        raise ValueError(f"Não há risco calculado para o raio de {raio:g} m.")
    aplicar_risco_pronto(g, ks)
    return True

estado = Estado.__new__(Estado)
estado.preparar(g, [], json.loads(AREA_JSON), n_ocorrencias=n_ocorrencias, carregar_risco=carregar_risco)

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
