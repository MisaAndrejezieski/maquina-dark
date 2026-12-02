from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Sequence

import cv2
import numpy as np
from PIL import Image
from rembg import new_session, remove


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT / "motor" / "public" / "personagem" / "luka_sheet.png"
DEFAULT_OUTPUT = DEFAULT_INPUT.parent
ALPHA_THRESHOLD = 32
MIN_COMPONENT_AREA = 48
HEAD_COLUMNS = 6
HEAD_ROWS = 2
MOUTH_COUNT = 12
HEAD_X_EDGES = (0.218, 0.352, 0.475, 0.592, 0.706, 0.814, 0.915)
HEAD_Y_EDGES = (0.0, 0.205, 0.425)
MOUTH_X_EDGES = (1400, 1466, 1536)
MOUTH_Y_EDGES = (378, 425, 471, 516, 563, 610, 665)


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Component:
    label: int
    area: int
    box: Box
    center_x: float
    center_y: float


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Remove o fundo da planilha Luka e exporta peças PNG com alpha."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="PNG de entrada (padrao: motor/public/personagem/luka_sheet.png)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Pasta de saida (padrao: motor/public/personagem)",
    )
    parser.add_argument(
        "--model",
        default="u2net",
        help="Modelo rembg (padrao: u2net)",
    )
    return parser.parse_args()


def remove_background(source: Path, model_name: str) -> Image.Image:
    session = new_session(model_name, providers=["CPUExecutionProvider"])
    with Image.open(source) as image:
        rgba = image.convert("RGBA")
    result = remove(rgba, session=session, post_process_mask=True)
    if not isinstance(result, Image.Image):
        raise RuntimeError("rembg nao retornou uma imagem PIL.")

    foreground = np.asarray(rgba, dtype=np.uint8)
    cutout = np.asarray(result.convert("RGBA"), dtype=np.uint8).copy()
    height, width = foreground.shape[:2]
    flood_mask = np.zeros((height + 2, width + 2), dtype=np.uint8)
    flood_flags = (
        4
        | cv2.FLOODFILL_MASK_ONLY
        | cv2.FLOODFILL_FIXED_RANGE
        | (1 << 8)
    )
    color_tolerance = (45, 45, 45)
    for seed in (
        (2, 2),
        (width - 3, 2),
        (2, height - 3),
        (width - 3, height - 3),
    ):
        cv2.floodFill(
            foreground[:, :, :3].copy(),
            flood_mask,
            seed,
            (0, 0, 0),
            loDiff=color_tolerance,
            upDiff=color_tolerance,
            flags=flood_flags,
        )

    checkerboard = flood_mask[1:-1, 1:-1] == 1
    cutout[checkerboard, 3] = 0
    return Image.fromarray(cutout, mode="RGBA")


def make_components(alpha: np.ndarray) -> tuple[np.ndarray, list[Component]]:
    mask = np.where(alpha >= ALPHA_THRESHOLD, 255, 0).astype(np.uint8)
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(
        mask, connectivity=8, ltype=cv2.CV_32S
    )
    components: list[Component] = []
    for label in range(1, count):
        x, y, width, height, area = (int(value) for value in stats[label])
        if area < MIN_COMPONENT_AREA:
            continue
        components.append(
            Component(
                label=label,
                area=area,
                box=Box(x=x, y=y, width=width, height=height),
                center_x=float(centroids[label][0]),
                center_y=float(centroids[label][1]),
            )
        )
    return labels, components


def expand_box(box: Box, margin: int, width: int, height: int) -> Box:
    left = max(0, box.x - margin)
    top = max(0, box.y - margin)
    right = min(width, box.x + box.width + margin)
    bottom = min(height, box.y + box.height + margin)
    return Box(left, top, right - left, bottom - top)


def union_box(components: Sequence[Component]) -> Box:
    if not components:
        raise ValueError("Nao ha componentes para recortar.")
    left = min(component.box.x for component in components)
    top = min(component.box.y for component in components)
    right = max(
        component.box.x + component.box.width for component in components
    )
    bottom = max(
        component.box.y + component.box.height for component in components
    )
    return Box(left, top, right - left, bottom - top)


