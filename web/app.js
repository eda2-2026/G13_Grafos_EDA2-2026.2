/* Front-end dos Grafos UnB Gama.
 * O Python (src/*.py) roda no navegador via Pyodide. Este arquivo só desenha
 * os grafos com D3 e anima os passos que os algoritmos em Python registram. */
"use strict";

const PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/";
const ARQUIVOS_PY = ["__init__.py", "normaliza.py", "carregaDados.py", "grafo.py",
  "grafo_prerequisitos.py", "grafo_conflitos.py", "api.py"];
const ARQUIVOS_DADOS = ["disciplinas.json", "fluxo_software.json"];

// Tamanhos do grafo de pré-requisitos (uma linha por período)
const COL_X = 182, LIN_Y = 92, LARG_NO = 166, ALT_NO = 42;
const PALETA = ["#4f46e5", "#e5484d", "#16a34a", "#f59e0b", "#0ea5e9", "#a855f7", "#ec4899",
  "#14b8a6", "#84cc16", "#f97316", "#64748b", "#8b5cf6"];
const corDe = (i) => PALETA[i % PALETA.length];

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => [...document.querySelectorAll(sel)];

let api = null;
const estado = {
  dados: null,
  visao: "conflitos",
  mostrar: "nome",             // "nome" ou "codigo": o que aparece escrito nas matérias
  grafos: {},                  // visao -> { nos, arestas, mapa, vizinhos }
  nomes: new Map(),            // codigo -> nome (das duas bases)
  posicoes: new Map(),
  selecionado: null,
  cursadas: new Set(),
  plano: null,                 // codigo -> semestre planejado
  disponiveis: new Set(),
  pintura: null,               // codigo -> cor
  algoritmo: "bfs",
  coloracao: null,             // última coloração terminada { cores, total, ... }
  ultimaMarca: {},             // últimos destaques, para redesenhar ao trocar nome/código
  ultimoPasso: null,
  textoPlayer: "",
  paineis: { conflitos: null, fluxo: null },  // funções que redesenham os resultados
};

/* ------------------------------------------------------------------ Python */
const py = (nome, ...args) => {
  const r = JSON.parse(api[nome](...args));
  if (!r.ok) throw new Error(r.erro);
  return r;
};

async function iniciarPython() {
  const pyodide = await loadPyodide({ indexURL: PYODIDE_URL });
  $("#carregando-texto").textContent = "Carregando os grafos em Python…";
  const raiz = "/home/pyodide/projeto";
  pyodide.FS.mkdirTree(raiz + "/src");
  pyodide.FS.mkdirTree(raiz + "/data");
  const baixar = async (caminho) => {
    const r = await fetch(new URL(caminho, location.href), { cache: "no-cache" });
    if (!r.ok) throw new Error(`Não foi possível baixar ${caminho}`);
    return r.text();
  };
  await Promise.all([
    ...ARQUIVOS_PY.map(async (f) => pyodide.FS.writeFile(`${raiz}/src/${f}`, await baixar(`../src/${f}`))),
    ...ARQUIVOS_DADOS.map(async (f) => pyodide.FS.writeFile(`${raiz}/data/${f}`, await baixar(`../data/${f}`))),
  ]);
  pyodide.runPython(`import sys; sys.path.insert(0, "${raiz}")`);
  api = pyodide.pyimport("src.api");
}

/* ------------------------------------------------------------------ Nome ou código */
const escapar = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const curto = (s, n) => (s.length > n ? s.slice(0, n - 1).trimEnd() + "…" : s);
const chaveAresta = (u, v, dirigido) => (dirigido || u < v ? `${u}|${v}` : `${v}|${u}`);
const nomeDe = (id) => estado.nomes.get(id) || id;
const usaNome = () => estado.mostrar === "nome";

/** Texto de uma matéria conforme o botão Nome/Código. */
const rotulo = (id, max = 40) => (usaNome() ? curto(nomeDe(id), max) : id);

/** Troca os códigos (FGA0146, MAT0025...) de uma frase pelo nome, se for o caso. */
const traduzir = (texto) => (usaNome() ? String(texto).replace(/\b[A-Z]{3,4}\d{4}\b/g, (c) => (estado.nomes.has(c) ? curto(nomeDe(c), 34) : c)) : texto);

/** Quebra um nome em até `linhas` linhas de no máximo `largura` caracteres. */
function quebrar(texto, largura, linhas) {
  const palavras = texto.split(" ");
  const saida = [];
  let atual = "";
  for (const p of palavras) {
    if (!atual) atual = p;
    else if ((atual + " " + p).length <= largura) atual += " " + p;
    else { saida.push(atual); atual = p; }
  }
  if (atual) saida.push(atual);
  if (saida.length > linhas) {
    const resto = saida.slice(linhas - 1).join(" ");
    saida.length = linhas - 1;
    saida.push(curto(resto, largura));
  }
  return saida.map((l) => curto(l, largura));
}

let avisoTimer;
function avisar(msg) {
  const el = $("#aviso");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(avisoTimer);
  avisoTimer = setTimeout(() => (el.hidden = true), 3600);
}

function tentar(fn) {
  try { return fn(); } catch (e) { avisar(e.message); return null; }
}

