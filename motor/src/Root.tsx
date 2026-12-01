import React from 'react';
import { Composition } from 'remotion';
import { MyComposition } from './Composition';
import timestampsData from '../public/audios/timestamps.json';

interface PalavraTempo {
  inicio_ms: number;
  duracao_ms: number;
}

const palavras = timestampsData as PalavraTempo[];
const fimDaUltimaPalavra = palavras.reduce(
  (maiorFim, palavra) =>
    Math.max(maiorFim, palavra.inicio_ms + palavra.duracao_ms),
  0
);
const duracaoEmFrames = Math.ceil((fimDaUltimaPalavra / 1000 + 1.5) * 30);

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="MyComp"
        component={MyComposition}
        durationInFrames={duracaoEmFrames}
        fps={30}
        width={1080}
        height={1920}
      />
    </>
  );
};
