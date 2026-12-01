import React, { useMemo } from 'react';
import {
  AbsoluteFill,
  Audio,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import timestampsData from '../public/audios/timestamps.json';
import narracaoAudio from '../public/audios/narracao.mp3';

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

const listaPalavras = Array.isArray(timestampsData)
  ? timestampsData.filter(isPalavraTempo)
  : [];

export const MyComposition: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tempoAtualMs = (frame / fps) * 1000;

  const palavraAtiva = useMemo(() => {
    return listaPalavras.find(
      (item) =>
        tempoAtualMs >= item.inicio_ms &&
        tempoAtualMs <= item.inicio_ms + item.duracao_ms + 80
    );
  }, [tempoAtualMs]);

  const falando = Boolean(palavraAtiva);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#121212',
        justifyContent: 'center',
        alignItems: 'center',
        fontFamily: 'system-ui, -apple-system, sans-serif',
      }}
    >
      <Audio src={narracaoAudio} />

      <svg
        width="320"
        height="320"
        viewBox="0 0 200 200"
        style={{ marginBottom: 80 }}
      >
        <circle cx="100" cy="100" r="85" fill="#F5F5F5" />
        <circle cx="70" cy="80" r="10" fill="#121212" />
        <circle cx="130" cy="80" r="10" fill="#121212" />
        {falando ? (
          <ellipse cx="100" cy="130" rx="22" ry="18" fill="#121212" />
        ) : (
          <rect x="78" y="128" width="44" height="6" rx="3" fill="#121212" />
        )}
      </svg>

      <div
        style={{
          minHeight: 120,
          padding: '0 60px',
          textAlign: 'center',
          fontSize: 76,
          fontWeight: 900,
          color: '#FFD700',
          textTransform: 'uppercase',
          textShadow: '0 6px 20px rgba(0,0,0,0.9)',
        }}
      >
        {palavraAtiva ? palavraAtiva.palavra : ''}
      </div>
    </AbsoluteFill>
  );
};
