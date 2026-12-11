"""Foto de perfil: validada pelo conteúdo (só PNG e JPEG reais) e normalizada.

Mesmas defesas da logo da prancha: tamanho do arquivo limitado, dimensões conferidas no
cabeçalho antes de decodificar (bomba de descompressão) e só os decodificadores de PNG/JPEG.
O que é gravado é sempre uma imagem nova: PNG quadrado de 256 px, sem EXIF nem outros metadados.
"""

import io
import warnings

from PIL import Image, ImageOps

from geolume_worker.errors import InvalidInputError
from geolume_worker.prancha import LOGO_FORMATOS, LOGO_ORIGEM_MAX_LADO, LOGO_ORIGEM_MAX_PIXELS

AVATAR_MAX_BYTES = 2 * 1024 * 1024
AVATAR_LADO = 256
AVATAR_GRANDE = "Foto maior que 2 MB."


def _invalida() -> InvalidInputError:
    return InvalidInputError("avatar_invalido", "Foto deve ser uma imagem PNG ou JPEG válida.")


def _dimensoes() -> InvalidInputError:
    return InvalidInputError("avatar_dimensoes", "Foto com dimensões grandes demais.")


def normalizar_avatar(conteudo: bytes) -> bytes:
    """Devolve o PNG normalizado (recorte central quadrado, 256 px) ou levanta InvalidInputError."""
    if len(conteudo) > AVATAR_MAX_BYTES:
        raise InvalidInputError("avatar_grande", AVATAR_GRANDE)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(conteudo), formats=LOGO_FORMATOS) as imagem:
                largura, altura = imagem.size  # só o cabeçalho foi lido até aqui
                if max(largura, altura) > LOGO_ORIGEM_MAX_LADO or largura * altura > LOGO_ORIGEM_MAX_PIXELS:
                    raise _dimensoes()
                imagem.load()
                normalizada = ImageOps.exif_transpose(imagem).convert("RGBA")
    except InvalidInputError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise _dimensoes() from None
    except Exception:  # noqa: BLE001 — qualquer falha do decodificador é arquivo inválido
        raise _invalida() from None
    quadrada = ImageOps.fit(normalizada, (AVATAR_LADO, AVATAR_LADO), Image.Resampling.LANCZOS)
    saida = io.BytesIO()
    quadrada.save(saida, "PNG")
    return saida.getvalue()
