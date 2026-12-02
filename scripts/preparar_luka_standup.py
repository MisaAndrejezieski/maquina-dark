from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from rembg import new_session, remove


ROOT = Path(__file__).resolve().parent.parent
BODY_SOURCE = ROOT / "Luka" / "Selfie Estilosa com Rabo de Cavalo.png"
EXPRESSIONS_SOURCE = ROOT / "Luka" / "Tabela de Expressões e Sincronia Labial.png"
OUTPUT = ROOT / "motor" / "public" / "personagem" / "standup"
COLUMN_WIDTH = 192
FACE_CROP = (48, 78, 152, 158)
EXPRESSION_ROWS = (
    (0, 190),
    (230, 408),
    (442, 620),
)
EXPRESSION_NAMES = (
    "Normal",
    "Sorrindo",
    "Rindo Muito",
    "Piscando",
    "Com Língua",
    "Beijo",
    "Surpresa",
    "Chocada",
    "Brava",
    "Muito Brava",
    "Triste",
    "Chorando",
    "Entediada",
    "Desconfiada",
    "Dúvida",
    "Pensativa",
    "Animada",
    "Empolgada",
    "Tímida",
    "Envergonhada",
    "Assustada",
    "Preocupada",
    "Estressada",
    "Calma",
)


def create_cutout(
    image: Image.Image,
    session: object,
    keep_largest_component: bool = False,
) -> Image.Image:
    result = remove(image.convert("RGBA"), session=session, post_process_mask=True)
    if not isinstance(result, Image.Image):
        raise RuntimeError("rembg não retornou uma imagem PIL.")

    rgba = np.asarray(result.convert("RGBA"), dtype=np.uint8).copy()
    if keep_largest_component:
        mask = np.where(rgba[:, :, 3] >= 32, 255, 0).astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(
            mask, connectivity=8, ltype=cv2.CV_32S
        )
        if count <= 1:
            raise RuntimeError("Nenhum componente de expressão foi detectado.")
        largest_label = max(range(1, count), key=lambda label: int(stats[label, 4]))
        rgba[:, :, 3] = np.where(labels == largest_label, rgba[:, :, 3], 0)

    image_with_alpha = Image.fromarray(rgba, mode="RGBA")
    alpha = image_with_alpha.getchannel("A").point(lambda value: 0 if value < 8 else value)
    image_with_alpha.putalpha(alpha)
    bounds = alpha.getbbox()
    if bounds is None:
        raise RuntimeError("A remoção do fundo deixou a imagem sem pixels visíveis.")

    left, top, right, bottom = bounds
    margin = 12
    crop = (
        max(0, left - margin),
        max(0, top - margin),
        min(image_with_alpha.width, right + margin),
        min(image_with_alpha.height, bottom + margin),
    )
    return image_with_alpha.crop(crop)


def slugify(label: str) -> str:
    normalized = label.lower().replace("ç", "c").replace("ã", "a")
    normalized = normalized.replace("í", "i").replace("ú", "u")
    return re.sub(r"[^a-z0-9]+", "_", normalized).strip("_")


def main() -> None:
    for source in (BODY_SOURCE, EXPRESSIONS_SOURCE):
        if not source.is_file():
            raise FileNotFoundError(f"Imagem de entrada ausente: {source}")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    with Image.open(BODY_SOURCE) as image:
        body_source = image.convert("RGBA")
    with Image.open(EXPRESSIONS_SOURCE) as image:
        expressions_source = image.convert("RGBA")

    if expressions_source.width != COLUMN_WIDTH * 8:
        raise ValueError(
            "A tabela de expressões deve ter 8 colunas de 192 pixels."
        )
    if len(EXPRESSION_NAMES) != 24:
        raise ValueError("A lista de expressões deve conter exatamente 24 nomes.")

    session = new_session("u2net", providers=["CPUExecutionProvider"])
    with tempfile.TemporaryDirectory(prefix="luka-standup-", dir=OUTPUT) as temporary:
        staging = Path(temporary)
        faces_staging = staging / "faces"
        faces_staging.mkdir()
        body = create_cutout(body_source, session)
        body.save(staging / "corpo.png")

        expression_files: dict[str, str] = {}
        face_files: dict[str, str] = {}
        for index, name in enumerate(EXPRESSION_NAMES):
            row, column = divmod(index, 8)
            top, bottom = EXPRESSION_ROWS[row]
            left = column * COLUMN_WIDTH
            tile = expressions_source.crop(
                (left, top, left + COLUMN_WIDTH, min(bottom, expressions_source.height))
            )
            expression = create_cutout(tile, session, keep_largest_component=True)
            if row > 0:
                alpha = np.asarray(expression.getchannel("A"), dtype=np.uint8).copy()
                alpha[: min(28, expression.height), :] = 0
                expression.putalpha(Image.fromarray(alpha, mode="L"))
            filename = f"{slugify(name)}.png"
            expression.save(staging / filename)
            expression_files[name] = filename
            face_filename = filename
            face_crop = expression.crop(
                (
                    FACE_CROP[0],
                    FACE_CROP[1],
                    min(FACE_CROP[2], expression.width),
                    min(FACE_CROP[3], expression.height),
                )
            )
            face_mask = Image.new("L", face_crop.size, 0)
            ImageDraw.Draw(face_mask).ellipse(
                (1, 1, face_crop.width - 2, face_crop.height - 2),
                fill=255,
            )
            face_mask = face_mask.filter(ImageFilter.GaussianBlur(radius=6))
            face_crop.putalpha(
                ImageChops.multiply(face_crop.getchannel("A"), face_mask)
            )
            face_crop.save(faces_staging / face_filename)
            face_files[name] = f"faces/{face_filename}"

        manifest = {
            "body_source": str(BODY_SOURCE.relative_to(ROOT)),
            "expressions_source": str(EXPRESSIONS_SOURCE.relative_to(ROOT)),
            "body": "corpo.png",
            "body_size": {"width": body.width, "height": body.height},
            "expression_count": len(expression_files),
            "expressions": expression_files,
            "faces": face_files,
        }
        (staging / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        face_output = OUTPUT / "faces"
        face_output.mkdir(exist_ok=True)
        for filename in ("corpo.png", *expression_files.values(), "manifest.json"):
            os.replace(staging / filename, OUTPUT / filename)
        for filename in face_files.values():
            face_name = Path(filename).name
            os.replace(faces_staging / face_name, face_output / face_name)

    print(
        f"Assets gerados em {OUTPUT.relative_to(ROOT)}: "
        f"1 corpo completo e {len(expression_files)} expressões."
    )


if __name__ == "__main__":
    main()