/* ------------------------------------------------------------------ Layouts */
function montarGrafos(d) {
  d.conflitos.nos.forEach((n) => estado.nomes.set(n.id, n.nome));
  d.fluxo.nos.forEach((n) => estado.nomes.set(n.id, n.nome));

  // Horários: força para quem tem conflito, grade para as matérias sem conflito
  const conNos = d.conflitos.nos.map((n) => ({ ...n, r: 7 + Math.sqrt(n.grau) * 2.2 }));
  const ligados = conNos.filter((n) => n.grau > 0);
  layoutPorComponentes(ligados, d.conflitos.arestas.map((a) => ({ source: a.de, target: a.para })), 95, -320);
  const isolados = conNos.filter((n) => n.grau === 0);
  const maxY = d3.max(ligados, (n) => n.y) || 0, minX = d3.min(ligados, (n) => n.x) || 0;
  const porLinha = Math.max(8, Math.ceil(((d3.max(ligados, (n) => n.x) || 800) - minX) / 120));
  isolados.forEach((n, i) => { n.x = minX + (i % porLinha) * 120; n.y = maxY + 110 + Math.floor(i / porLinha) * 70; n.isolado = true; });
  estado.grafos.conflitos = indexar("conflitos", conNos, d.conflitos.arestas, false);

  // Pré-requisitos: uma linha por período do PPC
  const porPeriodo = d3.group(d.fluxo.nos, (n) => n.periodo);
  const fluxoNos = d.fluxo.nos.map((n) => {
    const linha = porPeriodo.get(n.periodo);
    const i = linha.indexOf(n);
    return { ...n, x: (i - (linha.length - 1) / 2) * COL_X, y: (n.periodo - 1) * LIN_Y };
  });
  estado.grafos.fluxo = indexar("fluxo", fluxoNos, d.fluxo.arestas.map(([u, v]) => ({ de: u, para: v })), true);
}

function forca(nos, links, distancia, carga) {
  const sim = d3.forceSimulation(nos)
    .force("link", d3.forceLink(links).id((n) => n.id).distance(distancia))
    .force("carga", d3.forceManyBody().strength(carga))
    .force("x", d3.forceX(0).strength(0.07))
    .force("y", d3.forceY(0).strength(0.07))
    .force("colisao", d3.forceCollide((n) => n.r + 38))
    .stop();
  for (let i = 0; i < 400; i++) sim.tick();
}

/** Desenha cada grupo de matérias ligadas separado e depois os arruma em
 *  prateleiras, do maior para o menor, para que grupos não se misturem. */
function layoutPorComponentes(nos, links, distancia, carga) {
  const viz = new Map(nos.map((n) => [n.id, []]));
  links.forEach((l) => { viz.get(l.source).push(l.target); viz.get(l.target).push(l.source); });
  const comp = new Map();
  const grupos = [];
  nos.forEach((n) => {
    if (comp.has(n.id)) return;
    const fila = [n.id], membros = [];
    comp.set(n.id, grupos.length);
    while (fila.length) {
      const u = fila.shift();
      membros.push(u);
      viz.get(u).forEach((v) => { if (!comp.has(v)) { comp.set(v, grupos.length); fila.push(v); } });
    }
    grupos.push(membros);
  });
  const porId = new Map(nos.map((n) => [n.id, n]));
  const caixas = grupos.map((membros, i) => {
    const ns = membros.map((id) => porId.get(id));
    forca(ns, links.filter((l) => comp.get(l.source) === i).map((l) => ({ ...l })), distancia, carga);
    const x0 = d3.min(ns, (n) => n.x) - 70, x1 = d3.max(ns, (n) => n.x) + 70;
    const y0 = d3.min(ns, (n) => n.y) - 30, y1 = d3.max(ns, (n) => n.y) + 50;
    return { ns, x0, y0, w: x1 - x0, h: y1 - y0 };
  }).sort((a, b) => b.ns.length - a.ns.length || b.h - a.h);
  const area = d3.sum(caixas, (c) => c.w * c.h);
  const largura = Math.max(d3.max(caixas, (c) => c.w), Math.sqrt(area) * 1.6);
  let x = 0, y = 0, alturaLinha = 0;
  caixas.forEach((c) => {
    if (x > 0 && x + c.w > largura) { x = 0; y += alturaLinha; alturaLinha = 0; }
    c.ns.forEach((n) => { n.x += x - c.x0; n.y += y - c.y0; });
    x += c.w; alturaLinha = Math.max(alturaLinha, c.h);
  });
}

function indexar(visao, nos, arestas, dirigido) {
  const mapa = new Map(nos.map((n) => [n.id, n]));
  const vizinhos = new Map(nos.map((n) => [n.id, []]));
  arestas.forEach((a) => {
    a.chave = chaveAresta(a.de, a.para, dirigido);
    vizinhos.get(a.de).push(a.para);
    vizinhos.get(a.para).push(a.de);
  });
  return { visao, nos, arestas, mapa, vizinhos, dirigido };
}

/* ------------------------------------------------------------------ Desenho */
const svg = d3.select("#svg");
const defs = svg.append("defs");
["seta", "seta-ativa", "seta-critica"].forEach((id) => {
  defs.append("marker").attr("id", id).attr("viewBox", "0 0 10 10").attr("refX", 9).attr("refY", 5)
    .attr("markerWidth", 7).attr("markerHeight", 7).attr("orient", "auto-start-reverse")
    .append("path").attr("d", "M0,0 L10,5 L0,10 z");
});
const camada = svg.append("g");
const gFundo = camada.append("g");
const gArestas = camada.append("g");
const gNos = camada.append("g");
const zoom = d3.zoom().scaleExtent([0.08, 3]).on("zoom", (ev) => camada.attr("transform", ev.transform));
svg.call(zoom).on("dblclick.zoom", null);

function grafoAtual() { return estado.grafos[estado.visao]; }

function nosVisiveis(g) {
  if (g.visao === "conflitos" && $("#so-conflito").checked) return g.nos.filter((n) => !n.isolado);
  return g.nos;
}

function caminhoAresta(g, a) {
  const u = g.mapa.get(a.de), v = g.mapa.get(a.para);
  if (g.visao === "fluxo") {
    const y1 = u.y + ALT_NO / 2, y2 = v.y - ALT_NO / 2 - 3, my = (y1 + y2) / 2;
    return `M${u.x},${y1} C${u.x},${my} ${v.x},${my} ${v.x},${y2}`;
  }
  return `M${u.x},${u.y} L${v.x},${v.y}`;
}