def save_group(
    image: Image.Image,
    labels: np.ndarray,
    components: Sequence[Component],
    path: Path,
    margin: int,
) -> Box:
    image_width, image_height = image.size
    crop_box = expand_box(union_box(components), margin, image_width, image_height)
    left, top = crop_box.x, crop_box.y
    right, bottom = left + crop_box.width, top + crop_box.height

    rgba = np.asarray(image, dtype=np.uint8)[top:bottom, left:right].copy()
    label_crop = labels[top:bottom, left:right]
    keep = np.isin(label_crop, [component.label for component in components])
    rgba[:, :, 3] = np.where(keep, rgba[:, :, 3], 0).astype(np.uint8)
    Image.fromarray(rgba, mode="RGBA").save(path)
    return crop_box


def remove_body_neighbor_artifacts(path: Path, source_box: Box) -> None:
    with Image.open(path) as image:
        body = np.asarray(image.convert("RGBA"), dtype=np.uint8).copy()

    artifact_left = max(0, 320 - source_box.x)
    artifact_top = max(0, 420 - source_box.y)
    if artifact_left < body.shape[1] and artifact_top < body.shape[0]:
        body[artifact_top:, artifact_left:, 3] = 0

    Image.fromarray(body, mode="RGBA").save(path)


def find_largest(
    components: Sequence[Component],
    predicate: Callable[[Component], bool],
    description: str,
) -> Component:
    candidates = [component for component in components if predicate(component)]
    if not candidates:
        raise RuntimeError(f"Nao foi possivel detectar: {description}")
    return max(candidates, key=lambda component: component.area)


def save_alpha_region(
    image: Image.Image,
    path: Path,
    x_start: int,
    y_start: int,
    x_end: int,
    y_end: int,
    margin: int,
) -> Box:
    rgba = np.asarray(image, dtype=np.uint8)
    alpha_region = rgba[y_start:y_end, x_start:x_end, 3]
    visible_y, visible_x = np.where(alpha_region >= ALPHA_THRESHOLD)
    if visible_x.size == 0:
        raise RuntimeError(f"Nenhum pixel visivel na regiao de {path.name}.")

    left = x_start + int(visible_x.min())
    top = y_start + int(visible_y.min())
    right = x_start + int(visible_x.max()) + 1
    bottom = y_start + int(visible_y.max()) + 1
    image_width, image_height = image.size
    crop_box = expand_box(
        Box(left, top, right - left, bottom - top),
        margin,
        image_width,
        image_height,
    )
    crop_left, crop_top = crop_box.x, crop_box.y
    crop_right = crop_left + crop_box.width
    crop_bottom = crop_top + crop_box.height
    result = rgba[crop_top:crop_bottom, crop_left:crop_right].copy()

    keep = np.zeros(result.shape[:2], dtype=bool)
    keep_top = max(y_start, crop_top) - crop_top
    keep_left = max(x_start, crop_left) - crop_left
    keep_bottom = min(y_end, crop_bottom) - crop_top
    keep_right = min(x_end, crop_right) - crop_left
    keep[keep_top:keep_bottom, keep_left:keep_right] = (
        result[keep_top:keep_bottom, keep_left:keep_right, 3] >= ALPHA_THRESHOLD
    )
    result[:, :, 3] = np.where(keep, result[:, :, 3], 0).astype(np.uint8)
    Image.fromarray(result, mode="RGBA").save(path)
    return crop_box


def extract_heads(
    image: Image.Image,
    output_dir: Path,
    margin: int,
) -> list[Box]:
    image_width, image_height = image.size
    if image_width < MOUTH_X_EDGES[-1] or image_height < MOUTH_Y_EDGES[-1]:
        raise RuntimeError(
            "A planilha e menor que o layout de referencia esperado (1536x1024)."
        )

    x_edges = [round(edge * image_width) for edge in HEAD_X_EDGES]
    y_edges = [round(edge * image_height) for edge in HEAD_Y_EDGES]
    alpha_mask = np.asarray(image.getchannel("A")) >= ALPHA_THRESHOLD
    boxes: list[Box] = []
    for row in range(HEAD_ROWS):
        y_start, y_end = y_edges[row : row + 2]
        x_edges_for_row = list(x_edges)
        search_radius = max(8, round(image_width * 0.016))
        for boundary_index in range(1, HEAD_COLUMNS):
            expected = x_edges[boundary_index]
            candidates = range(
                max(x_edges[boundary_index - 1] + 1, expected - search_radius),
                min(x_edges[boundary_index + 1], expected + search_radius + 1),
            )
            x_edges_for_row[boundary_index] = min(
                candidates,
                key=lambda x: (
                    int(alpha_mask[y_start:y_end, x].sum()),
                    abs(x - expected),
                ),
            )

        for column in range(HEAD_COLUMNS):
            name = f"exp_{row * HEAD_COLUMNS + column + 1:02d}.png"
            box = save_alpha_region(
                image,
                output_dir / name,
                x_edges_for_row[column],
                y_start,
                x_edges_for_row[column + 1],
                y_end,
                margin,
            )
            boxes.append(box)
    return boxes


