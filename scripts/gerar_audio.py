import argparse
import asyncio
import base64
import json
import os
import re
import shutil
import statistics
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import edge_tts


def gerar_com_sapi(texto: str, voz: str, pasta_audio: Path) -> int:
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    ffmpeg = shutil.which("ffmpeg")
    if powershell is None:
        raise RuntimeError("PowerShell não foi encontrado; a voz local requer Windows.")
    if ffmpeg is None:
        raise RuntimeError("ffmpeg não foi encontrado para converter a narração local em MP3.")

    eventos_powershell = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$texto = [System.Text.Encoding]::UTF8.GetString(
    [System.Convert]::FromBase64String($env:LUKA_TTS_TEXT_B64)
)
$sintetizador = New-Object System.Speech.Synthesis.SpeechSynthesizer
$eventos = New-Object 'System.Collections.Generic.List[object]'
$handler = [System.EventHandler[System.Speech.Synthesis.SpeakProgressEventArgs]]{
    param($sender, $evento)
    $eventos.Add([pscustomobject]@{
        posicao = $evento.CharacterPosition
        duracao = $evento.CharacterCount
        inicio_ms = $evento.AudioPosition.TotalMilliseconds
    })
}
try {
    $sintetizador.SelectVoice($env:LUKA_TTS_VOICE)
    $sintetizador.add_SpeakProgress($handler)
    $sintetizador.SetOutputToWaveFile($env:LUKA_TTS_WAV)
    $sintetizador.Speak($texto)
    $sintetizador.SetOutputToNull()
    $eventos | ConvertTo-Json -Compress |
        Set-Content -LiteralPath $env:LUKA_TTS_EVENTS -Encoding UTF8
}
finally {
    $sintetizador.SetOutputToNull()
    $sintetizador.remove_SpeakProgress($handler)
    $sintetizador.Dispose()
}
"""

    with tempfile.TemporaryDirectory(prefix="luka-tts-", dir=pasta_audio) as diretorio_temp:
        pasta_temp = Path(diretorio_temp)
        wav_temp = pasta_temp / "narracao.wav"
        eventos_temp = pasta_temp / "eventos.json"
        ambiente = os.environ.copy()
        ambiente.update(
            {
                "LUKA_TTS_TEXT_B64": base64.b64encode(texto.encode("utf-8")).decode("ascii"),
                "LUKA_TTS_VOICE": voz,
                "LUKA_TTS_WAV": str(wav_temp),
                "LUKA_TTS_EVENTS": str(eventos_temp),
            }
        )
        subprocess.run(
            [
                powershell,
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                eventos_powershell,
            ],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=ambiente,
        )

        if not wav_temp.is_file() or wav_temp.stat().st_size == 0:
            raise RuntimeError("A voz local não gerou um arquivo WAV válido.")
        if not eventos_temp.is_file():
            raise RuntimeError("A voz local não retornou eventos de sincronização.")

        eventos: Any = json.loads(eventos_temp.read_text(encoding="utf-8-sig"))
        if isinstance(eventos, dict):
            eventos = [eventos]
        if not isinstance(eventos, list) or not eventos:
            raise RuntimeError("A voz local não retornou limites de palavras.")

        with wave.open(str(wav_temp), "rb") as wav:
            duracao_total_ms = wav.getnframes() * 1000 / wav.getframerate()

        trechos = list(re.finditer(r"\S+", texto))
        palavras: list[dict[str, str | float]] = []
        palavras_vistas: set[int] = set()
        for evento in eventos:
            if not isinstance(evento, dict):
                continue
            posicao = evento.get("posicao")
            inicio_ms = evento.get("inicio_ms")
            if not isinstance(posicao, int) or not isinstance(inicio_ms, (int, float)):
                continue
            trecho = next(
                (item for item in trechos if item.start() <= posicao < item.end()),
                None,
            )
            if trecho is None or trecho.start() in palavras_vistas:
                continue
            palavra = trecho.group().strip(".,!?;:…'\"“”‘’()[]{}")
            if not palavra:
                continue
            palavras_vistas.add(trecho.start())
            palavras.append(
                {
                    "palavra": palavra,
                    "inicio_ms": float(inicio_ms),
                    "duracao_ms": 0.0,
                }
            )

        palavras.sort(key=lambda item: float(item["inicio_ms"]))
        if not palavras:
            raise RuntimeError("Não foi possível associar os eventos de voz às palavras.")

        intervalos_ms = [
            float(palavras[indice + 1]["inicio_ms"])
            - float(palavras[indice]["inicio_ms"])
            for indice in range(len(palavras) - 1)
        ]
        duracao_final_estimada = (
            statistics.median(intervalos_ms) if intervalos_ms else 150.0
        )
        ultimo_inicio_ms = float(palavras[-1]["inicio_ms"])
        fator_tempo = (
            duracao_total_ms - duracao_final_estimada
        ) / ultimo_inicio_ms if ultimo_inicio_ms > 0 else 0
        if fator_tempo <= 0:
            raise RuntimeError("Os timestamps da voz local excedem a duração do áudio.")

        for palavra in palavras:
            palavra["inicio_ms"] = float(palavra["inicio_ms"]) * fator_tempo

        for indice, palavra in enumerate(palavras):
            inicio_ms = float(palavra["inicio_ms"])
            proximo_inicio = (
                float(palavras[indice + 1]["inicio_ms"])
                if indice + 1 < len(palavras)
                else duracao_total_ms
            )
            palavra["duracao_ms"] = max(0.0, proximo_inicio - inicio_ms)

        output_mp3 = pasta_audio / "narracao.mp3"
        output_json = pasta_audio / "timestamps.json"
        mp3_temp = pasta_temp / "narracao.mp3"
        json_temp = pasta_temp / "timestamps.json"
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(wav_temp),
                "-codec:a",
                "libmp3lame",
                "-q:a",
                "3",
                str(mp3_temp),
            ],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        json_temp.write_text(
            json.dumps(palavras, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(mp3_temp, output_mp3)
        os.replace(json_temp, output_json)
        return len(palavras)


async def gerar(
    texto: str,
    voz: str = "pt-BR-AntonioNeural",
    motor: str = "edge",
) -> None:
    raiz = Path(__file__).resolve().parent.parent
    pasta_audio = raiz / "motor" / "public" / "audios"
    pasta_audio.mkdir(parents=True, exist_ok=True)
    output_mp3 = pasta_audio / "narracao.mp3"
    output_json = pasta_audio / "timestamps.json"

    if motor == "sapi":
        quantidade = await asyncio.to_thread(gerar_com_sapi, texto, voz, pasta_audio)
        print(
            f"Sucesso! Audio salvo em {output_mp3.relative_to(raiz)} "
            f"com {quantidade} palavras via voz local."
        )
        return

    communicate = edge_tts.Communicate(texto, voz, boundary="WordBoundary")
    palavras = []

    mp3_temp = output_mp3.with_suffix(".mp3.tmp")
    json_temp = output_json.with_suffix(".json.tmp")

    with mp3_temp.open("wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                palavras.append({
                    "palavra": chunk["text"],
                    "inicio_ms": chunk["offset"] / 10000,
                    "duracao_ms": chunk["duration"] / 10000
                })

    with json_temp.open("w", encoding="utf-8") as f:
        json.dump(palavras, f, ensure_ascii=False, indent=2)

    os.replace(mp3_temp, output_mp3)
    os.replace(json_temp, output_json)

    print(f"Sucesso! Audio salvo em {output_mp3.relative_to(raiz)} com {len(palavras)} palavras.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera narracao e timestamps para o projeto.")
    parser.add_argument("texto", help="Texto completo da narracao")
    parser.add_argument(
        "--motor",
        choices=("edge", "sapi"),
        default="edge",
        help="Motor de voz: Edge TTS online ou SAPI local do Windows",
    )
    parser.add_argument("--voz", help="Nome da voz do motor selecionado")
    args = parser.parse_args()
    texto_limpo = args.texto.strip()
    if not texto_limpo:
        parser.error("O texto da narracao nao pode estar vazio.")
    voz = args.voz or (
        "Microsoft Maria Desktop" if args.motor == "sapi" else "pt-BR-AntonioNeural"
    )
    asyncio.run(gerar(texto_limpo, voz, args.motor))