function desenhar() {
  const g = grafoAtual();
  const visiveis = nosVisiveis(g);
  const ids = new Set(visiveis.map((n) => n.id));
  estado.posicoes = new Map(visiveis.map((n) => [n.id, n]));

  gFundo.selectAll("*").remove();
  if (g.visao === "fluxo") {
    const periodos = d3.range(1, 11);
    const largo = d3.max(g.nos, (n) => Math.abs(n.x)) + LARG_NO / 2 + 16;
    gFundo.selectAll("rect").data(periodos.filter((p) => p % 2 === 1)).join("rect")
      .attr("class", "periodo-faixa").attr("x", -largo - 110).attr("width", largo * 2 + 110)
      .attr("y", (p) => (p - 1) * LIN_Y - LIN_Y / 2).attr("height", LIN_Y).attr("rx", 12);
    gFundo.selectAll("text").data(periodos).join("text").attr("class", "periodo-rot")
      .attr("x", -largo - 55).attr("y", (p) => (p - 1) * LIN_Y + 4).text((p) => `${p}º período`);
  }

  gArestas.selectAll("path").data(g.arestas.filter((a) => ids.has(a.de) && ids.has(a.para)), (a) => a.chave)
    .join("path").attr("class", "aresta" + (g.dirigido ? " dirigida" : "")).attr("d", (a) => caminhoAresta(g, a));

  gNos.selectAll("g.no").remove();
  const grupos = gNos.selectAll("g.no").data(visiveis, (n) => n.id).join("g")
    .attr("transform", (n) => `translate(${n.x},${n.y})`)
    .on("click", (ev, n) => { ev.stopPropagation(); cliqueNo(n.id); });

  if (g.visao === "fluxo") {
    grupos.attr("class", "no fluxo");
    grupos.append("rect").attr("class", "forma").attr("x", -LARG_NO / 2).attr("y", -ALT_NO / 2)
      .attr("width", LARG_NO).attr("height", ALT_NO).attr("rx", 12);
    grupos.append("text").attr("class", "rot");
    grupos.filter((n) => n.ofertada).append("circle").attr("class", "ponto").attr("r", 3.2)
      .attr("cx", -LARG_NO / 2 + 8).attr("cy", 0);
    const b = grupos.append("g").attr("class", "badge").attr("display", "none")
      .attr("transform", `translate(${LARG_NO / 2 - 2},${-ALT_NO / 2 + 1})`);
    b.append("circle").attr("r", 8.5); b.append("text");
    const s = grupos.append("g").attr("class", "semestre").attr("display", "none")
      .attr("transform", `translate(${-LARG_NO / 2 + 2},${-ALT_NO / 2 + 1})`);
    s.append("circle").attr("r", 8.5); s.append("text");
  } else {
    grupos.attr("class", "no pequeno");
    grupos.append("circle").attr("class", "forma").attr("r", (n) => n.r);
    grupos.append("text").attr("class", "rot");
  }
  grupos.append("title");
  atualizarRotulos();
  marcar(estado.ultimaMarca);
}

/** Escreve nome ou código em cada matéria, sem refazer o desenho. */
function atualizarRotulos() {
  const g = grafoAtual();
  const nome = usaNome();
  const nos = gNos.selectAll("g.no").classed("codigo", !nome).classed("nomes", nome);
  nos.select("title").text((n) => `${n.nome} (${n.id})`);
  nos.select("text.rot").each(function (n) {
    const el = d3.select(this);
    el.selectAll("tspan").remove();
    let linhas, x = 0, y0;
    if (g.visao === "fluxo") {
      linhas = nome ? quebrar(n.nome, 22, 2) : [n.id];
      x = n.ofertada ? 5 : 0;
      y0 = -(linhas.length - 1) * 7;
    } else {
      linhas = nome ? quebrar(n.nome, 18, 2) : [n.id];
      y0 = n.r + 10;
    }
    const passo = g.visao === "fluxo" ? 14 : 12.5;
    linhas.forEach((l, i) => el.append("tspan").attr("x", x).attr("y", y0 + i * passo).text(l));
  });
}

function marcar(opcoes = {}) {
  estado.ultimaMarca = opcoes;
  const { atual = [], visitados = [], fila = [], achados = [], alerta = [], arestas = [], criticos = [], arestasCriticas = [], apagar = null } = opcoes;
  const g = grafoAtual();
  const s = (l) => new Set(l);
  const S = { atual: s(atual), visitado: s(visitados), fila: s(fila), achado: s(achados), alerta: s(alerta), critico: s(criticos) };
  const pintura = estado.pintura;
  gNos.selectAll("g.no")
    .classed("atual", (n) => S.atual.has(n.id))
    .classed("visitado", (n) => S.visitado.has(n.id))
    .classed("fila", (n) => S.fila.has(n.id))
    .classed("achado", (n) => S.achado.has(n.id))
    .classed("alerta", (n) => S.alerta.has(n.id))
    .classed("critico", (n) => S.critico.has(n.id))
    .classed("cursada", (n) => g.visao === "fluxo" && estado.cursadas.has(n.id))
    .classed("disponivel", (n) => g.visao === "fluxo" && !!estado.plano && estado.disponiveis.has(n.id))
    .classed("apagado", (n) => !!apagar && !apagar.has(n.id))
    .classed("selecionado", (n) => n.id === estado.selecionado)
    .classed("pintado", (n) => !!pintura && pintura[n.id] !== undefined)
    .select(".forma").style("fill", (n) => (pintura && pintura[n.id] !== undefined ? pintura[n.id] : null));
  const chaves = s(arestas.map(([u, v]) => chaveAresta(u, v, g.dirigido)));
  const criticas = s(arestasCriticas.map(([u, v]) => chaveAresta(u, v, g.dirigido)));
  gArestas.selectAll("path")
    .classed("caminho", (a) => chaves.has(a.chave))
    .classed("critica", (a) => criticas.has(a.chave))
    .classed("apagada", (a) => !!apagar && !(apagar.has(a.de) && apagar.has(a.para)));
  if (g.visao === "fluxo") mostrarSemestres();
}