def extract_mouths(
    source: Path,
    output_dir: Path,
    margin: int,
) -> list[Box]:
    with Image.open(source) as image:
        rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
    if rgb.shape[1] < MOUTH_X_EDGES[-1] or rgb.shape[0] < MOUTH_Y_EDGES[-1]:
        raise RuntimeError("A planilha e menor que a regiao de bocas esperada.")

    red, green, blue = (
        rgb[:, :, 0].astype(np.int16),
        rgb[:, :, 1].astype(np.int16),
        rgb[:, :, 2].astype(np.int16),
    )
    red_mask = (
        (red >= 100)
        & (red > green * 1.25)
        & (red > blue * 1.2)
        & (green < 175)
    ).astype(np.uint8)

    mouth_x_start, mouth_x_end = MOUTH_X_EDGES[0], MOUTH_X_EDGES[-1]
    mouth_y_start, mouth_y_end = MOUTH_Y_EDGES[0], MOUTH_Y_EDGES[-1]
    region = red_mask[mouth_y_start:mouth_y_end, mouth_x_start:mouth_x_end]
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(
        region, connectivity=8, ltype=cv2.CV_32S
    )
    mouth_components: list[tuple[int, float, float]] = []
    for label in range(1, count):
        area = int(stats[label, cv2.CC_STAT_AREA])
        if area < 25:
            continue
        mouth_components.append(
            (
                label,
                float(centroids[label][0] + mouth_x_start),
                float(centroids[label][1] + mouth_y_start),
            )
        )

    boxes: list[Box] = []
    for row in range(len(MOUTH_Y_EDGES) - 1):
        for column in range(len(MOUTH_X_EDGES) - 1):
            x_start, x_end = MOUTH_X_EDGES[column : column + 2]
            y_start, y_end = MOUTH_Y_EDGES[row : row + 2]
            selected = [
                label
                for label, center_x, center_y in mouth_components
                if x_start <= center_x < x_end and y_start <= center_y < y_end
            ]
            if not selected:
                raise RuntimeError(
                    f"Nenhuma boca detectada na linha {row + 1}, "
                    f"coluna {column + 1}."
                )

            local = np.isin(
                labels[
                    y_start - mouth_y_start : y_end - mouth_y_start,
                    x_start - mouth_x_start : x_end - mouth_x_start,
                ],
                selected,
            ).astype(np.uint8)
            contours, _ = cv2.findContours(
                local, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            points = np.concatenate(contours, axis=0)
            hull = cv2.convexHull(points)
            alpha = np.zeros(local.shape, dtype=np.uint8)
            cv2.fillConvexPoly(alpha, hull, 255)
            mouth_image = np.zeros((*local.shape, 4), dtype=np.uint8)
            mouth_image[:, :, :3] = rgb[y_start:y_end, x_start:x_end]
            mouth_image[:, :, 3] = alpha

            visible_y, visible_x = np.where(alpha > 0)
            left = x_start + int(visible_x.min())
            top = y_start + int(visible_y.min())
            right = x_start + int(visible_x.max()) + 1
            bottom = y_start + int(visible_y.max()) + 1
            crop_box = expand_box(
                Box(left, top, right - left, bottom - top),
                margin,
                rgb.shape[1],
                rgb.shape[0],
            )
            crop_left, crop_top = crop_box.x, crop_box.y
            output = np.zeros(
                (crop_box.height, crop_box.width, 4), dtype=np.uint8
            )
            local_top = crop_top - y_start
            local_left = crop_left - x_start
            local_bottom = local_top + crop_box.height
            local_right = local_left + crop_box.width
            source_top = max(0, local_top)
            source_left = max(0, local_left)
            source_bottom = min(mouth_image.shape[0], local_bottom)
            source_right = min(mouth_image.shape[1], local_right)
            dest_top = source_top - local_top
            dest_left = source_left - local_left
            dest_bottom = dest_top + source_bottom - source_top
            dest_right = dest_left + source_right - source_left
            output[dest_top:dest_bottom, dest_left:dest_right] = mouth_image[
                source_top:source_bottom, source_left:source_right
            ]

            number = row * (len(MOUTH_X_EDGES) - 1) + column + 1
            Image.fromarray(output).save(output_dir / f"boca_{number:02d}.png")
            boxes.append(crop_box)

    return boxes


def validate_png(path: Path) -> dict[str, int | float]:
    with Image.open(path) as image:
        if image.format != "PNG" or image.mode != "RGBA":
            raise RuntimeError(f"{path.name} nao e PNG RGBA.")
        alpha = np.asarray(image.getchannel("A"), dtype=np.uint8)
        if not np.any(alpha == 0):
            raise RuntimeError(f"{path.name} nao tem pixels transparentes.")
        if not np.any(alpha > 0):
            raise RuntimeError(f"{path.name} nao tem pixels visiveis.")
        return {
            "width": image.width,
            "height": image.height,
            "transparent_pixels": int(np.count_nonzero(alpha == 0)),
            "visible_pixels": int(np.count_nonzero(alpha > 0)),
            "partial_alpha_pixels": int(
                np.count_nonzero((alpha > 0) & (alpha < 255))
            ),
        }


def main() -> int:
    args = parse_args()
    source = args.input.resolve()
    output_dir = args.output_dir.resolve()
    if not source.is_file():
        print(f"ERRO: arquivo de entrada nao existe: {source}", file=sys.stderr)
        return 2

    output_dir.mkdir(parents=True, exist_ok=True)
    pieces_dir = output_dir / "pecas"
    mouths_dir = output_dir / "bocas"
    pieces_dir.mkdir(parents=True, exist_ok=True)
    mouths_dir.mkdir(parents=True, exist_ok=True)

    try:
        rgba = remove_background(source, args.model)
        sheet_path = output_dir / "luka_sheet_sem_fundo.png"
        rgba.save(sheet_path)

        rgba_array = np.asarray(rgba, dtype=np.uint8)
        labels, components = make_components(rgba_array[:, :, 3])
        if not components:
            raise RuntimeError("rembg nao deixou componentes visiveis na planilha.")

        width, height = rgba.size
        margin = max(8, round(min(width, height) * 0.012))

        for index, component in enumerate(
            sorted(components, key=lambda item: (item.box.y, item.box.x)), start=1
        ):
            save_group(
                rgba,
                labels,
                [component],
                pieces_dir / f"peca_{index:03d}.png",
                margin,
            )

        body = find_largest(
            components,
            lambda component: (
                component.center_x <= width * 0.235
                and component.center_y <= height * 0.78
            ),
            "corpo inteiro na coluna esquerda",
        )
        body_box = save_group(
            rgba,
            labels,
            [body],
            output_dir / "corpo_inteiro.png",
            margin,
        )
        remove_body_neighbor_artifacts(
            output_dir / "corpo_inteiro.png",
            body_box,
        )

        heads = extract_heads(rgba, output_dir, margin)
        crops: dict[str, dict[str, int]] = {
            "corpo_inteiro": asdict(body_box),
        }
        for index, head_box in enumerate(heads, start=1):
            name = f"exp_{index:02d}.png"
            crops[name] = asdict(head_box)

        mouths = extract_mouths(source, mouths_dir, margin)
        for index, mouth_box in enumerate(mouths, start=1):
            name = f"boca_{index:02d}.png"
            crops[f"bocas/{name}"] = asdict(mouth_box)

        manifest = {
            "source": (
                source.relative_to(ROOT).as_posix()
                if source.is_relative_to(ROOT)
                else str(source)
            ),
            "source_width": width,
            "source_height": height,
            "model": args.model,
            "alpha_threshold": ALPHA_THRESHOLD,
            "component_count": len(components),
            "piece_count": len(components),
            "head_count": len(heads),
            "mouth_count": len(mouths),
            "crop_margin_px": margin,
            "crops": crops,
        }
        manifest_path = output_dir / "manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        check_paths = [
            sheet_path,
            output_dir / "corpo_inteiro.png",
            *(output_dir / f"exp_{index:02d}.png" for index in range(1, 13)),
            *(mouths_dir / f"boca_{index:02d}.png" for index in range(1, 13)),
        ]
        alpha_report = {
            path.relative_to(output_dir).as_posix(): validate_png(path)
            for path in check_paths
        }
        (output_dir / "alpha_report.json").write_text(
            json.dumps(alpha_report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    except Exception as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1

    print(
        f"OK: {len(components)} pecas, 12 expressoes e 12 bocas extraidas "
        f"para {output_dir}"
    )
    print(f"Relatorio de transparencia: {output_dir / 'alpha_report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
