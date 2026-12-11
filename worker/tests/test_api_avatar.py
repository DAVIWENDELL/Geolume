"""Foto de perfil pela API: cada usuário só lê e troca a própria foto, guardada no banco já normalizada."""

import importlib
import io
import sys
from datetime import datetime, timezone

import pytest

ANA = {"user_id": "u-ana", "email": "ana@geolume.test", "tenant_id": "demo", "role": "member"}
BETO = {"user_id": "u-beto", "email": "beto@geolume.test", "tenant_id": "demo", "role": "admin"}
AGORA = datetime(2026, 11, 6, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def api(monkeypatch):
    pytest.importorskip("qgis.core")
    pytest.importorskip("fastapi")
    import db

    monkeypatch.setattr(db, "init_db", lambda *args, **kwargs: None)
    for name in ("api", "celery_app"):
        sys.modules.pop(name, None)
    module = importlib.import_module("api")
    monkeypatch.setattr(module, "_now", lambda: AGORA)
    yield module
    for name in ("api", "celery_app"):
        sys.modules.pop(name, None)


@pytest.fixture
def fotos(api, monkeypatch):
    """Coluna users.avatar_png/avatar_updated_at em memória."""
    estado = {}

    def set_avatar(user_id, png, now):
        if png is None:
            estado.pop(user_id, None)
        else:
            estado[user_id] = {"png": png, "updated_at": now}

    monkeypatch.setattr(api, "set_avatar", set_avatar)
    monkeypatch.setattr(api, "get_avatar", lambda user_id: estado.get(user_id))
    monkeypatch.setattr(api, "get_avatar_updated_at",
                        lambda user_id: estado[user_id]["updated_at"] if user_id in estado else None)
    return estado


def _png(tamanho=(500, 300)):
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", tamanho, (200, 30, 30)).save(buffer, "PNG")
    return buffer.getvalue()


def _upload(conteudo, nome="foto.png"):
    from fastapi import UploadFile

    return UploadFile(file=io.BytesIO(conteudo), filename=nome)


def status_de(chamada):
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        chamada()
    return exc.value.status_code, exc.value.detail


URL = f"/auth/me/avatar?v={int(AGORA.timestamp() * 1000)}"


def test_me_sem_foto(api, fotos):
    assert api.me(ANA) == {"email": "ana@geolume.test", "role": "member", "avatar": None}


def test_enviar_foto_grava_png_normalizado_e_devolve_url(api, fotos):
    from PIL import Image

    assert api.enviar_avatar(_upload(_png()), ANA) == {"avatar": URL}
    with Image.open(io.BytesIO(fotos["u-ana"]["png"])) as imagem:
        assert (imagem.format, imagem.size) == ("PNG", (256, 256))
    assert api.me(ANA)["avatar"] == URL


def test_ler_foto_devolve_png_com_cabecalhos_seguros(api, fotos):
    api.enviar_avatar(_upload(_png()), ANA)
    resposta = api.ler_avatar(ANA)
    assert resposta.status_code == 200
    assert resposta.media_type == "image/png"
    assert resposta.body == fotos["u-ana"]["png"]
    assert resposta.headers["cache-control"].startswith("private")
    assert resposta.headers["x-content-type-options"] == "nosniff"


def test_foto_e_de_cada_usuario(api, fotos):
    api.enviar_avatar(_upload(_png()), ANA)
    assert status_de(lambda: api.ler_avatar(BETO)) == (404, "Foto não disponível")
    assert api.me(BETO)["avatar"] is None


def test_ler_sem_foto_404(api, fotos):
    assert status_de(lambda: api.ler_avatar(ANA)) == (404, "Foto não disponível")


def test_arquivo_invalido_422_sem_gravar(api, fotos):
    status, detalhe = status_de(lambda: api.enviar_avatar(_upload(b"<svg/>", "foto.svg"), ANA))
    assert status == 422 and detalhe.startswith("avatar_invalido: ")
    assert fotos == {}


def test_arquivo_grande_413_sem_gravar(api, fotos):
    grande = _upload(b"\x89PNG" + b"0" * api.AVATAR_MAX_BYTES)
    assert status_de(lambda: api.enviar_avatar(grande, ANA)) == (413, "Foto maior que 2 MB.")
    assert fotos == {}


def test_remover_foto(api, fotos):
    api.enviar_avatar(_upload(_png()), ANA)
    assert api.remover_avatar(ANA).status_code == 204
    assert fotos == {}
    assert api.me(ANA)["avatar"] is None


def test_upload_da_foto_tem_limite_antes_do_multipart(api):
    limite, mensagem = api.UPLOAD_LIMITES["/auth/me/avatar"]
    assert limite == api.AVATAR_MAX_BYTES + api.MULTIPART_FOLGA
    assert mensagem == "Foto maior que 2 MB."


def test_rotas_que_alteram_exigem_csrf(api):
    rotas = {(r.path, m): r for r in api.app.routes if hasattr(r, "methods") for m in r.methods}
    for metodo in ("POST", "DELETE"):
        dependencias = [d.call for d in rotas[("/auth/me/avatar", metodo)].dependant.dependencies]
        assert api.check_csrf in dependencias


def test_login_devolve_a_url_da_foto(api, fotos, monkeypatch):
    import auth
    from fastapi import Response

    senha = "senha-de-teste-longa"
    usuario = {"id": "u-ana", "email": "ana@geolume.test", "role": "member", "active": True,
               "password_hash": auth.hash_password(senha), "avatar_updated_at": AGORA}
    monkeypatch.setattr(api, "get_user_by_email", lambda email: usuario)
    monkeypatch.setattr(api, "claim_login_attempt", lambda uid: True)
    monkeypatch.setattr(api, "reset_login_failures", lambda uid: None)
    monkeypatch.setattr(api, "create_session", lambda digest, uid, now: None)
    corpo = api.login(api.Credenciais(email="ana@geolume.test", password=senha), Response())
    assert corpo == {"email": "ana@geolume.test", "role": "member", "avatar": URL}


@pytest.mark.parametrize("rota", ["login", "me"])
def test_resposta_com_avatar_nulo_passa_na_validacao_do_fastapi(api, rota):
    """O FastAPI valida o retorno pela anotação: avatar nulo não pode virar erro 500."""
    import typing

    from pydantic import parse_obj_as  # Pydantic v1, a mesma validação que o FastAPI aplica

    tipo = typing.get_type_hints(getattr(api, rota))["return"]
    corpo = {"email": "ana@geolume.test", "role": "member", "avatar": None}
    assert parse_obj_as(tipo, corpo) == corpo
