import React from 'react';
import {
  AbsoluteFill,
  Audio,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import timestamps from '../public/audios/timestamps.json';

interface PalavraTempo {
  palavra: string;
  inicio_ms: number;
  duracao_ms: number;
}

export const MyComposition: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const tempoAtualMs = (frame / fps) * 1000;

  const listaPalavras = timestamps as PalavraTempo[];
  const palavraAtiva = listaPalavras.find(
    (item) =>
      tempoAtualMs >= item.inicio_ms &&
      tempoAtualMs <= item.inicio_ms + item.duracao_ms + 80
  );

  const falando = Boolean(palavraAtiva);

  return (
    <AbsoluteFill
      style={{
        background:
          'radial-gradient(circle at 50% 35%, #3a3a3a 0%, #171717 48%, #090909 100%)',
        justifyContent: 'center',
        alignItems: 'center',
        fontFamily: 'sans-serif',
        overflow: 'hidden',
      }}
    >
      <Audio src={staticFile('audios/narracao.mp3')} />

      <div
        style={{
          position: 'absolute',
          top: 100,
          left: 70,
          right: 70,
          textAlign: 'center',
          fontSize: 42,
          fontWeight: 800,
          letterSpacing: 7,
          color: '#B9B9B9',
        }}
      >
        POR QUE TREMEMOS
      </div>

      <div
        style={{
          width: 620,
          height: 620,
          borderRadius: '50%',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          marginBottom: 420,
          background: falando
            ? 'radial-gradient(circle, #FFD700 0%, #8C6A00 20%, #171717 21%, #171717 100%)'
            : 'radial-gradient(circle, #9A9A9A 0%, #3C3C3C 20%, #171717 21%, #171717 100%)',
          boxShadow: '0 30px 80px rgba(0,0,0,.75)',
        }}
      >
        <svg width="520" height="520" viewBox="0 0 200 200">
          <circle cx="100" cy="100" r="82" fill="#F2F2F2" />
          <circle cx="68" cy="78" r="9" fill="#121212" />
          <circle cx="132" cy="78" r="9" fill="#121212" />
          {falando ? (
            <ellipse cx="100" cy="132" rx={frame % 6 < 3 ? 20 : 24} ry="22" fill="#121212" />
          ) : (
            <rect x="78" y="128" width="44" height="7" rx="3.5" fill="#121212" />
          )}
        </svg>
      </div>

      <div
        style={{
          position: 'absolute',
          bottom: 230,
          left: 0,
          right: 0,
          minHeight: 120,
          padding: '0 70px',
          textAlign: 'center',
          fontSize: 82,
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
