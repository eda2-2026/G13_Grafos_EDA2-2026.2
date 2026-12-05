"""Grafo 2 — conflitos de horário e coloração de grafos.

Vértices: as 134 disciplinas ofertadas na FCTE em 2026.2.
Aresta A — B: as duas não podem acontecer no mesmo horário, porque
  * têm um professor em comum (ele não dá duas aulas ao mesmo tempo), ou
  * são obrigatórias do mesmo período de Engenharia de Software (a turma
    daquele semestre cursa as duas juntas).

Colorir o grafo = dar um horário (cor) a cada disciplina sem que vizinhos
fiquem com o mesmo horário. O número mínimo de cores é o número cromático.
Encontrar o mínimo é NP-difícil. Aqui o grafo é percorrido por busca, e cada
vértice visitado recebe o menor horário que nenhum vizinho já usa:
  * BFS: percorre o grafo em largura, com uma fila;
  * DFS: percorre o grafo em profundidade, com uma pilha.
"""

from collections import deque

from src.grafo import Grafo

DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex"]
FAIXAS = ["08h", "10h", "14h", "16h", "19h"]
HORARIOS = [f"{d} {h}" for h in FAIXAS for d in DIAS]

ALGORITMOS = {
    "bfs": "BFS (busca em largura)",
    "dfs": "DFS (busca em profundidade)",
}


def nome_horario(cor):
    return HORARIOS[cor] if cor < len(HORARIOS) else f"Horário extra {cor + 1}"


