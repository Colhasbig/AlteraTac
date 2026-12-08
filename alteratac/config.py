"""Configuração do usuário (últimas pastas usadas)."""
import json
import os
from pathlib import Path


def caminho_config() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "AlteraTac" / "config.json"
    return Path.home() / ".alteratac" / "config.json"


def carregar_config() -> dict:
    try:
        dados = json.loads(caminho_config().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def salvar_config(d: dict) -> None:
    p = caminho_config()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
