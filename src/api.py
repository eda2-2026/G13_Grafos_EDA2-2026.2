"""Fachada usada pelo menu do terminal (main.py) e pelo front-end web.

No navegador, este módulo roda dentro do Pyodide: o JavaScript chama as
funções do fim do arquivo, que recebem e devolvem JSON (texto).
"""

import json

from src.carregaDados import carregar_disciplinas, carregar_fluxo
from src.grafo_prerequisitos import GrafoPrerequisitos
from src.grafo_conflitos import GrafoConflitos, ALGORITMOS, nome_horario


def _capturar(grafo, acao):
    """Executa `acao` registrando cada passo emitido pelo grafo."""
    passos = []
    grafo.ao_passo = passos.append
    try:
        resultado = acao()
    finally:
        grafo.ao_passo = None
    return resultado, passos


class SistemaGrafos:
    def __init__(self, disciplinas=None, fluxo=None):
        self.disciplinas = list(disciplinas if disciplinas is not None else carregar_disciplinas())
        dados_fluxo = fluxo if fluxo is not None else carregar_fluxo()
        self.fonte_fluxo = dados_fluxo.get("fonte", "") if isinstance(dados_fluxo, dict) else ""
        self.fluxo = dados_fluxo["disciplinas"] if isinstance(dados_fluxo, dict) else list(dados_fluxo)
        self.por_codigo = {d["codigo"]: d for d in self.disciplinas}
        self.prereq = GrafoPrerequisitos(self.fluxo, self.por_codigo)
        self.conflitos = GrafoConflitos(self.disciplinas, self.fluxo)

    # ------------------------------------------------------------ utilidades
    def nome(self, vid):
        for g in (self.prereq, self.conflitos):
            if vid in g:
                return g.vertices[vid]["nome"]
        return vid

    def _codigo_fluxo(self, texto):
        codigo = self.prereq.procurar(texto or "")
        if codigo is None:
            raise KeyError(f"Disciplina fora do fluxo de Eng. de Software: {texto}")
        return codigo

    # --------------------------------------------------------- pré-requisitos
    def destrava(self, texto):
        codigo = self._codigo_fluxo(texto)
        resultado, passos = _capturar(self.prereq, lambda: self.prereq.destrava(codigo))
        return codigo, resultado, passos

    def requisitos(self, texto):
        codigo = self._codigo_fluxo(texto)
        resultado, passos = _capturar(self.prereq, lambda: self.prereq.requisitos_de(codigo))
        return codigo, resultado, passos

    def dfs_fluxo(self, texto):
        codigo = self._codigo_fluxo(texto)
        resultado, passos = _capturar(self.prereq, lambda: self.prereq.dfs(codigo))
        return codigo, resultado, passos

    def topologica(self):
        return _capturar(self.prereq, self.prereq.ordenacao_topologica)

    def ciclo(self):
        return _capturar(self.prereq, self.prereq.encontrar_ciclo)

    def semestres_minimos(self):
        return self.prereq.semestres_minimos()

    def planejar(self, cursadas=(), maximo=6):
        cursadas = [c for c in cursadas if c in self.prereq]
        return self.prereq.planejar(cursadas, int(maximo)), self.prereq.disponiveis(cursadas)

    # ---------------------------------------------------------------- horários
    def colorir(self, algoritmo):
        cores, passos = _capturar(self.conflitos, lambda: self.conflitos.colorir(algoritmo))
        return cores, passos

    def comparar_coloracoes(self):
        linhas = []
        for chave, nome in ALGORITMOS.items():
            cores = self.conflitos.colorir(chave)
            linhas.append({"algoritmo": chave, "nome": nome, "cores": len(set(cores.values())),
                           "conflitos": len(self.conflitos.coloracao_valida(cores))})
        return linhas, self.conflitos.encontrar_clique()

    # ---------------------------------------------------------------- front-end
    def estado(self):
        cedo, cadeia = self.prereq.semestres_minimos()
        g = self.prereq
        fluxo = {
            "nos": [{"id": v, "nome": d["nome"], "periodo": d["periodo"], "ofertada": d["ofertada"],
                     "requisitos": g.descrever_requisitos(v), "cedo": cedo[v],
                     "entrada": g.grau_entrada(v), "saida": g.grau(v)}
                    for v, d in g.vertices.items()],
            "arestas": [list(a) for a in g.arestas()],
            "cadeia": cadeia,
            "semestres_minimos": max(cedo.values()),
            "fonte": self.fonte_fluxo,
        }
        c = self.conflitos
        conflitos = {
            "nos": [{"id": v, "nome": d["nome"], "professores": d["professores"],
                     "periodo": d["periodo_es"], "grau": c.grau(v)} for v, d in c.vertices.items()],
            "arestas": [{"de": u, "para": v, "motivos": c.motivo(u, v)} for u, v in c.arestas()],
            "clique": c.encontrar_clique(),
        }
        return {"fluxo": fluxo, "conflitos": conflitos, "algoritmos": ALGORITMOS}


# ======================================================================
# Funções chamadas pelo JavaScript (Pyodide). Sempre devolvem JSON.
# ======================================================================
_sistema = None


def _s():
    global _sistema
    if _sistema is None:
        _sistema = SistemaGrafos()
    return _sistema


def _json(funcao):
    try:
        return json.dumps({"ok": True, **funcao()}, ensure_ascii=False)
    except (KeyError, ValueError) as erro:
        mensagem = erro.args[0] if erro.args else str(erro)
        return json.dumps({"ok": False, "erro": str(mensagem)}, ensure_ascii=False)


def estado():
    return _json(lambda: _s().estado())


def _resultado_lista(trio):
    codigo, resultado, passos = trio
    return {"codigo": codigo, "resultado": resultado, "passos": passos}


def fluxo_destrava(texto):
    return _json(lambda: _resultado_lista(_s().destrava(texto)))


def fluxo_requisitos(texto):
    return _json(lambda: _resultado_lista(_s().requisitos(texto)))


def fluxo_dfs(texto):
    return _json(lambda: _resultado_lista(_s().dfs_fluxo(texto)))


def fluxo_topologica():
    def f():
        (ordem, niveis), passos = _s().topologica()
        return {"ordem": ordem, "niveis": niveis, "passos": passos}
    return _json(f)


def fluxo_ciclo():
    def f():
        ciclo, passos = _s().ciclo()
        return {"ciclo": ciclo, "passos": passos}
    return _json(f)


def fluxo_planejar(cursadas_json, maximo):
    def f():
        plano, disponiveis = _s().planejar(json.loads(cursadas_json), maximo)
        return {"plano": plano, "disponiveis": disponiveis}
    return _json(f)


def conflitos_colorir(algoritmo):
    def f():
        s = _s()
        cores, passos = s.colorir(algoritmo)
        grade = [{"horario": h, "disciplinas": d} for h, d in s.conflitos.grade(cores)]
        return {"cores": cores, "total": len(set(cores.values())), "grade": grade,
                "invalidas": len(s.conflitos.coloracao_valida(cores)), "passos": passos,
                "nome": ALGORITMOS[algoritmo]}
    return _json(f)


def conflitos_comparar():
    def f():
        linhas, clique = _s().comparar_coloracoes()
        return {"linhas": linhas, "clique": clique}
    return _json(f)


__all__ = ["SistemaGrafos", "estado", "fluxo_destrava", "fluxo_requisitos", "fluxo_dfs",
           "fluxo_topologica", "fluxo_ciclo", "fluxo_planejar", "conflitos_colorir",
           "conflitos_comparar", "nome_horario"]