class GrafoConflitos(Grafo):
    def __init__(self, disciplinas, fluxo=()):
        super().__init__(dirigido=False)
        periodo_es = {d["codigo"]: d["periodo"] for d in fluxo}
        self.motivos = {}   # (u, v) ordenado -> lista de motivos
        for d in disciplinas:
            self.adicionar_vertice(d["codigo"], nome=d["nome"], professores=list(d["professores"]),
                                   periodo_es=periodo_es.get(d["codigo"]))
        codigos = [d["codigo"] for d in disciplinas]
        for i, u in enumerate(codigos):
            for v in codigos[i + 1:]:
                motivos = []
                comuns = sorted(set(self.vertices[u]["professores"]) & set(self.vertices[v]["professores"]))
                for p in comuns:
                    motivos.append(f"professor(a) {p}")
                pu, pv = self.vertices[u]["periodo_es"], self.vertices[v]["periodo_es"]
                if pu is not None and pu == pv:
                    motivos.append(f"{pu}º período de Eng. de Software")
                if motivos:
                    self.adicionar_aresta(u, v)
                    self.motivos[tuple(sorted((u, v)))] = motivos

    def motivo(self, u, v):
        return self.motivos.get(tuple(sorted((u, v))), [])

    # --------------------------------------------------------------- coloração
    def _menor_cor_livre(self, v, cores):
        usadas = {cores[w] for w in self.adj[v] if w in cores}
        cor = 0
        while cor in usadas:
            cor += 1
        return cor, usadas

    def _colorir_na_ordem(self, ordem, nome):
        cores = {}
        self._passo("inicio", f"{nome}: {len(ordem)} disciplinas para colorir.",
                    cores={}, visitados=[], arestas=[])
        for v in ordem:
            cor, usadas = self._menor_cor_livre(v, cores)
            cores[v] = cor
            if usadas:
                texto = f"{v} (grau {self.grau(v)}): vizinhos usam {len(usadas)} cor(es); recebe {nome_horario(cor)}."
            else:
                texto = f"{v} (grau {self.grau(v)}): nenhum vizinho colorido; recebe {nome_horario(cor)}."
            self._passo("colorir", texto, atual=v, cor=cor, cores=dict(cores),
                        visitados=list(cores), arestas=[[v, w] for w in self.adj[v] if w in cores])
        total = len(set(cores.values()))
        self._passo("fim", f"{nome}: {total} horários diferentes.", cores=dict(cores),
                    visitados=list(cores), arestas=[])
        return cores

    def colorir_na_ordem(self, ordem):
        """Primeira cor livre, visitando os vértices na ordem dada."""
        return self._colorir_na_ordem(list(ordem), "Coloração na ordem dada")

    def _inicios(self):
        """Ordem dos pontos de partida: maior grau primeiro, para começar pelo
        grupo mais conectado; cada componente começa num vértice ainda não visto."""
        return sorted(self.vertices, key=lambda v: (-self.grau(v), v))

    def colorir_bfs(self):
        """Colore percorrendo o grafo em largura (fila).

        Cada vértice tirado da fila recebe o menor horário livre, e os vizinhos
        ainda não vistos entram no fim da fila. Repete para cada componente.
        """
        nome = ALGORITMOS["bfs"]
        cores, vistos, arvore = {}, set(), []
        self._passo("inicio", f"{nome}: {self.n} disciplinas para colorir.",
                    cores={}, visitados=[], arestas=[], fila=[])
        for inicio in self._inicios():
            if inicio in vistos:
                continue
            vistos.add(inicio)
            fila = deque([inicio])
            while fila:
                u = fila.popleft()
                cor, _ = self._menor_cor_livre(u, cores)
                cores[u] = cor
                novos = [v for v in self.adj[u] if v not in vistos]
                for v in novos:
                    vistos.add(v)
                    fila.append(v)
                    arvore.append([u, v])
                texto = f"Tira {u} da fila e dá {nome_horario(cor)}."
                if novos:
                    texto += f" {len(novos)} vizinho(s) entram na fila."
                self._passo("colorir", texto, atual=u, cor=cor, cores=dict(cores),
                            visitados=list(cores), fila=list(fila), arestas=list(arvore))
        total = len(set(cores.values()))
        self._passo("fim", f"{nome}: {total} horários diferentes.", cores=dict(cores),
                    visitados=list(cores), fila=[], arestas=[])
        return cores

    def colorir_dfs(self):
        """Colore percorrendo o grafo em profundidade (pilha).

        Ao entrar num vértice ele recebe o menor horário livre; depois a busca
        desce pelo primeiro vizinho ainda não visitado e só volta quando acaba.
        """
        nome = ALGORITMOS["dfs"]
        cores, pilha, arvore = {}, [], []
        self._passo("inicio", f"{nome}: {self.n} disciplinas para colorir.",
                    cores={}, visitados=[], arestas=[], pilha=[])

        def visitar(u):
            cor, _ = self._menor_cor_livre(u, cores)
            cores[u] = cor
            pilha.append(u)
            self._passo("colorir", f"Entra em {u} (profundidade {len(pilha) - 1}) e dá {nome_horario(cor)}.",
                        atual=u, cor=cor, cores=dict(cores), visitados=list(cores),
                        pilha=list(pilha), arestas=list(arvore))
            for v in self.adj[u]:
                if v not in cores:
                    arvore.append([u, v])
                    visitar(v)
            pilha.pop()

        for inicio in self._inicios():
            if inicio not in cores:
                visitar(inicio)
        total = len(set(cores.values()))
        self._passo("fim", f"{nome}: {total} horários diferentes.", cores=dict(cores),
                    visitados=list(cores), pilha=[], arestas=[])
        return cores

    def colorir(self, algoritmo):
        metodos = {"bfs": self.colorir_bfs, "dfs": self.colorir_dfs}
        if algoritmo not in metodos:
            raise ValueError(f"Algoritmo inválido: {algoritmo}")
        return metodos[algoritmo]()

    def coloracao_valida(self, cores):
        """Devolve a lista de arestas com as duas pontas da mesma cor (vazia = válida)."""
        return [(u, v) for u, v in self.arestas() if cores.get(u) == cores.get(v)]

    def encontrar_clique(self):
        """Uma clique grande (limite inferior para o número de cores).

        Para cada vértice, tenta crescer uma clique pelos vizinhos de maior grau.
        Toda coloração precisa de pelo menos tantas cores quanto a clique.
        """
        melhor = []
        for inicio in self.vertices:
            clique = [inicio]
            candidatos = sorted(self.adj[inicio], key=lambda v: (-self.grau(v), v))
            for v in candidatos:
                if all(v in self.adj[c] for c in clique):
                    clique.append(v)
            if len(clique) > len(melhor):
                melhor = clique
        return sorted(melhor)

    def grade(self, cores):
        """Agrupa as disciplinas por horário."""
        grade = {}
        for v, cor in cores.items():
            grade.setdefault(cor, []).append(v)
        return [(nome_horario(c), sorted(grade[c])) for c in sorted(grade)]