function mostrarGraus(graus) {
  gNos.selectAll("g.no .badge")
    .attr("display", (n) => (graus && graus[n.id] !== undefined ? null : "none"))
    .classed("zero", (n) => graus && graus[n.id] === 0)
    .select("text").text((n) => (graus ? graus[n.id] : ""));
}

function mostrarSemestres() {
  const plano = estado.plano;
  gNos.selectAll("g.no .semestre")
    .attr("display", (n) => (plano && plano[n.id] ? null : "none"))
    .select("text").text((n) => (plano ? plano[n.id] : ""));
}

function mostrarEstrutura(p) {
  const el = $("#estrutura");
  const itens = p && (p.fila || p.pilha);
  if (!itens) { el.hidden = true; return; }
  const nome = p.fila ? "Fila" : "Pilha";
  const max = usaNome() ? 6 : 14;
  const lista = itens.length > max ? [...itens.slice(0, max), null] : itens;
  const html = lista.map((i) => (i === null
    ? `<span class="item">+${itens.length - max}</span>`
    : `<span class="item${usaNome() ? " nome" : ""}">${escapar(rotulo(i, 22))}</span>`)).join("");
  el.innerHTML = `<b>${nome}</b><span class="itens">${lista.length ? html : "vazia"}</span>`;
  el.hidden = false;
}

function textoPlayer(texto) {
  estado.textoPlayer = texto;
  $("#p-texto").textContent = traduzir(texto);
}

/* ------------------------------------------------------------------ Câmera */
function tamanhoTela() {
  const r = $("#svg").getBoundingClientRect();
  return { w: r.width || 800, h: r.height || 500 };
}

function ajustar(duracao = 600, ids = null) {
  const pos = ids ? ids.map((id) => estado.posicoes.get(id)).filter(Boolean) : [...estado.posicoes.values()];
  if (!pos.length) return;
  const { w, h } = tamanhoTela();
  const padX = estado.visao === "fluxo" ? LARG_NO / 2 + 20 : 70;
  const extraEsq = estado.visao === "fluxo" && !ids ? 110 : 0;
  const minX = d3.min(pos, (p) => p.x) - padX - extraEsq, maxX = d3.max(pos, (p) => p.x) + padX;
  const minY = d3.min(pos, (p) => p.y) - (estado.visao === "fluxo" ? 100 : 70), maxY = d3.max(pos, (p) => p.y) + (estado.visao === "fluxo" ? 95 : 70);
  const k = Math.min(w / (maxX - minX), h / (maxY - minY), 1.4);
  const tx = w / 2 - k * (minX + maxX) / 2, ty = h / 2 - k * (minY + maxY) / 2;
  svg.transition().duration(duracao).call(zoom.transform, d3.zoomIdentity.translate(tx, ty).scale(k));
}

function focar(id, duracao = 450) {
  const p = estado.posicoes.get(id);
  if (!p) return;
  const { w, h } = tamanhoTela();
  const k = Math.max(d3.zoomTransform(svg.node()).k, 0.8);
  svg.transition("camera").duration(duracao)
    .call(zoom.transform, d3.zoomIdentity.translate(w / 2 - p.x * k, h / 2 - p.y * k).scale(k));
}

$("#ajustar").onclick = () => ajustar();
$("#zoom-mais").onclick = () => svg.transition().duration(250).call(zoom.scaleBy, 1.35);
$("#zoom-menos").onclick = () => svg.transition().duration(250).call(zoom.scaleBy, 1 / 1.35);
svg.on("click", () => fecharCartao());

/* ------------------------------------------------------------------ Player */
const player = { passos: [], i: 0, timer: null, tocando: false, aoFim: null };
const atrasoBase = () => 900 / Number($("#p-vel").value);
const TEXTO_INICIAL = "Escolha uma ação no painel à esquerda para ver o algoritmo funcionando.";

function limparPlayer(texto = TEXTO_INICIAL) {
  pausar();
  player.passos = []; player.i = 0; player.aoFim = null;
  estado.ultimoPasso = null;
  ["#p-tocar", "#p-proximo", "#p-fim"].forEach((s) => ($(s).disabled = true));
  textoPlayer(texto);
  $("#p-contador").textContent = "";
  $("#p-barra").style.width = "0";
  mostrarEstrutura(null);
  mostrarGraus(null);
}

/** `passos` vêm do Python; cada um é uma foto do estado do algoritmo. */
function tocar(passos, { aoFim = null } = {}) {
  pausar();
  Object.assign(player, { passos, i: 0, aoFim });
  ["#p-tocar", "#p-proximo", "#p-fim"].forEach((s) => ($(s).disabled = !passos.length));
  if (passos.length) retomar();
}

function aplicar(p, rapido = false) {
  estado.ultimoPasso = p;
  if (p.cores) estado.pintura = Object.fromEntries(Object.entries(p.cores).map(([id, c]) => [id, corDe(c)]));
  marcar({
    atual: p.atual && p.tipo !== "fim" ? [p.atual] : [],
    achados: p.novo ? [p.novo] : [],
    alerta: p.tipo === "alerta" ? [p.atual] : [],
    visitados: p.visitados || [],
    fila: p.fila || p.pilha || [],
    arestas: p.arestas || [],
  });
  mostrarGraus(p.graus || null);
  mostrarEstrutura(p);
  textoPlayer(p.descricao || "");
  $("#p-contador").textContent = `${player.i + 1}/${player.passos.length}`;
  $("#p-barra").style.width = `${((player.i + 1) / player.passos.length) * 100}%`;
  const foco = p.novo || p.atual;
  if (!rapido && $("#seguir").checked && foco) focar(foco, Math.min(450, atrasoBase() * 0.7));
}

