import json
import random
import unittest

import src.api as api
from src.carregaDados import carregar_disciplinas, carregar_fluxo
from src.grafo import Grafo
from src.grafo_conflitos import GrafoConflitos, nome_horario
from src.grafo_prerequisitos import GrafoPrerequisitos

DISCIPLINAS = carregar_disciplinas()
FLUXO = carregar_fluxo()["disciplinas"]


def fluxo_pequeno(com_ciclo=False):
    """A -> B -> D, A -> C -> D, e E (A OU C) -> F."""
    fluxo = [
        {"codigo": "A", "nome": "Alfa", "periodo": 1, "prerequisitos": []},
        {"codigo": "B", "nome": "Beta", "periodo": 2, "prerequisitos": [["A"]]},
        {"codigo": "C", "nome": "Gama", "periodo": 2, "prerequisitos": [["A"]]},
        {"codigo": "D", "nome": "Delta", "periodo": 3, "prerequisitos": [["B"], ["C"]]},
        {"codigo": "E", "nome": "Épsilon", "periodo": 1, "prerequisitos": []},
        {"codigo": "F", "nome": "Fi", "periodo": 3, "prerequisitos": [["E", "C"], ["X999"]]},
    ]
    if com_ciclo:
        fluxo[0]["prerequisitos"] = [["D"]]
    return fluxo


class TestGrafoBase(unittest.TestCase):
    def setUp(self):
        self.g = Grafo()
        for v in "abcdef":
            self.g.adicionar_vertice(v)
        for u, v in [("a", "b"), ("a", "c"), ("b", "d"), ("c", "d"), ("e", "f")]:
            self.g.adicionar_aresta(u, v)

    def test_contagens_e_repeticoes(self):
        self.assertEqual((self.g.n, self.g.m), (6, 5))
        self.assertFalse(self.g.adicionar_aresta("b", "a"))   # já existe (não dirigido)
        self.assertFalse(self.g.adicionar_aresta("a", "a"))   # laço
        with self.assertRaises(KeyError):
            self.g.adicionar_aresta("a", "z")

    def test_bfs_distancias(self):
        ordem, dist, _ = self.g.bfs("a")
        self.assertEqual(ordem[0], "a")
        self.assertEqual(dist, {"a": 0, "b": 1, "c": 1, "d": 2})
        # BFS visita em ordem de distância não decrescente
        self.assertEqual([dist[v] for v in ordem], sorted(dist[v] for v in ordem))

    def test_dfs_visita_tudo_uma_vez(self):
        ordem = self.g.dfs("a")
        self.assertEqual(sorted(ordem), ["a", "b", "c", "d"])
        self.assertEqual(ordem[:3], ["a", "b", "d"])  # desce antes de voltar

    def test_caminho_e_componentes(self):
        self.assertEqual(len(self.g.caminho("b", "c")), 3)
        self.assertIsNone(self.g.caminho("a", "f"))
        self.assertEqual([len(c) for c in self.g.componentes_conexos()], [4, 2])

    def test_bipartido(self):
        self.assertTrue(self.g.eh_bipartido()[0])
        self.g.adicionar_aresta("b", "c")          # triângulo-ímpar a-b-c
        ok, aresta = self.g.eh_bipartido()
        self.assertFalse(ok)
        self.assertEqual(len(aresta), 2)

    def test_passos_registrados(self):
        passos = []
        self.g.ao_passo = passos.append
        self.g.bfs("a")
        self.assertEqual(passos[0]["tipo"], "inicio")
        self.assertEqual(passos[-1]["tipo"], "fim")
        self.assertEqual(sum(p["tipo"] == "visitar" for p in passos), 4)


