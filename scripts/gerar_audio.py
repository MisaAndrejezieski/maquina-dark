import asyncio
import json
import os
import sys

import edge_tts


async def gerar(texto: str, voz: str = "pt-BR-AntonioNeural"):
    os.makedirs("motor/public/audios", exist_ok=True)
    output_mp3 = "motor/public/audios/narracao.mp3"
    output_json = "motor/public/audios/timestamps.json"

    communicate = edge_tts.Communicate(texto, voz, boundary="WordBoundary")
    palavras = []

    with open(output_mp3, "wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                palavras.append({
                    "palavra": chunk["text"],
                    "inicio_ms": chunk["offset"] / 10000,
                    "duracao_ms": chunk["duration"] / 10000
                })

    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(palavras, f, ensure_ascii=False, indent=2)

    print(f"Sucesso! Audio salvo em {output_mp3} com {len(palavras)} palavras.")

if __name__ == "__main__":
    texto_teste = str(sys.argv.pop(1)) if len(sys.argv) > 1 else "E ai, bora testar a maquina sem gastar um centavo com API."
    asyncio.run(gerar(texto_teste))
