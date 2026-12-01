import React, { useMemo } from 'react';
import {
  AbsoluteFill,
  Audio,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import timestampsData from '../public/audios/timestamps.json';

interface PalavraTempo {
  palavra: string;
  inicio_ms: number;
  duracao_ms: number;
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

const palavras: PalavraTempo[] = Array.isArray(timestampsData)
  ? timestampsData.filter(isPalavraTempo)
  : [];

const Character: React.FC<{
  frame: number;
  falando: boolean;
  tempoAtualMs: number;
}> = ({ frame, falando, tempoAtualMs }) => {
  const respiracao = Math.sin((tempoAtualMs / 1000) * Math.PI * 1.12) * 7;
  const cicloPiscada = frame % 127;
  const olhoAberto =
    cicloPiscada >= 116 && cicloPiscada <= 119
      ? cicloPiscada === 117 || cicloPiscada === 118
        ? 0.12
        : 0.55
      : 1;

  const bocaAberta = falando
    ? 14 + Math.abs(Math.sin(frame * 1.18)) * 24
    : 7;

  const pulso = falando
    ? 1 + Math.abs(Math.sin(frame * 0.72)) * 0.018
    : 1;

  return (
    <div
      style={{
        position: 'absolute',
        left: '50%',
        top: 430,
        width: 620,
        height: 760,
        translate: '-50% 0',
        scale: pulso,
      }}
    >
      <svg
        width="620"
        height="760"
        viewBox="0 0 620 760"
        style={{ overflow: 'visible' }}
      >
        <defs>
          <linearGradient id="cloak" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#202938" />
            <stop offset="0.55" stopColor="#111722" />
            <stop offset="1" stopColor="#05070C" />
          </linearGradient>
          <linearGradient id="metal" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stopColor="#5A6678" />
            <stop offset="0.5" stopColor="#C9D2DE" />
            <stop offset="1" stopColor="#566174" />
          </linearGradient>
          <radialGradient id="face" cx="50%" cy="38%" r="70%">
            <stop offset="0" stopColor="#B9C1CA" />
            <stop offset="0.72" stopColor="#77818D" />
            <stop offset="1" stopColor="#424B57" />
          </radialGradient>
          <filter id="cyanGlow" x="-40%" y="-40%" width="180%" height="180%">
            <feGaussianBlur stdDeviation="7" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          <filter id="shadow" x="-30%" y="-30%" width="160%" height="160%">
            <feDropShadow dx="0" dy="28" stdDeviation="20" floodColor="#000" floodOpacity="0.72" />
          </filter>
        </defs>

        <ellipse cx="310" cy="690" rx="240" ry="42" fill="#020307" opacity="0.72" />

        <g
          filter="url(#shadow)"
          style={{
            transformBox: 'fill-box',
            transformOrigin: 'center',
            translate: `0 ${respiracao}px`,
          }}
        >
          <path
            d="M68 704 C82 595 155 520 310 520 C465 520 538 595 552 704 Z"
            fill="url(#cloak)"
            stroke="#64748B"
            strokeWidth="5"
          />
          <path
            d="M310 522 L310 704"
            stroke="#334155"
            strokeWidth="4"
            opacity="0.9"
          />
          <path
            d="M104 640 C155 610 212 600 310 600 C408 600 465 610 516 640"
            fill="none"
            stroke="#9CA3AF"
            strokeWidth="3"
            opacity="0.32"
          />

          <path
            d="M310 60 C177 60 112 155 112 310 C112 445 198 540 310 540 C422 540 508 445 508 310 C508 155 443 60 310 60 Z"
            fill="url(#cloak)"
            stroke="#7DD3FC"
            strokeWidth="7"
          />

          <path
            d="M310 118 C220 118 172 202 172 322 C172 430 229 488 310 488 C391 488 448 430 448 322 C448 202 400 118 310 118 Z"
            fill="#080B10"
          />

          <path
            d="M310 158 C241 158 205 221 205 314 C205 400 247 446 310 446 C373 446 415 400 415 314 C415 221 379 158 310 158 Z"
            fill="url(#face)"
            stroke="#D7DEE8"
            strokeWidth="4"
          />

          <path
            d="M228 222 Q310 194 392 222 L376 268 L310 252 L244 268 Z"
            fill="#111827"
            stroke="#64748B"
            strokeWidth="4"
          />

          <g
            filter="url(#cyanGlow)"
            style={{
              transformBox: 'fill-box',
              transformOrigin: 'center',
              scale: `1 ${olhoAberto}`,
            }}
          >
            <path d="M228 256 L286 266 L276 288 L234 278 Z" fill="#67E8F9" />
            <path d="M392 256 L334 266 L344 288 L386 278 Z" fill="#67E8F9" />
          </g>

          <path
            d="M310 270 L288 350 L310 378 L332 350 Z"
            fill="#697586"
            stroke="#CBD5E1"
            strokeWidth="3"
          />

          <g
            style={{
              transformBox: 'fill-box',
              transformOrigin: 'center',
              scale: `1 ${falando ? 1 : 0.34}`,
            }}
          >
            <rect
              x="260"
              y={386 - bocaAberta / 2}
              width="100"
              height={bocaAberta}
              rx={bocaAberta / 2}
              fill="#05070A"
              stroke="#67E8F9"
              strokeWidth="5"
              filter="url(#cyanGlow)"
            />
          </g>

          <path
            d="M310 486 L310 520"
            stroke="#67E8F9"
            strokeWidth="8"
            filter="url(#cyanGlow)"
          />
          <path
            d="M142 460 L98 584 M478 460 L522 584"
            stroke="url(#metal)"
            strokeWidth="12"
            opacity="0.7"
          />
        </g>
      </svg>
    </div>
  );
};

export const MyComposition: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tempoAtualMs = (frame / fps) * 1000;

  const palavraAtiva = useMemo(
    () =>
      palavras.find(
        (item) =>
          tempoAtualMs >= item.inicio_ms &&
          tempoAtualMs <= item.inicio_ms + item.duracao_ms + 70
      ),
    [tempoAtualMs]
  );

  const falando = Boolean(palavraAtiva);

  const entrada = interpolate(frame, [0, 24], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  const progresso =
    palavras.length > 0
      ? interpolate(
          tempoAtualMs,
          [0, palavras[palavras.length - 1].inicio_ms + palavras[palavras.length - 1].duracao_ms],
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
        opacity: entrada,
      }}
    >
      <Audio src={staticFile('audios/narracao.mp3')} volume={1} />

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

      {[0, 1, 2, 3].map((item) => {
        const y = (frame * (0.5 + item * 0.09) + item * 420) % 2100 - 180;
        const x = 110 + item * 250;
        return (
          <div
            key={item}
            style={{
              position: 'absolute',
              left: x,
              top: y,
              width: item % 2 === 0 ? 7 : 4,
              height: item % 2 === 0 ? 7 : 4,
              borderRadius: '50%',
              backgroundColor: item === 1 ? '#A78BFA' : '#67E8F9',
              boxShadow: '0 0 18px currentColor',
              opacity: 0.55,
            }}
          />
        );
      })}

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
            background:
              'linear-gradient(90deg, #67E8F9 0%, #A78BFA 100%)',
            boxShadow: '0 0 14px #67E8F9',
          }}
        />
      </div>

      <Character
        frame={frame}
        falando={falando}
        tempoAtualMs={tempoAtualMs}
      />

      <div
        style={{
          position: 'absolute',
          left: 70,
          right: 70,
          bottom: 215,
          minHeight: 220,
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
              scale: interpolate(
                tempoAtualMs,
                [
                  palavraAtiva.inicio_ms,
                  palavraAtiva.inicio_ms + 100,
                  palavraAtiva.inicio_ms + palavraAtiva.duracao_ms,
                ],
                [0.92, 1, 0.98],
                {
                  extrapolateLeft: 'clamp',
                  extrapolateRight: 'clamp',
                }
              ),
            }}
          >
            {palavraAtiva.palavra}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
