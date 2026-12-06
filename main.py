from src.api import SistemaGrafos
from src.grafo_conflitos import ALGORITMOS, nome_horario


def titulo(texto):
    print("\n" + texto)
    print("-" * len(texto))


def listar(sistema, itens, rotulo_dist=None):
    if not itens:
        print("Nenhuma disciplina.")
    for codigo, dist in itens:
        extra = f" [{rotulo_dist} {dist}]" if rotulo_dist else ""
        print(f"  {codigo} - {sistema.nome(codigo)}{extra}")


def ler_cursadas(sistema):
    texto = input("Códigos já cursados (separados por vírgula, enter = nenhum): ")
    cursadas = [c.strip().upper() for c in texto.split(",") if c.strip()]
    desconhecidas = [c for c in cursadas if c not in sistema.prereq]
    if desconhecidas:
        print("Ignorando códigos fora do fluxo: " + ", ".join(desconhecidas))
    return [c for c in cursadas if c in sistema.prereq]


def menu_prerequisitos(sistema):
    while True:
        titulo("Pré-requisitos (Eng. de Software)")
        print("1 - O que uma disciplina destrava (BFS)")
        print("2 - O que preciso cursar antes (BFS reversa)")
        print("3 - Percurso em profundidade (DFS)")
        print("4 - Ordenação topológica (Kahn)")
        print("5 - Detectar ciclo (DFS com cores)")
        print("6 - Semestres mínimos e caminho crítico")
        print("7 - Planejar meu fluxo")
        print("0 - Voltar")
        op = input("Opção: ").strip()
        try:
            if op == "1":
                codigo, itens, _ = sistema.destrava(input("Código ou nome: "))
                print(f"{codigo} libera {len(itens)} disciplinas:")
                listar(sistema, itens, "distância")
            elif op == "2":
                codigo, itens, _ = sistema.requisitos(input("Código ou nome: "))
                print(f"Antes de {codigo} é preciso cursar {len(itens)} disciplinas:")
                listar(sistema, itens, "distância")
                print("Requisito direto: " + sistema.prereq.descrever_requisitos(codigo))
            elif op == "3":
                codigo, ordem, _ = sistema.dfs_fluxo(input("Código ou nome: "))
                print("Ordem da DFS:")
                for i, c in enumerate(ordem, 1):
                    print(f"  {i:>2}. {c} - {sistema.nome(c)}")
            elif op == "4":
                (ordem, niveis), _ = sistema.topologica()
                for i, nivel in enumerate(niveis, 1):
                    print(f"  Nível {i}: " + ", ".join(sistema.nome(c) for c in nivel))
                print(f"Total: {len(ordem)} disciplinas.")
            elif op == "5":
                ciclo, _ = sistema.ciclo()
                print("Ciclo: " + " -> ".join(ciclo) if ciclo else "Nenhum ciclo: o grafo é um DAG.")
            elif op == "6":
                cedo, cadeia = sistema.semestres_minimos()
                print(f"Sem limite de disciplinas, dá para se formar em {max(cedo.values())} semestres.")
                print("Caminho crítico: " + " -> ".join(sistema.nome(c) for c in cadeia))
            elif op == "7":
                cursadas = ler_cursadas(sistema)
                maximo = int(input("Máximo de disciplinas por semestre [6]: ") or 6)
                plano, disponiveis = sistema.planejar(cursadas, maximo)
                print("Liberadas agora: " + (", ".join(sistema.nome(c) for c in disponiveis) or "nenhuma"))
                for i, semestre in enumerate(plano, 1):
                    print(f"  Semestre {i}: " + ", ".join(sistema.nome(c) for c in semestre))
            elif op == "0":
                return
            else:
                print("Opção inválida.")
        except (KeyError, ValueError) as erro:
            print(erro.args[0] if erro.args else erro)


def menu_conflitos(sistema):
    g = sistema.conflitos
    while True:
        titulo("Horários sem choque (coloração)")
        print(f"{g.n} disciplinas e {g.m} conflitos.")
        print("1 - Colorir com BFS (busca em largura)")
        print("2 - Colorir com DFS (busca em profundidade)")
        print("3 - Comparar BFS e DFS")
        print("4 - Com quem uma disciplina conflita")
        print("0 - Voltar")
        op = input("Opção: ").strip()
        if op in ("1", "2"):
            algoritmo = ["bfs", "dfs"][int(op) - 1]
            cores, _ = sistema.colorir(algoritmo)
            print(f"{ALGORITMOS[algoritmo]}: {len(set(cores.values()))} horários.")
            for horario, codigos in g.grade(cores):
                print(f"\n  {horario} ({len(codigos)} disciplinas)")
                for c in codigos:
                    print(f"    {c} - {sistema.nome(c)}")
        elif op == "3":
            linhas, clique = sistema.comparar_coloracoes()
            for l in linhas:
                print(f"  {l['nome']:<40} {l['cores']} cores, {l['conflitos']} conflitos")
            print(f"Clique encontrada com {len(clique)} disciplinas: " + ", ".join(sistema.nome(c) for c in clique))
            print("Nenhuma coloração pode usar menos cores que o tamanho de uma clique.")
        elif op == "4":
            codigo = input("Código da disciplina (ex.: FGA0030): ").strip().upper()
            if codigo not in g:
                print("Disciplina não encontrada.")
                continue
            for v in g.vizinhos(codigo):
                print(f"  {v} - {sistema.nome(v)} ({'; '.join(g.motivo(codigo, v))})")
            if not g.vizinhos(codigo):
                print("Sem conflitos.")
        elif op == "0":
            return
        else:
            print("Opção inválida.")


def main():
    sistema = SistemaGrafos()
    print(f"{len(sistema.disciplinas)} disciplinas de 2026.2 e "
          f"{sistema.prereq.n} disciplinas obrigatórias no fluxo de Eng. de Software.")
    while True:
        titulo("Grafos UnB Gama")
        print("1 - Horários sem choque (coloração)")
        print("2 - Pré-requisitos do curso")
        print("0 - Sair")
        op = input("Opção: ").strip()
        if op == "1":
            menu_conflitos(sistema)
        elif op == "2":
            menu_prerequisitos(sistema)
        elif op == "0":
            break
        else:
            print("Opção inválida.")


if __name__ == "__main__":
    main()