function passoSeguinte() {
  if (player.i >= player.passos.length) return false;
  aplicar(player.passos[player.i]);
  player.i += 1;
  if (player.i >= player.passos.length) { finalizar(); return false; }
  return true;
}

function retomar() {
  player.tocando = true;
  $("#p-tocar").textContent = "⏸";
  const loop = () => {
    if (!player.tocando) return;
    if (passoSeguinte()) player.timer = setTimeout(loop, atrasoBase());
  };
  loop();
}

function pausar() {
  player.tocando = false;
  clearTimeout(player.timer);
  $("#p-tocar").textContent = "▶";
}

function finalizar() {
  pausar();
  $("#p-proximo").disabled = $("#p-fim").disabled = true;
  $("#p-tocar").textContent = "↺";
  if (player.aoFim) player.aoFim();
}

function pularFim() {
  pausar();
  player.i = player.passos.length - 1;
  aplicar(player.passos[player.i], true);
  player.i = player.passos.length;
  finalizar();
}

$("#p-tocar").onclick = () => {
  if (player.tocando) return pausar();
  if (player.i >= player.passos.length) {
    player.i = 0;
    $("#p-proximo").disabled = $("#p-fim").disabled = false;
  }
  retomar();
};
$("#p-proximo").onclick = () => { pausar(); passoSeguinte(); };
$("#p-fim").onclick = pularFim;

/* ------------------------------------------------------------------ Visões */
const LEGENDAS = {
  conflitos: `<span>linha = não podem ter o mesmo horário</span><span>cor = horário</span><span><i class="atual"></i>colorindo agora</span>`,
  fluxo: `<span>seta A → B = A é pré-requisito de B</span><span><i class="ofer"></i>ofertada em 2026.2</span><span><i class="atual"></i>atual</span><span><i class="fila"></i>na fila</span><span><i class="ok"></i>encontrada</span><span><i class="crit"></i>caminho mais longo</span><span><i class="cursada"></i>cursada</span>`,
};

function mostrarVisao(visao) {
  estado.visao = visao;
  $$("#visoes button").forEach((b) => b.classList.toggle("ativo", b.dataset.visao === visao));
  $$(".aba").forEach((b) => b.classList.toggle("ativa", b.dataset.aba === visao));
  $$(".conteudo-aba").forEach((s) => s.classList.toggle("ativa", s.id === "aba-" + visao));
  $("#app").classList.toggle("modo-marcar", visao === "fluxo" && $("#sim-marcar").checked);
  estado.pintura = visao === "conflitos" && estado.coloracao ? estado.coloracao.pintura : null;
  estado.ultimaMarca = {};
  $("#legenda").innerHTML = LEGENDAS[visao];
  fecharCartao();
  limparPlayer();
  desenhar();
  atualizarChips();
  ajustar(0);
}

$$("#visoes button").forEach((b) => (b.onclick = () => mostrarVisao(b.dataset.visao)));

function atualizarChips() {
  const d = estado.dados;
  const chips = {
    conflitos: [["matérias", d.conflitos.nos.length], ["conflitos", d.conflitos.arestas.length],
      ["horários usados", estado.coloracao ? estado.coloracao.total : "—"]],
    fluxo: [["matérias", d.fluxo.nos.length], ["setas", d.fluxo.arestas.length],
      ["semestres mínimos", d.fluxo.semestres_minimos]],
  }[estado.visao];
  $("#chips").innerHTML = chips.map(([r, v]) => `<span class="chip">${r} <b>${v}</b></span>`).join("");
}

/* Botão Nome / Código */
$$("#mostrar button").forEach((b) => (b.onclick = () => {
  estado.mostrar = b.dataset.mostrar;
  $$("#mostrar button").forEach((x) => x.classList.toggle("ativo", x === b));
  atualizarRotulos();
  mostrarEstrutura(estado.ultimoPasso);
  $("#p-texto").textContent = traduzir(estado.textoPlayer);
  preencherSelect();
  atualizarGraficos();
  Object.values(estado.paineis).forEach((f) => f && f());
  if (estado.selecionado) abrirCartao(estado.selecionado);
}));

/* ------------------------------------------------------------------ Cartão */
function cliqueNo(id) {
  if (estado.visao === "fluxo" && $("#sim-marcar").checked) {
    if (estado.cursadas.has(id)) estado.cursadas.delete(id); else estado.cursadas.add(id);
    $("#sim-ate").value = "0";
    planejar(false);
    return;
  }
  abrirCartao(id);
}