class TestPrerequisitos(unittest.TestCase):
    def setUp(self):
        self.g = GrafoPrerequisitos(fluxo_pequeno())
        self.real = GrafoPrerequisitos(FLUXO, [d["codigo"] for d in DISCIPLINAS])

    def assertOrdemTopologica(self, grafo, ordem):
        posicao = {v: i for i, v in enumerate(ordem)}
        self.assertEqual(len(ordem), grafo.n)
        for u, v in grafo.arestas():
            self.assertLess(posicao[u], posicao[v], f"{u} deveria vir antes de {v}")

    def test_arestas_ignoram_codigos_fora_da_matriz(self):
        self.assertEqual(self.g.m, 6)   # A-B, A-C, B-D, C-D, E-F, C-F
        self.assertNotIn("X999", self.g)
        self.assertEqual(self.g.descrever_requisitos("F"), "(E OU C) E X999")

    def test_topologica_pequena_e_real(self):
        ordem, niveis = self.g.ordenacao_topologica()
        self.assertOrdemTopologica(self.g, ordem)
        self.assertEqual(niveis[0], ["A", "E"])
        ordem, _ = self.real.ordenacao_topologica()
        self.assertOrdemTopologica(self.real, ordem)

    def test_topologica_com_entradas_embaralhadas(self):
        for semente in range(20):
            fluxo = list(FLUXO)
            random.Random(semente).shuffle(fluxo)
            g = GrafoPrerequisitos(fluxo)
            self.assertOrdemTopologica(g, g.ordenacao_topologica()[0])

    def test_ciclo(self):
        self.assertIsNone(self.g.encontrar_ciclo())
        self.assertIsNone(self.real.encontrar_ciclo())
        com_ciclo = GrafoPrerequisitos(fluxo_pequeno(com_ciclo=True))
        ciclo = com_ciclo.encontrar_ciclo()
        self.assertEqual(ciclo[0], ciclo[-1])
        for u, v in zip(ciclo, ciclo[1:]):
            self.assertIn(v, com_ciclo.vizinhos(u))
        ordem, _ = com_ciclo.ordenacao_topologica()
        self.assertLess(len(ordem), com_ciclo.n)
        with self.assertRaises(ValueError):
            com_ciclo.semestres_minimos()

    def test_semestres_minimos(self):
        cedo, cadeia = self.g.semestres_minimos()
        self.assertEqual(cedo, {"A": 1, "B": 2, "C": 2, "D": 3, "E": 1, "F": 2})
        self.assertEqual(cadeia[0], "A")
        cedo, cadeia = self.real.semestres_minimos()
        self.assertEqual(max(cedo.values()), 7)
        self.assertEqual(len(cadeia), 7)
        for u, v in zip(cadeia, cadeia[1:]):
            self.assertIn(v, self.real.vizinhos(u))
        for u, v in self.real.arestas():
            # vale para arestas obrigatórias (grupos com uma única alternativa)
            grupos = self.real.grupos[v]
            if [u] in grupos:
                self.assertLess(cedo[u], cedo[v])

    def test_destrava_e_requisitos(self):
        self.assertEqual(dict(self.g.destrava("A")), {"B": 1, "C": 1, "D": 2, "F": 2})
        self.assertEqual(dict(self.g.requisitos_de("D")), {"B": 1, "C": 1, "A": 2})
        reqs = dict(self.real.requisitos_de("FGA0030"))
        self.assertEqual(reqs, {"FGA0146": 1, "CIC0004": 2})
        self.assertIn("FGA0030", dict(self.real.destrava("FGA0146")))

    def test_pode_cursar_com_ou(self):
        self.assertFalse(self.g.pode_cursar("D", {"B"}))
        self.assertTrue(self.g.pode_cursar("D", {"B", "C"}))
        self.assertFalse(self.g.pode_cursar("F", {"E"}))          # falta X999
        self.assertTrue(self.g.pode_cursar("F", {"C", "X999"}))   # C substitui E
        self.assertIn("FGA0142", self.real.disponiveis({"FGA0071", "FGA0073"}))
        self.assertNotIn("FGA0142", self.real.disponiveis({"FGA0071"}))

    def test_planejar_respeita_requisitos_e_limite(self):
        for maximo in (3, 5, 6, 8):
            for cursadas in ([], ["CIC0004", "MAT0025"]):
                plano = self.real.planejar(cursadas, maximo)
                feitas = set(cursadas)
                for semestre in plano:
                    self.assertLessEqual(len(semestre), maximo)
                    for v in semestre:
                        self.assertTrue(self.real.pode_cursar(v, feitas), v)
                    feitas.update(semestre)
                self.assertEqual(feitas, set(self.real.vertices))
        self.assertEqual(len(self.real.planejar([], 100)), 7)  # sem limite = caminho crítico
        with self.assertRaises(ValueError):
            self.real.planejar([], 0)

    def test_procurar(self):
        self.assertEqual(self.real.procurar("fga0030"), "FGA0030")
        self.assertEqual(self.real.procurar("estruturas de dados 2"), "FGA0030")
        # nome exato ganha de nome parcial ("Física 1" x "Física 1 Experimental")
        self.assertEqual(self.real.procurar("Física 1"), "IFD0171")
        self.assertEqual(self.real.procurar("Física 1 Experimental"), "IFD0173")
        self.assertIsNone(self.real.procurar("astrologia"))


