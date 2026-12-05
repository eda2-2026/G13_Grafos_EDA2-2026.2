"""Grafo 1 — pré-requisitos do curso de Engenharia de Software.

Vértices: disciplinas obrigatórias do fluxo. Aresta A -> B: A é pré-requisito
de B. O grafo é dirigido e deve ser acíclico (DAG).

Os pré-requisitos podem ter OU: (FGA0071 OU ENE0277) E FGA0073. Cada
disciplina guarda os grupos ligados por E; dentro de um grupo, basta ter uma
das alternativas. Códigos que não estão na matriz (equivalentes de outros
currículos) ficam guardados no grupo, mas não viram arestas.
"""

from collections import deque

from src.grafo import Grafo
from src.normaliza import normalizar

BRANCO, CINZA, PRETO = 0, 1, 2


class GrafoPrerequisitos(Grafo):
    def __init__(self, fluxo, ofertadas=()):
        super().__init__(dirigido=True)
        ofertadas = set(ofertadas)
        self.grupos = {}
        for d in fluxo:
            self.adicionar_vertice(d["codigo"], nome=d["nome"], periodo=d["periodo"],
                                   ofertada=d["codigo"] in ofertadas)
        for d in fluxo:
            self.grupos[d["codigo"]] = [list(g) for g in d.get("prerequisitos", [])]
            for grupo in self.grupos[d["codigo"]]:
                for pre in grupo:
                    if pre in self.vertices:
                        self.adicionar_aresta(pre, d["codigo"])

    # ------------------------------------------------------------- utilidades
    def procurar(self, texto):
        """Acha uma disciplina pelo código ou por parte do nome."""
        texto = texto.strip()
        if texto.upper() in self.vertices:
            return texto.upper()
        alvo = normalizar(texto)
        if not alvo:
            return None
        for vid, dados in self.vertices.items():
            if normalizar(dados["nome"]) == alvo:
                return vid
        for vid, dados in self.vertices.items():
            if alvo in normalizar(dados["nome"]):
                return vid
        return None

    def descrever_requisitos(self, codigo):
        partes = []
        for grupo in self.grupos[codigo]:
            texto = " OU ".join(grupo)
            partes.append(f"({texto})" if len(grupo) > 1 else texto)
        return " E ".join(partes) or "sem pré-requisitos"

    # ------------------------------------------------------ ordenação topológica
    def ordenacao_topologica(self):
        """Algoritmo de Kahn. Devolve (ordem, niveis).

        `niveis` agrupa as disciplinas pela rodada em que o grau de entrada
        chegou a zero. Se sobrar alguém, há ciclo e a ordem fica incompleta.
        """
        grau = {v: self.grau_entrada(v) for v in self.vertices}
        nivel = {v: 0 for v in self.vertices if grau[v] == 0}
        fila = deque(sorted(nivel, key=self._chave_fluxo))
        ordem = []
        self._passo("inicio", f"{len(fila)} disciplinas sem pré-requisito entram na fila.",
                    fila=list(fila), visitados=[], arestas=[], graus=dict(grau))
        while fila:
            u = fila.popleft()
            ordem.append(u)
            self._passo("visitar", f"Tira {u} da fila e coloca na ordem (posição {len(ordem)}).",
                        atual=u, fila=list(fila), visitados=list(ordem), arestas=[],
                        graus=dict(grau))
            for v in sorted(self.adj[u], key=self._chave_fluxo):
                grau[v] -= 1
                nivel[v] = max(nivel.get(v, 0), nivel[u] + 1)
                if grau[v] == 0:
                    fila.append(v)
                    descricao = f"Remove {u} -> {v}: {v} ficou sem pendências e entra na fila."
                else:
                    descricao = f"Remove {u} -> {v}: ainda faltam {grau[v]} requisito(s) para {v}."
                self._passo("descobrir", descricao, atual=u, novo=v, fila=list(fila),
                            visitados=list(ordem), arestas=[[u, v]], graus=dict(grau))
        if len(ordem) < self.n:
            self._passo("fim", "Sobraram vértices com grau de entrada > 0: o grafo tem ciclo.",
                        visitados=list(ordem), fila=[], arestas=[])
        else:
            self._passo("fim", f"Ordem topológica completa com {len(ordem)} disciplinas.",
                        visitados=list(ordem), fila=[], arestas=[])
        niveis = {}
        for v in ordem:
            niveis.setdefault(nivel[v], []).append(v)
        return ordem, [niveis[k] for k in sorted(niveis)]

    def _chave_fluxo(self, v):
        return (self.vertices[v]["periodo"], v)

    # ---------------------------------------------------------- detecção de ciclo
    def encontrar_ciclo(self):
        """DFS com três cores. Uma aresta para um vértice CINZA fecha um ciclo."""
        cor = {v: BRANCO for v in self.vertices}
        pilha = []
        visitados = []

        def visitar(u):
            cor[u] = CINZA
            pilha.append(u)
            visitados.append(u)
            self._passo("entrar", f"Entra em {u} (cinza = na pilha da recursão).",
                        atual=u, pilha=list(pilha), visitados=list(visitados), arestas=[])
            for v in self.adj[u]:
                if cor[v] == CINZA:
                    ciclo = pilha[pilha.index(v):] + [v]
                    self._passo("alerta", f"Aresta {u} -> {v} volta para a pilha: ciclo!",
                                atual=v, pilha=list(pilha), visitados=list(visitados),
                                arestas=[[ciclo[i], ciclo[i + 1]] for i in range(len(ciclo) - 1)])
                    return ciclo
                if cor[v] == BRANCO:
                    achado = visitar(v)
                    if achado:
                        return achado
            cor[u] = PRETO
            pilha.pop()
            self._passo("sair", f"{u} terminado (preto).",
                        atual=u, pilha=list(pilha), visitados=list(visitados), arestas=[])
            return None

        for v in sorted(self.vertices, key=self._chave_fluxo):
            if cor[v] == BRANCO:
                ciclo = visitar(v)
                if ciclo:
                    return ciclo
        self._passo("fim", "Nenhuma aresta de retorno: o grafo é acíclico (DAG).",
                    visitados=list(visitados), pilha=[], arestas=[])
        return None

    # ------------------------------------------------------------ caminho crítico
    def semestres_minimos(self):
        """Semestre mais cedo de cada disciplina e a cadeia crítica do curso.

        Programação dinâmica na ordem topológica (caminho mais longo em DAG):
        cedo[v] = 1 + max sobre os grupos E de (min sobre as alternativas OU).
        """
        ordem, _ = self._sem_passos(self.ordenacao_topologica)
        if len(ordem) < self.n:
            raise ValueError("O grafo tem ciclo; não existe ordem de semestres.")
        cedo, escolha = {}, {}
        for v in ordem:
            cedo[v], escolha[v] = 1, None
            for grupo in self.grupos[v]:
                alternativas = [a for a in grupo if a in self.vertices]
                if not alternativas:
                    continue
                melhor = min(alternativas, key=lambda a: (cedo[a], a))
                if cedo[melhor] + 1 > cedo[v]:
                    cedo[v], escolha[v] = cedo[melhor] + 1, melhor
        fim = max(ordem, key=lambda v: (cedo[v], -ordem.index(v)))
        cadeia = []
        while fim is not None:
            cadeia.append(fim)
            fim = escolha[fim]
        return cedo, cadeia[::-1]

    def _sem_passos(self, funcao, *args):
        guardado, self.ao_passo = self.ao_passo, None
        try:
            return funcao(*args)
        finally:
            self.ao_passo = guardado

    # ---------------------------------------------------- o que destrava / exige
    def destrava(self, codigo):
        """Todas as disciplinas que dependem (direta ou indiretamente) de `codigo`."""
        ordem, dist, _ = self.bfs(codigo)
        return [(v, dist[v]) for v in ordem[1:]]

    def requisitos_de(self, codigo):
        """Tudo o que precisa ser cursado antes de `codigo` (BFS ao contrário).

        Em grupos com OU, segue só a alternativa que pode ser cursada mais cedo,
        pois basta uma delas.
        """
        if codigo not in self.vertices:
            raise KeyError(f"Disciplina fora do fluxo: {codigo}")
        cedo, _ = self.semestres_minimos()
        necessarias = {codigo: 0}
        fila = deque([codigo])
        ordem, arvore = [], []
        self._passo("inicio", f"Início da BFS reversa em {codigo}.",
                    atual=codigo, fila=[codigo], visitados=[], arestas=[])
        while fila:
            u = fila.popleft()
            ordem.append(u)
            self._passo("visitar", f"Tira {u} da fila: {self.descrever_requisitos(u)}.",
                        atual=u, fila=list(fila), visitados=list(ordem), arestas=list(arvore))
            for grupo in self.grupos[u]:
                alternativas = [a for a in grupo if a in self.vertices]
                if not alternativas:
                    continue
                pre = min(alternativas, key=lambda a: (cedo[a], a))
                if pre not in necessarias:
                    necessarias[pre] = necessarias[u] + 1
                    fila.append(pre)
                    arvore.append([pre, u])
                    self._passo("descobrir", f"{u} exige {pre}: entra na fila.",
                                atual=u, novo=pre, fila=list(fila), visitados=list(ordem),
                                arestas=list(arvore))
        self._passo("fim", f"{len(ordem) - 1} disciplinas precisam vir antes de {codigo}.",
                    fila=[], visitados=list(ordem), arestas=list(arvore))
        return [(v, necessarias[v]) for v in ordem[1:]]

    # --------------------------------------------------- simulação do fluxo
    def pode_cursar(self, codigo, cursadas):
        cursadas = set(cursadas)
        return all(any(a in cursadas for a in grupo) for grupo in self.grupos[codigo])

    def disponiveis(self, cursadas):
        cursadas = set(cursadas)
        return sorted((v for v in self.vertices
                       if v not in cursadas and self.pode_cursar(v, cursadas)),
                      key=self._chave_fluxo)

    def alturas(self):
        """Quantos semestres ainda dependem de cada disciplina (caminho até o fim)."""
        ordem, _ = self._sem_passos(self.ordenacao_topologica)
        altura = {}
        for v in reversed(ordem):
            altura[v] = 1 + max((altura[s] for s in self.adj[v]), default=0)
        return altura

    def planejar(self, cursadas=(), maximo_por_semestre=6):
        """Monta um plano semestre a semestre (ordenação topológica com prioridade).

        A cada semestre pega as disciplinas liberadas, priorizando as que têm a
        maior cadeia de dependentes pela frente (as do caminho crítico).
        """
        if maximo_por_semestre < 1:
            raise ValueError("O máximo por semestre deve ser pelo menos 1.")
        feitas = set(c for c in cursadas if c in self.vertices)
        altura = self.alturas()
        plano = []
        while len(feitas) < self.n:
            livres = self.disponiveis(feitas)
            if not livres:
                raise ValueError("Não há disciplinas liberadas: verifique ciclos.")
            livres.sort(key=lambda v: (-altura[v], self.vertices[v]["periodo"], v))
            semestre = livres[:maximo_por_semestre]
            plano.append(semestre)
            feitas.update(semestre)
        return plano
