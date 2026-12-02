import React, { useMemo } from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import timestampsData from '../public/audios/timestamps.json';
import characterManifest from '../public/personagem/manifest.json';

interface PalavraTempo {
  palavra: string;
  inicio_ms: number;
  duracao_ms: number;
}

interface CropMetadata {
  x: number;
  y: number;
  width: number;
  height: number;
}

interface CharacterManifest {
  crops: Record<string, CropMetadata>;
}

const isPalavraTempo = (item: unknown): item is PalavraTempo => {
  if (!item || typeof item !== 'object') {
    return false;
  }

  const candidate = item as Record<string, unknown>;
  return (
    typeof candidate.palavra === 'string' &&
    typeof candidate.inicio_ms === 'number' &&
    typeof candidate.duracao_ms === 'number'
  );
};

const palavras = Array.isArray(timestampsData)
  ? timestampsData.filter(isPalavraTempo)
  : [];
const manifest = characterManifest as CharacterManifest;
const bodyCrop = manifest.crops.corpo_inteiro;
const bodyDisplayHeight = 1240;
const bodyScale = bodyDisplayHeight / bodyCrop.height;
const bodyDisplayWidth = bodyCrop.width * bodyScale;
const bodyLeft = (1080 - bodyDisplayWidth) / 2;
const bodyTop = 235;

export const MyComposition: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const tempoAtualMs = (frame / fps) * 1000;

  const indicePalavraAtiva = useMemo(
    () =>
      palavras.findIndex(
        (item) =>
          tempoAtualMs >= item.inicio_ms &&
          tempoAtualMs <= item.inicio_ms + item.duracao_ms + 70
      ),
    [tempoAtualMs]
  );
  const palavraAtiva =
    indicePalavraAtiva >= 0 ? palavras[indicePalavraAtiva] : undefined;

  const tempoPalavraInicio = palavraAtiva
    ? Math.floor((palavraAtiva.inicio_ms / 1000) * fps)
    : 0;
  const impactoFala = palavraAtiva
    ? spring({
        frame: Math.max(0, frame - tempoPalavraInicio),
        fps,
        config: { damping: 14, stiffness: 190, mass: 0.6 },
      })
    : 0;
  const escalaX = 1 + impactoFala * 0.012;
  const respiracao = Math.sin((frame / fps) * Math.PI * 0.4) * 0.004;
  const escalaY = 1 + respiracao - impactoFala * 0.012;
  const zoomCamera = interpolate(
    frame,
    [0, Math.max(1, durationInFrames - 1)],
    [1, 1.045],
    {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    }
  );
  const progresso = palavras.length
    ? interpolate(
        tempoAtualMs,
        [
          0,
          palavras[palavras.length - 1].inicio_ms +
            palavras[palavras.length - 1].duracao_ms,
        ],
        [0, 100],
        {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        }
      )
    : 0;

  return (
    <AbsoluteFill
      style={{
        background:
          'radial-gradient(circle at 50% 35%, #263247 0%, #111827 38%, #070912 72%, #02030A 100%)',
        fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, sans-serif',
        overflow: 'hidden',
      }}
    >
      <Audio src={staticFile('audios/narracao.mp3')} volume={2.2} />

      <AbsoluteFill
        style={{
          scale: zoomCamera,
          transformOrigin: '50% 50%',
        }}
      >
        <div
          style={{
            position: 'absolute',
            inset: 0,
            backgroundImage:
              'linear-gradient(rgba(103,232,249,.045) 1px, transparent 1px), linear-gradient(90deg, rgba(103,232,249,.045) 1px, transparent 1px)',
            backgroundSize: '72px 72px',
            maskImage: 'linear-gradient(to bottom, black 0%, transparent 74%)',
          }}
        />

        {[0, 1, 2, 3].map((item) => (
          <div
            key={item}
            style={{
              position: 'absolute',
              left: 110 + item * 250,
              top: (frame * (0.5 + item * 0.09) + item * 420) % 2100 - 180,
              width: item % 2 === 0 ? 7 : 4,
              height: item % 2 === 0 ? 7 : 4,
              borderRadius: '50%',
              backgroundColor: item === 1 ? '#A78BFA' : '#67E8F9',
              boxShadow: '0 0 18px currentColor',
              opacity: 0.55,
            }}
          />
        ))}

        <div
          style={{
            position: 'absolute',
            top: 82,
            left: 80,
            right: 80,
            textAlign: 'center',
            color: '#F8FAFC',
            fontSize: 38,
            fontWeight: 900,
            letterSpacing: 10,
          }}
        >
          MÁQUINA SOMBRIA
        </div>

        <div
          style={{
            position: 'absolute',
            top: 165,
            left: 110,
            right: 110,
            height: 5,
            borderRadius: 999,
            backgroundColor: 'rgba(255,255,255,.12)',
            overflow: 'hidden',
          }}
        >
          <div
            style={{
              height: '100%',
              width: `${progresso}%`,
              background: 'linear-gradient(90deg, #67E8F9 0%, #A78BFA 100%)',
              boxShadow: '0 0 14px #67E8F9',
            }}
          />
        </div>

        <div
          style={{
            position: 'absolute',
            left: bodyLeft,
            top: bodyTop,
            width: bodyDisplayWidth,
            height: bodyDisplayHeight,
          }}
        >
          <Img
            src={staticFile('personagem/corpo_inteiro.png')}
            style={{
              position: 'absolute',
              inset: 0,
              width: '100%',
              height: '100%',
              objectFit: 'contain',
              scale: `${escalaX} ${escalaY}`,
              transformOrigin: '50% 100%',
            }}
          />
        </div>

        <div
          style={{
            position: 'absolute',
            left: 70,
            right: 70,
            bottom: 155,
            minHeight: 190,
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            textAlign: 'center',
          }}
        >
          {palavraAtiva && (
            <div
              style={{
                maxWidth: 930,
                color: '#FFFFFF',
                fontSize: 82,
                lineHeight: 1,
                fontWeight: 950,
                letterSpacing: 1,
                textTransform: 'uppercase',
                textShadow:
                  '0 5px 0 #111827, 0 12px 28px rgba(0,0,0,.95)',
              }}
            >
              {palavraAtiva.palavra}
            </div>
          )}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
