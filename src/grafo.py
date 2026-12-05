"""Grafo genérico com lista de adjacência e os percursos clássicos.

As três aplicações do projeto (pré-requisitos, conflitos de horário e
professores) herdam desta classe. Os algoritmos podem registrar cada passo
em `ao_passo`, que é usado pela interface web para animar a execução.
"""

from collections import deque


class Grafo:
    def __init__(self, dirigido=False):
        self.dirigido = dirigido
        self.vertices = {}      # id -> dados do vértice
        self.adj = {}           # id -> lista de vizinhos (sucessores, se dirigido)
        self.adj_reverso = {}   # id -> lista de predecessores (só faz sentido se dirigido)
        self.ao_passo = None    # callback opcional para registrar a execução

    # ------------------------------------------------------------ construção
    def adicionar_vertice(self, vid, **dados):
        if vid not in self.vertices:
            self.vertices[vid] = dict(dados)
            self.adj[vid] = []
            self.adj_reverso[vid] = []
        else:
            self.vertices[vid].update(dados)
        return self.vertices[vid]

    def adicionar_aresta(self, u, v):
        """Adiciona u -> v (ou u — v). Ignora laços e arestas repetidas."""
        if u == v:
            return False
        for x in (u, v):
            if x not in self.vertices:
                raise KeyError(f"Vértice inexistente: {x}")
        if v in self.adj[u]:
            return False
        self.adj[u].append(v)
        self.adj_reverso[v].append(u)
        if not self.dirigido:
            self.adj[v].append(u)
            self.adj_reverso[u].append(v)
        return True

    # ------------------------------------------------------------- consultas
    def __contains__(self, vid):
        return vid in self.vertices

    @property
    def n(self):
        return len(self.vertices)

    @property
    def m(self):
        total = sum(len(viz) for viz in self.adj.values())
        return total if self.dirigido else total // 2

    def vizinhos(self, vid):
        return self.adj[vid]

    def predecessores(self, vid):
        return self.adj_reverso[vid]

    def grau(self, vid):
        return len(self.adj[vid])

    def grau_entrada(self, vid):
        return len(self.adj_reverso[vid])

    def arestas(self):
        lista = []
        for u, viz in self.adj.items():
            for v in viz:
                if self.dirigido or u < v:
                    lista.append((u, v))
        return lista

    # ---------------------------------------------------------- passo a passo
    def _passo(self, tipo, descricao, **dados):
        if self.ao_passo:
            self.ao_passo({"tipo": tipo, "descricao": descricao, **dados})

    # --------------------------------------------------------------- percursos
    def bfs(self, origem, reverso=False):
        """Busca em largura. Devolve (ordem de visita, distâncias, pais).

        Com `reverso=True`, anda pelas arestas ao contrário (predecessores).
        """
        if origem not in self.vertices:
            raise KeyError(f"Vértice inexistente: {origem}")
        proximos = self.adj_reverso if reverso else self.adj
        dist = {origem: 0}
        pai = {origem: None}
        fila = deque([origem])
        ordem = []
        arvore = []
        self._passo("inicio", f"Início da BFS em {origem}: ele entra na fila.",
                    atual=origem, fila=list(fila), visitados=[], arestas=[])
        while fila:
            u = fila.popleft()
            ordem.append(u)
            self._passo("visitar", f"Tira {u} da fila (distância {dist[u]}).",
                        atual=u, fila=list(fila), visitados=list(ordem), arestas=list(arvore))
            for v in proximos[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    pai[v] = u
                    fila.append(v)
                    arvore.append([v, u] if reverso else [u, v])
                    self._passo("descobrir", f"Descobre {v} a partir de {u} e coloca na fila.",
                                atual=u, novo=v, fila=list(fila), visitados=list(ordem),
                                arestas=list(arvore))
        self._passo("fim", f"BFS terminou: {len(ordem)} vértices alcançados.",
                    fila=[], visitados=list(ordem), arestas=list(arvore))
        return ordem, dist, pai

    def dfs(self, origem):
        """Busca em profundidade recursiva a partir de `origem`."""
        if origem not in self.vertices:
            raise KeyError(f"Vértice inexistente: {origem}")
        ordem, arvore, pilha = [], [], []
        visitado = set()

        def visitar(u):
            visitado.add(u)
            ordem.append(u)
            pilha.append(u)
            self._passo("entrar", f"Entra em {u} (profundidade {len(pilha) - 1}).",
                        atual=u, pilha=list(pilha), visitados=list(ordem), arestas=list(arvore))
            for v in self.adj[u]:
                if v not in visitado:
                    arvore.append([u, v])
                    visitar(v)
            pilha.pop()
            self._passo("sair", f"Termina {u} e volta.",
                        atual=u, pilha=list(pilha), visitados=list(ordem), arestas=list(arvore))

        visitar(origem)
        return ordem

    def caminho(self, origem, destino):
        """Menor caminho em número de arestas (BFS). Devolve lista ou None."""
        _, dist, pai = self.bfs(origem)
        if destino not in dist:
            return None
        caminho = []
        atual = destino
        while atual is not None:
            caminho.append(atual)
            atual = pai[atual]
        return caminho[::-1]

    def componentes_conexos(self):
        """Componentes (ignorando o sentido das arestas), do maior para o menor."""
        vistos = set()
        componentes = []
        for inicio in self.vertices:
            if inicio in vistos:
                continue
            comp = []
            fila = deque([inicio])
            vistos.add(inicio)
            while fila:
                u = fila.popleft()
                comp.append(u)
                for v in self.adj[u] + self.adj_reverso[u]:
                    if v not in vistos:
                        vistos.add(v)
                        fila.append(v)
            componentes.append(comp)
        componentes.sort(key=len, reverse=True)
        return componentes

    def eh_bipartido(self):
        """Tenta 2-colorir com BFS. Devolve (True, lados) ou (False, aresta em conflito)."""
        lado = {}
        for inicio in self.vertices:
            if inicio in lado:
                continue
            lado[inicio] = 0
            fila = deque([inicio])
            while fila:
                u = fila.popleft()
                for v in self.adj[u] + self.adj_reverso[u]:
                    if v not in lado:
                        lado[v] = 1 - lado[u]
                        fila.append(v)
                    elif lado[v] == lado[u]:
                        return False, (u, v)
        return True, lado