function abrirCartao(id) {
  const g = grafoAtual();
  const n = g.mapa.get(id);
  if (!n) return;
  estado.selecionado = id;
  gNos.selectAll("g.no").classed("selecionado", (x) => x.id === id);
  let corpo = "", acoes = "";
  if (g.visao === "fluxo") {
    corpo = `<dt>Período</dt><dd>${n.periodo}º</dd>
      <dt>Pré-requisitos</dt><dd>${escapar(traduzir(n.requisitos))}</dd>
      <dt>Mais cedo</dt><dd>dá para cursar a partir do ${n.cedo}º semestre</dd>
      <dt>2026.2</dt><dd>${n.ofertada ? "ofertada" : "não ofertada"}</dd>`;
    acoes = `<button class="botao pequeno" data-acao="destrava">O que ela libera</button>
      <button class="botao pequeno" data-acao="requisitos">O que preciso antes</button>`;
  } else {
    const viz = g.vizinhos.get(id);
    const motivo = (v) => (estado.dados.conflitos.arestas.find((a) => (a.de === id && a.para === v) || (a.para === id && a.de === v)) || { motivos: [] }).motivos;
    const horario = estado.coloracao && estado.visao === "conflitos"
      ? `<dt>Horário</dt><dd><span class="amostra" style="background:${estado.coloracao.pintura[id]}"></span>${escapar(nomeHorario(estado.coloracao.cores[id]))}</dd>` : "";
    corpo = `<dt>Professores</dt><dd>${n.professores.map(escapar).join("<br>")}</dd>
      ${horario}
      <dt>Conflitos</dt><dd>${viz.length ? viz.map((v) => `<b>${escapar(rotulo(v, 34))}</b> <small>(${escapar(motivo(v).join("; "))})</small>`).join("<br>") : "nenhum: cabe em qualquer horário"}</dd>`;
  }
  const c = $("#cartao");
  c.innerHTML = `<button class="fechar" aria-label="Fechar">×</button>
    <span class="codigo">${escapar(n.id)}</span>
    <h4>${escapar(n.nome)}</h4><dl>${corpo}</dl><div class="acoes">${acoes}</div>`;
  c.hidden = false;
  c.querySelector(".fechar").onclick = fecharCartao;
  const ligar = (sel, fn) => { const b = c.querySelector(sel); if (b) b.onclick = fn; };
  ligar('[data-acao="destrava"]', () => { $("#in-disc").value = id; animarFluxo("fluxo_destrava"); });
  ligar('[data-acao="requisitos"]', () => { $("#in-disc").value = id; animarFluxo("fluxo_requisitos"); });
}

function fecharCartao() {
  $("#cartao").hidden = true;
  estado.selecionado = null;
  gNos.selectAll("g.no").classed("selecionado", false);
}

/* ------------------------------------------------------------------ Listas no painel */
function pilulas(ids, { criticos = new Set(), max = 40 } = {}) {
  return `<div class="pilulas">${ids.map((id) => `<span class="pilula${usaNome() ? " nome" : ""}${criticos.has(id) ? " critica" : ""}" data-id="${id}" title="${escapar(nomeDe(id))} (${id})">${escapar(rotulo(id, max))}</span>`).join("")}</div>`;
}

function ligarPilulas(container) {
  $$(`${container} .pilula`).forEach((p) => (p.onclick = () => {
    const n = grafoAtual().mapa.get(p.dataset.id);
    if (!n) return;
    if (n.isolado && $("#so-conflito").checked) { $("#so-conflito").checked = false; desenhar(); }
    focar(p.dataset.id); abrirCartao(p.dataset.id);
  }));
}

function rolarPara(sel) {
  const el = $(sel);
  if (el && el.scrollIntoView && window.innerWidth > 900) el.scrollIntoView({ block: "start", behavior: "smooth" });
}

/** Guarda a função que monta o resultado, para refazer ao trocar Nome/Código. */
function mostrarResultado(painel, cab, res, montar, rolar = true) {
  estado.paineis[painel] = () => {
    const { titulo, html } = montar();
    const abertos = $$(`${res} details`).map((d) => d.open);   // mantém abertos ao trocar Nome/Código
    $(cab).hidden = false;
    $(cab).textContent = titulo;
    $(res).innerHTML = html;
    $$(`${res} details`).forEach((d, i) => { if (abertos[i]) d.open = true; });
    ligarPilulas(res);
  };
  estado.paineis[painel]();
  if (rolar) rolarPara(cab);
}

/* ------------------------------------------------------------------ Horários */
function nomeHorario(cor) {
  const dias = ["Seg", "Ter", "Qua", "Qui", "Sex"], faixas = ["08h", "10h", "14h", "16h", "19h"];
  return cor < 25 ? `${dias[cor % 5]} ${faixas[Math.floor(cor / 5)]}` : `Horário extra ${cor + 1}`;
}

const DICAS_ALG = {
  bfs: "Busca em largura: usa uma fila. Colore a matéria, coloca as vizinhas no fim da fila e segue camada por camada. Cada matéria recebe o primeiro horário que nenhuma vizinha usa.",
  dfs: "Busca em profundidade: usa uma pilha. Colore a matéria e desce pela primeira vizinha ainda não vista, só voltando quando não há mais por onde ir.",
};

$$("#algoritmos button").forEach((b) => (b.onclick = () => {
  $$("#algoritmos button").forEach((x) => x.classList.toggle("ativo", x === b));
  estado.algoritmo = b.dataset.alg;
  $("#dica-alg").textContent = DICAS_ALG[estado.algoritmo];
}));
$("#dica-alg").textContent = DICAS_ALG.bfs;

$("#so-conflito").onchange = () => { if (estado.visao === "conflitos") { desenhar(); ajustar(400); } };

$("#btn-colorir").onclick = () => {
  const r = tentar(() => py("conflitos_colorir", estado.algoritmo));
  if (!r) return;
  if (estado.visao !== "conflitos") mostrarVisao("conflitos");
  fecharCartao();
  estado.pintura = {};
  estado.coloracao = null;
  atualizarChips();
  marcar();
  const so = $("#so-conflito").checked;
  const passos = so ? r.passos.filter((p) => !p.atual || !estado.grafos.conflitos.mapa.get(p.atual).isolado) : r.passos;
  tocar(passos, {
    aoFim: () => {
      r.pintura = Object.fromEntries(Object.entries(r.cores).map(([id, c]) => [id, corDe(c)]));
      estado.coloracao = r;
      estado.pintura = r.pintura;
      marcar();
      atualizarChips();
      mostrarGrade(r);
      ajustar(600);
    },
  });
};

function mostrarGrade(r) {
  $("#grade").innerHTML = "";
  mostrarResultado("conflitos", "#grade-cab", "#grade", () => ({
    titulo: `Grade montada: ${r.total} horários, ${r.invalidas} choques`,
    html: `<p class="texto-res">Clique em um horário para ver as matérias dele.</p><div class="semestres">${r.grade.map((h, i) => `
      <details class="semestre-linha"><summary><span><span class="amostra" style="background:${corDe(i)}"></span>${h.horario}</span><small>${h.disciplinas.length} matéria(s)</small></summary>
      ${pilulas(h.disciplinas, { max: 30 })}</details>`).join("")}</div>`,
  }));
}

