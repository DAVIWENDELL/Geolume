"""Entrega do frontend (worker/web) com revalidação obrigatória.

Sem Cache-Control, o navegador reaproveita index.html/styles.css antigos por heurística e mudanças
não aparecem. "no-cache" não desliga o cache: o navegador manda o ETag e recebe 304 se nada mudou.
"""

from starlette.staticfiles import StaticFiles


class WebEstatico(StaticFiles):
    async def get_response(self, path, scope):
        resposta = await super().get_response(path, scope)
        resposta.headers.setdefault("Cache-Control", "no-cache")
        return resposta
