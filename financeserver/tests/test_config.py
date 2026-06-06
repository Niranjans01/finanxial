import importlib

import config


def test_ollama_host_defaults_to_11500():
    assert config.OLLAMA_HOST == "http://127.0.0.1:11500"


def test_ollama_host_normalizes_missing_scheme_and_bind_host(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "0.0.0.0:11434")

    reloaded = importlib.reload(config)

    assert reloaded.OLLAMA_HOST == "http://127.0.0.1:11500"
