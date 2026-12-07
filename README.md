# G13_Grafos_EDA2-2026.2

## Grafos com as Matérias da UnB Gama

Projeto desenvolvido para a disciplina de **Estruturas de Dados e Algoritmos 2 (EDA2)**.

Este trabalho continua a série dos anteriores ([Busca](https://github.com/eda2-2026/G13_Busca_EDA2-2026.2), [Ordenação](https://github.com/eda2-2026/G13_Ordenacao_EDA2-2026.2) e [Árvores](https://github.com/eda2-2026/G13_Arvores_EDA2-2026.2)) e usa a mesma base de disciplinas. Desta vez, as disciplinas viram **vértices de dois grafos**, e cada grafo responde a uma pergunta real de quem estuda na FCTE. Todos os algoritmos foram implementados do zero em Python. Há também uma **interface web** que anima cada passo.

**Acesse:** https://eda2-2026.github.io/G13_Grafos_EDA2-2026.2/

## Alunos

| Matrícula | Nome |
| --- | --- |
| 23/1030691 | Guilherme Ferreira Brandão |

## Sobre o projeto

| Grafo | Vértices | Aresta | Tipo | Pergunta que responde |
| --- | --- | --- | --- | --- |
| **1. Horários** (`src/grafo_conflitos.py`) | 134 disciplinas de 2026.2 | A — B: não podem ter o mesmo horário | não dirigido | Quantos horários diferentes uma grade sem choque precisa? |
| **2. Pré-requisitos** (`src/grafo_prerequisitos.py`) | 46 disciplinas obrigatórias de Eng. de Software | A → B: A é pré-requisito de B | dirigido acíclico (DAG) | O que essa disciplina libera? O que preciso antes? Em quantos semestres dá para se formar? |

Os dois herdam de uma classe base (`src/grafo.py`) com lista de adjacência, BFS, DFS, menor caminho, componentes conexos e teste de bipartição.

### Dados

- `data/disciplinas.json`: as **134 disciplinas da FCTE em 2026.2**, da consulta pública de turmas do SIGAA (a mesma base dos trabalhos anteriores).
- `data/fluxo_software.json`: a **matriz obrigatória de Engenharia de Software** com os pré-requisitos, tirada da Tabela 41 do [Projeto Pedagógico do Curso (PPC, versão de 16/12/2024)](https://software.unb.br/images/ESW/PPC_Software_2024_12_16.pdf).

Os pré-requisitos têm **E** e **OU**. Por exemplo, Fundamentos de Arquitetura de Computadores exige `(ENE0277 OU FGA0071) E FGA0073`. No JSON, cada disciplina guarda uma lista de grupos ligados por E; dentro de cada grupo, as alternativas são ligadas por OU. Códigos que não estão na matriz (equivalentes de outros currículos, como `ENE0277`) continuam valendo para a regra, mas não viram arestas.

### Grafo 1 — Horários 

Duas disciplinas ficam ligadas se **dividem um professor** (ele não dá duas aulas ao mesmo tempo) ou se são **obrigatórias do mesmo período de Eng. de Software** (a turma daquele semestre cursa as duas juntas). Cada aresta guarda o motivo.

Dar um **horário** para cada disciplina sem choque é **colorir o grafo**: vizinhos não podem ter a mesma cor. Achar o número mínimo de cores (número cromático) é NP-difícil.

O grafo é percorrido por **BFS** ou por **DFS**, e cada disciplina visitada recebe o menor horário que nenhuma vizinha já usa:

| Busca | Como percorre o grafo | Custo |
| --- | --- | --- |
| **BFS** (busca em largura) | fila: colore a disciplina, coloca as vizinhas no fim da fila e segue camada por camada | O(V + E) |
| **DFS** (busca em profundidade) | pilha (recursão): colore e desce pela primeira vizinha ainda não vista, voltando só no fim do caminho | O(V + E) |

Na BFS e na DFS, cada componente conexo começa pela disciplina de maior grau ainda não visitada.

Para saber se o resultado é bom, o programa procura uma **clique** (vértices todos ligados entre si). Uma clique com *k* vértices obriga qualquer coloração a usar pelo menos *k* cores.

Resultados: são **171 conflitos**. BFS e DFS usam **7 horários**, e há uma clique de 7 disciplinas (o 3º período de Eng. de Software). Logo, **7 é o mínimo possível**: neste grafo, a coloração encontrada é ótima.

### Grafo 2 — Pré-requisitos 

| Operação | Algoritmo | Custo |
| --- | --- | --- |
| O que uma disciplina libera | **BFS** pelas setas (distância = semestres de dependência) | O(V + E) |
| O que preciso cursar antes | **BFS reversa**; num grupo com OU, segue só a alternativa mais rápida | O(V + E) |
| Percurso em profundidade | **DFS** recursiva | O(V + E) |
| Ordem válida para cursar tudo | **Ordenação topológica de Kahn** (fila de vértices com grau de entrada 0) | O(V + E) |
| O grafo tem ciclo? | **DFS com três cores**: aresta para um vértice cinza fecha um ciclo | O(V + E) |
| Mínimo de semestres | **Caminho mais longo em DAG** com programação dinâmica na ordem topológica | O(V + E) |
| Plano semestre a semestre | **Topológica com prioridade**: entram primeiro as disciplinas com a maior cadeia de dependentes, até o limite por semestre | O(S · (V log V + E)) |

Resultados com a matriz real:

- O grafo é **acíclico**, como deveria.
- A ordenação topológica tem **7 níveis**. Mesmo sem limite de carga, ninguém se forma em menos de **7 semestres**.
- O **caminho crítico** é `CIC0004 → FGA0158 → FGA0312 → FGA0313 → FGA0208 → FGA0242 → FGA0316` (APC → OO → MDS → Requisitos → Arquitetura → TPPE → EPS). Atrasar qualquer uma delas atrasa a formatura.
- **Algoritmos e Programação de Computadores** é a disciplina que mais destrava: 16 outras dependem dela, direta ou indiretamente.

> TCC, estágio e extensão não têm pré-requisito na tabela do PPC. Na prática, exigem créditos mínimos, e o modelo não considera isso.

## Interface web

A interface fica em `web/`. Ela usa HTML, CSS e JavaScript, com **D3.js** para desenhar os grafos. O código Python roda **dentro do navegador**, com o [Pyodide](https://pyodide.org). A lógica não foi reescrita em JavaScript: o front chama as funções de `src/api.py`, e os algoritmos devolvem cada passo (vértice atual, fila ou pilha, arestas usadas, cores) para a animação.

- **Horários (tela principal):** escolha BFS ou DFS e veja a coloração passo a passo. Na BFS aparece a fila, e na DFS aparece a pilha. O gráfico compara as duas buscas com o mínimo possível (a clique), e a grade final mostra as matérias de cada horário.
- **Pré-requisitos:** escolha uma matéria e veja o que ela libera ou o que é preciso antes (BFS). Também mostra a ordem para cursar tudo (Kahn, com o número de pré-requisitos que ainda faltam em cada matéria), o caminho mais longo, a detecção de ciclo e o **simulador de curso**: você marca o que já cursou (por período ou clicando nas matérias) e recebe um plano de semestres.
- **Nome ou código:** um botão no topo troca o que aparece escrito nas matérias. Vale para o grafo, as listas, a fila e o texto de cada passo.
- Clique em uma matéria para ver os detalhes. Tem tema claro e escuro, zoom e funciona no celular.

![Grafo de conflitos de horário](images/horarios.png)

![Coloração por BFS, passo a passo, com a fila](images/coloracao-passo.png)

![Coloração por DFS, passo a passo, com a pilha](images/coloracao-dfs.png)

![Grade montada](images/coloracao-final.png)

![Mesmo grafo mostrando os códigos](images/horarios-codigo.png)

![Grafo de pré-requisitos](images/fluxo.png)

![BFS: o que Estruturas de Dados 1 libera](images/bfs-libera.png)

![Ordenação topológica de Kahn](images/kahn.png)

![Plano de semestres](images/plano-semestres.png)

## Como executar

É necessário ter Python 3 instalado. O projeto usa apenas a biblioteca padrão.

### Interface web (local)

Na raiz do projeto, execute:

```bash
python -m http.server 8000
```

Depois, abra `http://localhost:8000/web/` no navegador. É preciso internet para carregar o Pyodide e o D3 pelas CDNs.

### Menu no terminal

```bash
python main.py
```

```text
1 - Horários sem choque (coloração)
    1 - Colorir com BFS (busca em largura)
    2 - Colorir com DFS (busca em profundidade)
    3 - Comparar BFS e DFS
    4 - Com quem uma disciplina conflita
2 - Pré-requisitos do curso
    1 - O que uma disciplina destrava (BFS)
    2 - O que preciso cursar antes (BFS reversa)
    3 - Percurso em profundidade (DFS)
    4 - Ordenação topológica (Kahn)
    5 - Detectar ciclo (DFS com cores)
    6 - Semestres mínimos e caminho crítico
    7 - Planejar meu fluxo
0 - Sair
```

### Testes

```bash
python -m unittest discover tests -v
```

São 24 testes. Eles conferem:

- BFS, DFS, caminhos, componentes e bipartição num grafo pequeno, feito à mão.
- Que a ordenação topológica respeita todas as arestas, inclusive com o fluxo embaralhado em 20 ordens diferentes.
- Que o ciclo é encontrado quando existe e que o fluxo real é acíclico.
- O caminho crítico, as regras com OU e que todo plano de semestres respeita os pré-requisitos e o limite por semestre.
- Que as colorações por BFS e por DFS não deixam vizinhos com a mesma cor e nunca usam menos cores que a clique.
- Que a coloração por BFS usa fila, a por DFS usa pilha, cada vértice é colorido uma vez e a DFS realmente desce de vizinho em vizinho.
- Que BFS e DFS acertam o número de cores de ciclos pares (2) e ímpares (3).
- Que as funções usadas pelo front devolvem JSON válido, inclusive nos erros.

## Deploy

O workflow `.github/workflows/pages.yml` roda os testes e publica o site no **GitHub Pages** a cada push na branch `main`.


## Estrutura

```text
main.py                      menu no terminal
src/grafo.py                 grafo base: lista de adjacência, BFS, DFS, caminho, componentes, bipartição
src/grafo_conflitos.py       conflitos de horário: coloração por BFS e DFS; clique
src/grafo_prerequisitos.py   DAG do curso: Kahn, ciclo, caminho crítico, plano de semestres
src/api.py                   fachada usada pelo terminal e pelo front (JSON)
src/carregaDados.py          leitura dos JSONs
src/normaliza.py             normalização de texto (acentos, maiúsculas)
web/                         interface (HTML, CSS, JS + D3 + Pyodide)
tests/test_grafos.py         testes
data/disciplinas.json        134 disciplinas da FCTE 2026.2
data/fluxo_software.json     matriz obrigatória de Eng. de Software com pré-requisitos (PPC 2024)
```



## Vídeo de apresentação
[![Vídeo de apresentação](https://img.youtube.com/vi/oBCBdyQjE5s/maxresdefault.jpg)](https://youtu.be/oBCBdyQjE5s)

