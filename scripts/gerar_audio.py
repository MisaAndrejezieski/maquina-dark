import argparse
import asyncio
import json
import os
from pathlib import Path

import edge_tts


async def gerar(texto: str, voz: str = "pt-BR-AntonioNeural") -> None:
    raiz = Path(__file__).resolve().parent.parent
    pasta_audio = raiz / "motor" / "public" / "audios"
    pasta_audio.mkdir(parents=True, exist_ok=True)
    output_mp3 = pasta_audio / "narracao.mp3"
    output_json = pasta_audio / "timestamps.json"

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
    parser.add_argument("--voz", default="pt-BR-AntonioNeural", help="Voz neural da Microsoft")
    args = parser.parse_args()
    texto_limpo = args.texto.strip()
    if not texto_limpo:
        parser.error("O texto da narracao nao pode estar vazio.")
    asyncio.run(gerar(texto_limpo, args.voz))
