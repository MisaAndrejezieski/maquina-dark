import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


RAIZ = Path(__file__).resolve().parent.parent
erros: list[str] = []


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Valida os insumos e o video final.")
    parser.add_argument(
        "--video",
        type=Path,
        default=Path("output/video_final.mp4"),
        help="MP4 a validar (padrao: output/video_final.mp4)",
    )
    return parser.parse_args()


def carregar_json(caminho: Path) -> dict:
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        erros.append(f"Arquivo ausente: {caminho.relative_to(RAIZ)}")
        return {}
    except json.JSONDecodeError as exc:
        erros.append(
            f"JSON invalido em {caminho.relative_to(RAIZ)}: "
            f"{exc.msg} (linha {exc.lineno}, coluna {exc.colno})"
        )
        return {}
    if not isinstance(dados, dict):
        erros.append(f"JSON deve conter um objeto: {caminho.relative_to(RAIZ)}")
        return {}
    return dados


args = parse_args()
estado = carregar_json(RAIZ / "ESTADO.json")
perfil = carregar_json(RAIZ / "agentes" / "perfis" / "perfil.json")

if not estado:
    pass
else:
    for campo in (
        "etapa",
        "perfil",
        "roteiro_aprovado",
        "audio_gerado",
        "video_renderizado",
        "arquivo_final",
    ):
        if campo not in estado:
            erros.append(f"ESTADO.json sem o campo obrigatorio: {campo}")

if not perfil:
    pass
else:
    if not isinstance(perfil.get("tema"), str) or not perfil["tema"].strip():
        erros.append("perfil.json deve conter um tema nao vazio")
    if not isinstance(perfil.get("tom"), str) or not perfil["tom"].strip():
        erros.append("perfil.json deve conter um tom nao vazio")

timestamps_path = RAIZ / "motor" / "public" / "audios" / "timestamps.json"
try:
    timestamps = json.loads(timestamps_path.read_text(encoding="utf-8"))
except FileNotFoundError:
    timestamps = None
    erros.append("Arquivo ausente: motor/public/audios/timestamps.json")
except json.JSONDecodeError as exc:
    timestamps = None
    erros.append(f"timestamps.json invalido: {exc.msg}")

if isinstance(timestamps, list):
    if not timestamps:
        erros.append("timestamps.json nao contem palavras")
    inicio_anterior = -1.0
    for indice, item in enumerate(timestamps):
        if not isinstance(item, dict):
            erros.append(f"Timestamp #{indice} nao e um objeto")
            continue
        if not isinstance(item.get("palavra"), str) or not item["palavra"].strip():
            erros.append(f"Timestamp #{indice} tem palavra invalida")
        inicio = item.get("inicio_ms")
        duracao = item.get("duracao_ms")
        if not isinstance(inicio, (int, float)) or inicio < 0:
            erros.append(f"Timestamp #{indice} tem inicio_ms invalido")
            continue
        if not isinstance(duracao, (int, float)) or duracao <= 0:
            erros.append(f"Timestamp #{indice} tem duracao_ms invalida")
            continue
        if inicio < inicio_anterior:
            erros.append(f"Timestamp #{indice} esta fora de ordem cronologica")
        inicio_anterior = inicio
else:
    erros.append("timestamps.json deve conter uma lista")

mp3_path = RAIZ / "motor" / "public" / "audios" / "narracao.mp3"
if not mp3_path.is_file() or mp3_path.stat().st_size == 0:
    erros.append("Arquivo ausente ou vazio: motor/public/audios/narracao.mp3")

mp4_path = args.video if args.video.is_absolute() else RAIZ / args.video
if not mp4_path.is_file() or mp4_path.stat().st_size == 0:
    erros.append(f"Arquivo ausente ou vazio: {mp4_path}")

manifest_path = RAIZ / "motor" / "public" / "personagem" / "manifest.json"
if manifest_path.is_file():
    manifest = carregar_json(manifest_path)
    if manifest.get("head_count") != 12:
        erros.append("manifest.json nao registra exatamente 12 expressoes")
    if manifest.get("mouth_count") != 12:
        erros.append("manifest.json nao registra exatamente 12 bocas")
    required_assets = [
        RAIZ / "motor" / "public" / "personagem" / "corpo_inteiro.png",
        *(
            RAIZ / "motor" / "public" / "personagem" / f"exp_{index:02d}.png"
            for index in range(1, 13)
        ),
        *(
            RAIZ / "motor" / "public" / "personagem" / "bocas" / f"boca_{index:02d}.png"
            for index in range(1, 13)
        ),
    ]
    for asset in required_assets:
        if not asset.is_file() or asset.stat().st_size == 0:
            erros.append(f"Asset Luka ausente ou vazio: {asset.relative_to(RAIZ)}")

ffprobe = shutil.which("ffprobe")
if ffprobe:
    for caminho in (mp3_path, mp4_path):
        if not caminho.is_file():
            continue
        resultado = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "json",
                str(caminho),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if resultado.returncode != 0:
            erros.append(f"ffprobe nao conseguiu ler: {caminho.relative_to(RAIZ)}")

    resultado = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,r_frame_rate",
            "-of",
            "json",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if mp4_path.is_file() and resultado.returncode == 0:
        try:
            stream = json.loads(resultado.stdout)["streams"][0]
        except (json.JSONDecodeError, KeyError, IndexError):
            erros.append("Nao foi possivel interpretar os metadados do video")
        else:
            if stream.get("codec_name") != "h264":
                erros.append("O video final nao usa codec H264")
            if stream.get("width") != 1080 or stream.get("height") != 1920:
                erros.append("O video final nao esta em formato vertical 1080x1920")
            if stream.get("r_frame_rate") != "30/1":
                erros.append("O video final nao esta em 30 fps")

    resultado_audio = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_name,codec_type",
            "-of",
            "json",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if mp4_path.is_file() and resultado_audio.returncode == 0:
        try:
            stream = json.loads(resultado_audio.stdout)["streams"][0]
        except (json.JSONDecodeError, KeyError, IndexError):
            erros.append("O video final nao possui pista de audio")
        else:
            if stream.get("codec_type") != "audio":
                erros.append("A primeira pista de audio nao foi encontrada")
            if stream.get("codec_name") not in ("aac", "mp3"):
                erros.append("A pista de audio do video final usa um codec inesperado")

if erros:
    print("VALIDACAO FALHOU")
    for erro in erros:
        print(f"- {erro}")
    sys.exit(1)

print("VALIDACAO OK")