class TestConflitos(unittest.TestCase):
    def setUp(self):
        self.g = GrafoConflitos(DISCIPLINAS, FLUXO)

    def test_arestas_tem_motivo(self):
        self.assertEqual(self.g.n, 134)
        for u, v in self.g.arestas():
            self.assertTrue(self.g.motivo(u, v))
        # EDA2 e Projeto de Algoritmos dividem o professor Mauricio Serrano
        self.assertIn("FGA0124", self.g.vizinhos("FGA0030"))

    def test_coloracoes_validas(self):
        for algoritmo in ("bfs", "dfs"):
            cores = self.g.colorir(algoritmo)
            self.assertEqual(len(cores), self.g.n)
            self.assertEqual(self.g.coloracao_valida(cores), [], algoritmo)

    def test_bfs_e_dfs_seguem_a_busca(self):
        for metodo, estrutura in ((self.g.colorir_bfs, "fila"), (self.g.colorir_dfs, "pilha")):
            passos = []
            self.g.ao_passo = passos.append
            metodo()
            self.g.ao_passo = None
            coloridos = [p for p in passos if p["tipo"] == "colorir"]
            self.assertEqual(len(coloridos), self.g.n)            # cada vértice uma vez
            self.assertTrue(all(estrutura in p for p in coloridos))
            # toda aresta da árvore de busca liga um vértice já colorido ao próximo
            for p in coloridos:
                for u, v in p["arestas"]:
                    self.assertIn(v, self.g.vizinhos(u))
        # a DFS desce: o 2º vértice colorido é vizinho do 1º
        passos = []
        self.g.ao_passo = passos.append
        self.g.colorir_dfs()
        self.g.ao_passo = None
        a, b = [p["atual"] for p in passos if p["tipo"] == "colorir"][:2]
        self.assertIn(b, self.g.vizinhos(a))

    def test_ordens_aleatorias(self):
        vertices = list(self.g.vertices)
        for semente in range(10):
            random.Random(semente).shuffle(vertices)
            cores = self.g.colorir_na_ordem(vertices)
            self.assertEqual(self.g.coloracao_valida(cores), [])
            self.assertLessEqual(len(set(cores.values())), max(self.g.grau(v) for v in vertices) + 1)

    def test_clique_e_limite_inferior(self):
        clique = self.g.encontrar_clique()
        for i, u in enumerate(clique):
            for v in clique[i + 1:]:
                self.assertIn(v, self.g.vizinhos(u))
        for algoritmo in ("bfs", "dfs"):
            self.assertGreaterEqual(len(set(self.g.colorir(algoritmo).values())), len(clique))

    def test_bfs_e_dfs_otimos_em_ciclo_impar_e_par(self):
        for tamanho, esperado in ((5, 3), (6, 2)):
            discs = [{"codigo": f"C{i}", "nome": str(i), "professores": [f"P{i}", f"P{(i + 1) % tamanho}"]}
                     for i in range(tamanho)]
            g = GrafoConflitos(discs)
            self.assertEqual(len(set(g.colorir_bfs().values())), esperado)
            self.assertEqual(len(set(g.colorir_dfs().values())), esperado)

    def test_horarios(self):
        self.assertEqual(nome_horario(0), "Seg 08h")
        self.assertEqual(nome_horario(5), "Seg 10h")
        self.assertTrue(nome_horario(99).startswith("Horário extra"))


class TestApi(unittest.TestCase):
    def test_funcoes_json(self):
        estado = json.loads(api.estado())
        self.assertTrue(estado["ok"])
        self.assertEqual(len(estado["fluxo"]["nos"]), 46)
        self.assertEqual(estado["fluxo"]["semestres_minimos"], 7)
        chamadas = [api.fluxo_destrava("CIC0004"), api.fluxo_requisitos("FGA0030"),
                    api.fluxo_dfs("CIC0004"), api.fluxo_topologica(), api.fluxo_ciclo(),
                    api.fluxo_planejar('["CIC0004"]', 6), api.conflitos_colorir("bfs"), api.conflitos_colorir("dfs"),
                    api.conflitos_comparar()]
        for texto in chamadas:
            self.assertTrue(json.loads(texto)["ok"])

    def test_erros_viram_json(self):
        self.assertFalse(json.loads(api.fluxo_destrava("nada disso"))["ok"])
        self.assertFalse(json.loads(api.conflitos_colorir("magico"))["ok"])


if __name__ == "__main__":
    unittest.main()
