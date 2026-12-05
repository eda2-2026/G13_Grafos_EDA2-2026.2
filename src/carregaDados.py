import json
from pathlib import Path

PASTA_DADOS = Path(__file__).parent.parent / "data"


def _ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def carregar_disciplinas(caminho=None):
    """134 disciplinas ofertadas na FCTE em 2026.2 (consulta pública do SIGAA)."""
    return _ler(Path(caminho) if caminho else PASTA_DADOS / "disciplinas.json")


def carregar_fluxo(caminho=None):
    """Matriz obrigatória de Engenharia de Software com os pré-requisitos (PPC 2024)."""
    return _ler(Path(caminho) if caminho else PASTA_DADOS / "fluxo_software.json")
