"""Arquivos do navegador (HTML/CSS/JS) devem ser revalidados a cada acesso, para mudanças aparecerem sem Ctrl+F5."""

import asyncio

import pytest


def _get(app, path):
    scope = {"type": "http", "method": "GET", "path": path, "raw_path": path.encode(), "query_string": b"",
             "headers": [], "root_path": "", "scheme": "http", "server": ("teste", 80), "http_version": "1.1"}
    mensagens = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(mensagem):
        mensagens.append(mensagem)

    asyncio.run(app(scope, receive, send))
    inicio = next(m for m in mensagens if m["type"] == "http.response.start")
    return inicio["status"], {k.decode().lower(): v.decode() for k, v in inicio["headers"]}


@pytest.fixture
def web(tmp_path):
    pytest.importorskip("starlette")
    from web_estatico import WebEstatico

    (tmp_path / "index.html").write_text("<!doctype html><title>t</title>", encoding="utf-8")
    (tmp_path / "styles.css").write_text("body{}", encoding="utf-8")
    return WebEstatico(directory=str(tmp_path), html=True)


@pytest.mark.parametrize("caminho", ["/", "/styles.css"])
def test_arquivos_do_navegador_pedem_revalidacao(web, caminho):
    status, cabecalhos = _get(web, caminho)
    assert status == 200
    assert cabecalhos["cache-control"] == "no-cache"
    assert "etag" in cabecalhos  # revalidação barata: o navegador recebe 304 quando nada mudou
