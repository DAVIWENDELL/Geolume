"""Contra o PostgreSQL real (contêiner api): GEOLUME_DB_INTEGRATION=1.

Usa um usuário temporário, apagado no fim; não toca jobs nem outros usuários.
"""

import os
import threading
import uuid
from contextlib import closing

import pytest

if os.environ.get("GEOLUME_DB_INTEGRATION") != "1":
    pytest.skip("só com GEOLUME_DB_INTEGRATION=1 e banco real", allow_module_level=True)

import db  # noqa: E402


def test_init_db_mantem_lock_ate_o_commit(monkeypatch):
    conectar = db.connect
    estados = []

    with closing(conectar()) as primeira, closing(conectar()) as segunda:
        primeira.set_session(isolation_level="READ COMMITTED")
        segunda.set_session(isolation_level="READ COMMITTED", autocommit=True)

        def consegue_lock():
            with segunda.cursor() as cur:
                cur.execute("SELECT pg_try_advisory_lock(731942)")
                obteve, = cur.fetchone()
                if obteve:
                    cur.execute("SELECT pg_advisory_unlock(731942)")
                return obteve

        class ConexaoObservada:
            def __enter__(self):
                return primeira.__enter__()

            def __exit__(self, *exc):
                try:
                    if exc[0] is None:
                        estados.append(consegue_lock())
                finally:
                    primeira.__exit__(*exc)

        monkeypatch.setattr(db, "connect", ConexaoObservada)
        db.init_db(retries=1)
        estados.append(consegue_lock())

        with segunda.cursor() as cur:
            cur.execute("SELECT to_regclass('jobs') IS NOT NULL")
            assert cur.fetchone() == (True,)

    assert estados == [False, True], "a segunda sessão só pode obter o lock após o commit"


@pytest.fixture
def usuario_temporario():
    db.init_db(retries=5)
    email = f"itest-{uuid.uuid4().hex}@geolume.test"
    user_id = db.create_user(email, "scrypt$sem-login", "member")
    yield user_id
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM users WHERE id = %s", (user_id,))


def test_tentativas_simultaneas_nao_passam_do_limite(usuario_temporario):
    barreira = threading.Barrier(12)
    aceitas = []

    def tentar():
        barreira.wait()
        aceitas.append(db.claim_login_attempt(usuario_temporario))

    threads = [threading.Thread(target=tentar) for _ in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert aceitas.count(True) == 5
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT failed_logins, locked_until > now() FROM users WHERE id = %s", (usuario_temporario,))
        assert cur.fetchone() == (0, True)


def test_sucesso_libera_o_bloqueio(usuario_temporario):
    for _ in range(5):
        db.claim_login_attempt(usuario_temporario)
    assert not db.claim_login_attempt(usuario_temporario)
    db.reset_login_failures(usuario_temporario)
    assert db.claim_login_attempt(usuario_temporario)


def test_prancha_ida_e_volta_no_jsonb(usuario_temporario):
    user = {"user_id": usuario_temporario, "tenant_id": "demo", "role": "member"}
    prancha = {"projeto": "Loteamento Sol", "responsavel": None, "cor_contorno": "#123456",
               "cor_preenchimento": "#FFC800", "legenda": "lateral", "logo": True}
    com, sem = uuid.uuid4().hex, uuid.uuid4().hex
    try:
        db.create_job(com, "a.geojson", owner_id=usuario_temporario, tenant_id="demo", task_id=com, prancha=prancha)
        db.create_job(sem, "b.geojson", owner_id=usuario_temporario, tenant_id="demo", task_id=sem)
        assert db.get_job_for(com, user)["prancha"] == prancha
        assert db.get_job_for(sem, user)["prancha"] is None
    finally:
        with db.connect() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM jobs WHERE id IN (%s, %s)", (com, sem))


def test_foto_de_perfil_grava_le_e_remove(usuario_temporario):
    from datetime import datetime, timezone

    agora = datetime(2026, 11, 6, 12, 0, tzinfo=timezone.utc)
    assert db.get_avatar(usuario_temporario) is None
    assert db.get_avatar_updated_at(usuario_temporario) is None
    db.set_avatar(usuario_temporario, b"\x89PNG-teste", agora)
    assert db.get_avatar(usuario_temporario) == {"png": b"\x89PNG-teste", "updated_at": agora}
    assert db.get_avatar_updated_at(usuario_temporario) == agora
    db.set_avatar(usuario_temporario, None, agora)
    assert db.get_avatar(usuario_temporario) is None
    assert db.get_avatar_updated_at(usuario_temporario) is None