let comparacao = null;
function atualizarGraficos() {
  if (!comparacao) comparacao = tentar(() => py("conflitos_comparar"));
  const r = comparacao;
  if (!r) return;
  const limite = r.clique.length;
  const max = Math.max(...r.linhas.map((l) => l.cores), limite) + 1;
  $("#graficos").innerHTML = `<div class="grafico"><h5>Horários usados<small>linha verde = mínimo possível (${limite})</small></h5>${r.linhas.map((l) => `
    <div class="barra-linha"><span>${l.nome.split(" (")[0]}</span>
      <div class="barra-trilho"><div class="barra-valor" style="width:${(l.cores / max) * 100}%;background:${l.cores === limite ? "var(--verde)" : "var(--acento)"}"></div>
      <div class="barra-marca" style="left:${(limite / max) * 100}%"></div></div>
      <span class="barra-num">${l.cores}</span></div>`).join("")}</div>`;
  const otimo = r.linhas.every((l) => l.cores === limite);
  const nomes = r.clique.map((c) => escapar(rotulo(c, 40))).join(", ");
  $("#leitura").innerHTML = `Por que ${limite} é o mínimo: estas ${limite} matérias estão todas ligadas entre si (uma <b>clique</b>), então cada uma precisa de um horário diferente: ${nomes}. ` +
    (otimo ? `BFS e DFS usaram ${limite}, então a grade encontrada é a <b>melhor possível</b>.`
      : `O mínimo exato fica entre ${limite} e ${Math.min(...r.linhas.map((l) => l.cores))}.`);
}

/* ------------------------------------------------------------------ Pré-requisitos */
function preencherSelect() {
  const sel = $("#in-disc");
  const atual = sel.value;
  const porPeriodo = d3.groups(estado.dados.fluxo.nos, (n) => n.periodo);
  sel.innerHTML = porPeriodo.map(([p, nos]) => `<optgroup label="${p}º período">${nos.map((n) =>
    `<option value="${n.id}">${escapar(usaNome() ? n.nome : `${n.id} · ${n.nome}`)}</option>`).join("")}</optgroup>`).join("");
  sel.value = atual || "FGA0146";
}

function porDistancia(lista) {
  const grupos = d3.groups(lista, ([, d]) => d);
  return `<div class="semestres">${grupos.map(([d, itens]) => `<div class="semestre-linha"><h6>${d === 1 ? "Direto" : `${d} passos de distância`}<small>${itens.length}</small></h6>${pilulas(itens.map(([id]) => id))}</div>`).join("")}</div>`;
}

function animarFluxo(funcao) {
  const codigo = $("#in-disc").value;
  const r = tentar(() => py(funcao, codigo));
  if (!r) return;
  if (estado.visao !== "fluxo") mostrarVisao("fluxo");
  limparPlano();
  fecharCartao();
  const libera = funcao === "fluxo_destrava";
  mostrarResultado("fluxo", "#fluxo-cab", "#fluxo-res", () => ({
    titulo: libera ? `${rotulo(r.codigo, 30)} libera ${r.resultado.length} matérias` : `Antes de ${rotulo(r.codigo, 30)}: ${r.resultado.length} matérias`,
    html: (libera
      ? `<p class="texto-res"><b>${escapar(nomeDe(r.codigo))}</b> é pré-requisito, direto ou indireto, de ${r.resultado.length} matérias.</p>`
      : `<p class="texto-res">Pré-requisito direto de <b>${escapar(nomeDe(r.codigo))}</b>: ${escapar(traduzir(estado.grafos.fluxo.mapa.get(r.codigo).requisitos))}.</p>`)
      + (r.resultado.length ? porDistancia(r.resultado) : ""),
  }));
  const alcancados = new Set([r.codigo, ...r.resultado.map(([id]) => id)]);
  tocar(r.passos, {
    aoFim: () => {
      marcar({ achados: [...alcancados], arestas: r.passos[r.passos.length - 1].arestas || [], apagar: alcancados });
      ajustar(600, [...alcancados]);
    },
  });
}

$("#btn-destrava").onclick = () => animarFluxo("fluxo_destrava");
$("#btn-requisitos").onclick = () => animarFluxo("fluxo_requisitos");

$("#btn-topologica").onclick = () => {
  const r = tentar(() => py("fluxo_topologica"));
  if (!r) return;
  if (estado.visao !== "fluxo") mostrarVisao("fluxo");
  limparPlano();
  mostrarResultado("fluxo", "#fluxo-cab", "#fluxo-res", () => ({
    titulo: "Ordem para cursar tudo (Kahn)",
    html: `<p class="texto-res">O algoritmo pega sempre uma matéria que não tem mais pré-requisito pendente (o número no canto mostra quantos faltam). Cada nível só depende dos anteriores: são <b>${r.niveis.length}</b> níveis.</p>
     <div class="semestres">${r.niveis.map((nivel, i) => `<div class="semestre-linha"><h6>Nível ${i + 1}<small>${nivel.length}</small></h6>${pilulas(nivel)}</div>`).join("")}</div>`,
  }));
  tocar(r.passos, { aoFim: () => ajustar(600) });
};

$("#btn-ciclo").onclick = () => {
  const r = tentar(() => py("fluxo_ciclo"));
  if (!r) return;
  if (estado.visao !== "fluxo") mostrarVisao("fluxo");
  limparPlano();
  mostrarResultado("fluxo", "#fluxo-cab", "#fluxo-res", () => ({
    titulo: r.ciclo ? "Tem ciclo" : "Não tem ciclo",
    html: r.ciclo ? `<p class="texto-res">Ciclo encontrado: <b>${r.ciclo.map((c) => escapar(rotulo(c))).join(" → ")}</b></p>`
      : `<p class="texto-res">A busca em profundidade (DFS) nunca voltou para uma matéria que ainda estava no caminho atual. Então nenhuma matéria depende dela mesma, e dá para cursar tudo em alguma ordem.</p>`,
  }));
  tocar(r.passos);
};

