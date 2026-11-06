"""Foto de perfil: validada pelo conteúdo e gravada só normalizada (PNG quadrado de 256 px, sem metadados)."""

import io

import pytest

pytest.importorskip("PIL")
from PIL import Image  # noqa: E402

from avatar import AVATAR_LADO, AVATAR_MAX_BYTES, normalizar_avatar  # noqa: E402
from geolume_worker.errors import InvalidInputError  # noqa: E402


def _imagem(formato="PNG", tamanho=(600, 400), cor=(10, 120, 80)):
    buffer = io.BytesIO()
    Image.new("RGB", tamanho, cor).save(buffer, formato)
    return buffer.getvalue()


def _codigo(conteudo):
    with pytest.raises(InvalidInputError) as exc:
        normalizar_avatar(conteudo)
    return exc.value.codigo


@pytest.mark.parametrize("formato", ["PNG", "JPEG"])
def test_png_e_jpeg_viram_png_quadrado(formato):
    saida = normalizar_avatar(_imagem(formato))
    with Image.open(io.BytesIO(saida)) as imagem:
        assert imagem.format == "PNG"
        assert imagem.size == (AVATAR_LADO, AVATAR_LADO)


def test_imagem_pequena_tambem_vira_256():
    with Image.open(io.BytesIO(normalizar_avatar(_imagem(tamanho=(40, 90))))) as imagem:
        assert imagem.size == (AVATAR_LADO, AVATAR_LADO)


def test_metadados_nao_sobrevivem():
    buffer = io.BytesIO()
    exif = Image.Exif()
    exif[0x010E] = "descricao-secreta"  # ImageDescription
    Image.new("RGB", (300, 300)).save(buffer, "JPEG", exif=exif.tobytes())
    saida = normalizar_avatar(buffer.getvalue())
    assert b"descricao-secreta" not in saida


def test_maior_que_o_limite():
    assert _codigo(b"\x89PNG" + b"0" * AVATAR_MAX_BYTES) == "avatar_grande"


@pytest.mark.parametrize("conteudo", [b"", b"nao e imagem", _imagem("GIF"), _imagem("BMP")])
def test_conteudo_que_nao_e_png_nem_jpeg(conteudo):
    assert _codigo(conteudo) == "avatar_invalido"


def test_dimensoes_gigantes_recusadas_antes_de_decodificar():
    assert _codigo(_imagem(tamanho=(10_001, 1))) == "avatar_dimensoes"