$("#btn-critico").onclick = () => {
  if (estado.visao !== "fluxo") mostrarVisao("fluxo");
  limparPlano();
  limparPlayer();
  const cadeia = estado.dados.fluxo.cadeia;
  const arestas = cadeia.slice(1).map((v, i) => [cadeia[i], v]);
  marcar({ criticos: cadeia, arestasCriticas: arestas });
  mostrarResultado("fluxo", "#fluxo-cab", "#fluxo-res", () => ({
    titulo: "Caminho mais longo",
    html: `<p class="texto-res">A maior sequência de pré-requisitos tem <b>${cadeia.length}</b> matérias, uma por semestre. Por isso ninguém se forma em menos de <b>${estado.dados.fluxo.semestres_minimos} semestres</b>, e atrasar qualquer uma delas atrasa a formatura.</p>
      <div class="semestres">${cadeia.map((c, i) => `<div class="semestre-linha"><h6>${i + 1}º semestre</h6>${pilulas([c], { criticos: new Set(cadeia) })}</div>`).join("")}</div>`,
  }));
  textoPlayer(`Caminho mais longo: ${cadeia.join(" → ")}`);
  ajustar(500);
};

/* Simulação do curso */
function limparPlano() {
  estado.plano = null;
  estado.disponiveis = new Set();
}

$("#sim-max").oninput = () => { $("#sim-max-val").textContent = $("#sim-max").value; };
$("#sim-ate").onchange = () => {
  const ate = Number($("#sim-ate").value);
  estado.cursadas = new Set(estado.dados.fluxo.nos.filter((n) => n.periodo <= ate).map((n) => n.id));
  planejar(true);
};
$("#sim-marcar").onchange = () => {
  if (estado.visao !== "fluxo") mostrarVisao("fluxo");
  $("#app").classList.toggle("modo-marcar", $("#sim-marcar").checked);
  if ($("#sim-marcar").checked) avisar("Clique nas matérias que você já cursou.");
};
$("#btn-planejar").onclick = () => planejar(true);
$("#btn-limpar-sim").onclick = () => {
  estado.cursadas.clear(); limparPlano(); $("#sim-ate").value = "0";
  estado.paineis.fluxo = null;
  $("#fluxo-res").innerHTML = ""; $("#fluxo-cab").hidden = true;
  limparPlayer(); marcar();
};

function planejar(mudarVisao) {
  if (mudarVisao && estado.visao !== "fluxo") mostrarVisao("fluxo");
  const r = tentar(() => py("fluxo_planejar", JSON.stringify([...estado.cursadas]), Number($("#sim-max").value)));
  if (!r) return;
  estado.plano = {};
  r.plano.forEach((sem, i) => sem.forEach((id) => (estado.plano[id] = i + 1)));
  estado.disponiveis = new Set(r.disponiveis);
  const criticos = new Set(estado.dados.fluxo.cadeia);
  limparPlayer(`Plano: faltam ${r.plano.length} semestre(s), com até ${$("#sim-max").value} matérias cada.`);
  if (estado.visao === "fluxo") marcar();
  mostrarResultado("fluxo", "#fluxo-cab", "#fluxo-res", () => ({
    titulo: `Faltam ${r.plano.length} semestre(s)`,
    html: `<p class="texto-res"><b>${estado.cursadas.size}</b> cursadas (em verde). Com borda tracejada: as <b>${r.disponiveis.length}</b> que você já pode pegar. O número azul é o semestre sugerido. As em vermelho estão no caminho mais longo, então vêm primeiro.</p>
     <div class="semestres">${r.plano.map((sem, i) => `<div class="semestre-linha"><h6>Semestre ${i + 1}<small>${sem.length} matéria(s)</small></h6>${pilulas(sem, { criticos })}</div>`).join("")}</div>
     <p class="dica">TCC, estágio e extensão não têm pré-requisito na tabela do PPC; na prática exigem créditos mínimos, que este modelo não considera.</p>`,
  }), mudarVisao);
}

/* ------------------------------------------------------------------ Abas, tema */
$$(".aba").forEach((b) => (b.onclick = () => {
  if (b.dataset.aba === "sobre") {
    $$(".aba").forEach((x) => x.classList.toggle("ativa", x === b));
    $$(".conteudo-aba").forEach((s) => s.classList.toggle("ativa", s.id === "aba-sobre"));
  } else {
    mostrarVisao(b.dataset.aba);
  }
}));

function lerTema() { try { return localStorage.getItem("tema"); } catch { return null; } }
function salvarTema(t) { try { localStorage.setItem("tema", t); } catch { /* sem armazenamento */ } }
if (lerTema()) document.documentElement.dataset.theme = lerTema();
$("#tema").onclick = () => {
  const escuroAgora = getComputedStyle(document.documentElement).colorScheme.includes("dark");
  const novo = escuroAgora ? "light" : "dark";
  document.documentElement.dataset.theme = novo;
  salvarTema(novo);
};

window.addEventListener("resize", () => { if (!player.tocando) ajustar(0); });

/* ------------------------------------------------------------------ Início */
(async function iniciar() {
  try {
    await iniciarPython();
    estado.dados = py("estado");
    montarGrafos(estado.dados);
    preencherSelect();
    atualizarGraficos();
    mostrarVisao("conflitos");
    const tela = $("#carregando");
    tela.classList.add("saindo");
    setTimeout(() => tela.remove(), 450);
  } catch (erro) {
    console.error(erro);
    $("#carregando-texto").textContent = "Erro ao carregar: " + erro.message;
  }
})();
