import React from 'react';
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
import standupManifest from '../public/personagem/standup/manifest.json';

interface PalavraTempo {
  palavra: string;
  inicio_ms: number;
  duracao_ms: number;
}

type Expressao =
  | 'normal'
  | 'empolgada'
  | 'animada'
  | 'piscando'
  | 'comLingua'
  | 'desconfiada'
  | 'chocada'
  | 'rindoMuito';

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

const normalizarPalavra = (palavra: string) =>
  palavra
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]/g, '');

const indiceDaPalavra = (palavra: string) => {
  const indice = palavras.findIndex(
    (item) => normalizarPalavra(item.palavra) === normalizarPalavra(palavra)
  );
  return indice < 0 ? palavras.length : indice;
};

const marcadores = {
  professora: indiceDaPalavra('professora'),
  amanha: indiceDaPalavra('amanhã'),
  bem: indiceDaPalavra('bem'),
  coxinha: indiceDaPalavra('coxinha'),
  coca: indiceDaPalavra('Coca'),
  falando: indiceDaPalavra('Falando'),
  vi: indiceDaPalavra('vi'),
  comprei: indiceDaPalavra('Comprei'),
  ja: indiceDaPalavra('Já'),
};

const expressaoNoIndice = (indice: number): Expressao => {
  if (indice < 0) {
    return 'normal';
  }
  if (indice < marcadores.professora) {
    return 'empolgada';
  }
  if (indice < marcadores.amanha) {
    return 'animada';
  }
  if (indice < marcadores.bem) {
    return 'piscando';
  }
  if (indice < marcadores.coxinha) {
    return 'animada';
  }
  if (indice < marcadores.coca) {
    return 'comLingua';
  }
  if (indice < marcadores.falando) {
    return 'normal';
  }
  if (indice < marcadores.vi) {
    return 'normal';
  }
  if (indice < marcadores.comprei) {
    return 'desconfiada';
  }
  if (indice < marcadores.ja) {
    return 'chocada';
  }
  return 'rindoMuito';
};

const rotuloExpressao = {
  normal: 'Normal',
  empolgada: 'Empolgada',
  animada: 'Animada',
  piscando: 'Piscando',
  comLingua: 'Com Língua',
  desconfiada: 'Desconfiada',
  chocada: 'Chocada',
  rindoMuito: 'Rindo Muito',
} as const satisfies Record<Expressao, keyof typeof standupManifest.expressions>;

const alturaCorpo = 1200;
const escalaCorpo = alturaCorpo / standupManifest.body_size.height;
const larguraCorpo = standupManifest.body_size.width * escalaCorpo;
const esquerdaCorpo = (1080 - larguraCorpo) / 2;
const topoCorpo = 250;
const faceCentroX = 270 * escalaCorpo;
const faceCentroY = 235 * escalaCorpo;
const larguraCabeca = 350 * escalaCorpo;
const alturaCabeca = larguraCabeca;
const esquerdaCabeca = faceCentroX - larguraCabeca * 0.49;
const topoCabeca = faceCentroY - alturaCabeca * 0.6;

export const MyComposition: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const tempoAtualMs = (frame / fps) * 1000;

  const indicePalavraAtiva = palavras.findIndex(
    (item) =>
      tempoAtualMs >= item.inicio_ms &&
      tempoAtualMs <= item.inicio_ms + item.duracao_ms + 70
  );
  const palavraAtiva =
    indicePalavraAtiva >= 0 ? palavras[indicePalavraAtiva] : undefined;
  const expressaoAtiva = expressaoNoIndice(indicePalavraAtiva);
  const arquivoExpressao =
    standupManifest.expressions[rotuloExpressao[expressaoAtiva]];

  const inicioPalavraFrame = palavraAtiva
    ? Math.floor((palavraAtiva.inicio_ms / 1000) * fps)
    : frame;
  const impactoFala = palavraAtiva
    ? spring({
        frame: Math.max(0, frame - inicioPalavraFrame),
        fps,
        config: { damping: 14, stiffness: 190, mass: 0.6 },
      })
    : 0;
  const respiracao = Math.sin((frame / fps) * Math.PI * 0.55) * 0.003;
  const salto = Math.sin((frame / fps) * Math.PI * 1.2) * 3;
  const escalaX = 1 + impactoFala * 0.012;
  const escalaY = 1 + respiracao - impactoFala * 0.012;
  const zoomCamera = interpolate(
    frame,
    [0, Math.max(1, durationInFrames - 1)],
    [1, 1.035],
    {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    }
  );
  const fimDaNarracao = palavras.length
    ? palavras[palavras.length - 1].inicio_ms +
      palavras[palavras.length - 1].duracao_ms
    : 0;
  const progresso = fimDaNarracao
    ? interpolate(tempoAtualMs, [0, fimDaNarracao], [0, 100], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      })
    : 0;

  return (
    <AbsoluteFill
      style={{
        overflow: 'hidden',
        background:
          'radial-gradient(ellipse at 50% 30%, #714222 0%, #3b2418 47%, #120c09 100%)',
        color: '#FFF8EA',
        fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, sans-serif',
      }}
    >
      <Audio src={staticFile('audios/narracao.mp3')} volume={1.3} />

      <AbsoluteFill
        style={{
          transform: `scale(${zoomCamera})`,
          transformOrigin: '50% 50%',
        }}
      >
        <div
          style={{
            position: 'absolute',
            inset: 0,
            opacity: 0.4,
            backgroundImage:
              'repeating-linear-gradient(90deg, rgba(20,10,5,.25) 0px, rgba(20,10,5,.25) 3px, transparent 3px, transparent 112px)',
          }}
        />
        <div
          style={{
            position: 'absolute',
            top: 105,
            left: 210,
            width: 660,
            height: 1180,
            borderRadius: '340px 340px 0 0',
            background:
              'radial-gradient(ellipse at 50% 15%, rgba(255,211,137,.38), rgba(251,170,77,.12) 48%, transparent 76%)',
            filter: 'blur(10px)',
          }}
        />
        <div
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            top: 1420,
            height: 500,
            background:
              'repeating-linear-gradient(0deg, #28170f 0px, #28170f 62px, #4a2d1b 63px, #4a2d1b 67px)',
            boxShadow: '0 -14px 35px rgba(0,0,0,.42)',
          }}
        />

        <div
          style={{
            position: 'absolute',
            top: 78,
            left: 80,
            right: 80,
            textAlign: 'center',
          }}
        >
          <div
            style={{
              color: '#FFD68A',
              fontSize: 24,
              fontWeight: 800,
              letterSpacing: 8,
              textTransform: 'uppercase',
            }}
          >
            Luka no boteco
          </div>
          <div
            style={{
              marginTop: 10,
              color: '#FFF8EA',
              fontSize: 56,
              fontWeight: 950,
              letterSpacing: 2,
              textShadow: '0 4px 20px rgba(0,0,0,.5)',
            }}
          >
            PROJETO VERÃO
          </div>
        </div>

        <div
          style={{
            position: 'absolute',
            top: 196,
            left: 150,
            right: 150,
            height: 6,
            borderRadius: 999,
            backgroundColor: 'rgba(255,248,234,.18)',
            overflow: 'hidden',
          }}
        >
          <div
            style={{
              height: '100%',
              width: `${progresso}%`,
              background: 'linear-gradient(90deg, #F6A45B, #FFE2A8)',
            }}
          />
        </div>

        <div
          style={{
            position: 'absolute',
            left: 850,
            top: 955,
            width: 34,
            height: 475,
            borderRadius: 18,
            background: 'linear-gradient(90deg, #493B32, #D0B99F 48%, #514239)',
            boxShadow: '0 0 22px rgba(255,211,137,.15)',
          }}
        />
        <div
          style={{
            position: 'absolute',
            left: 813,
            top: 866,
            width: 108,
            height: 134,
            borderRadius: 48,
            border: '5px solid #D0B99F',
            background:
              'repeating-linear-gradient(0deg, #332820 0px, #332820 8px, #A38B73 9px, #A38B73 11px)',
            boxShadow: '0 8px 18px rgba(0,0,0,.45)',
          }}
        />
        <div
          style={{
            position: 'absolute',
            left: 778,
            top: 1418,
            width: 180,
            height: 14,
            borderRadius: 999,
            background: 'linear-gradient(90deg, #44362d, #d0b99f, #44362d)',
          }}
        />

        <div
          style={{
            position: 'absolute',
            left: esquerdaCorpo,
            top: topoCorpo,
            width: larguraCorpo,
            height: alturaCorpo,
            transform: `translateY(${salto}px) scale(${escalaX}, ${escalaY})`,
            transformOrigin: '50% 100%',
          }}
        >
          <Img
            src={staticFile(`personagem/standup/${standupManifest.body}`)}
            style={{
              position: 'absolute',
              inset: 0,
              width: '100%',
              height: '100%',
              objectFit: 'contain',
            }}
          />
          <Img
            src={staticFile(`personagem/standup/${arquivoExpressao}`)}
            style={{
              position: 'absolute',
              left: esquerdaCabeca,
              top: topoCabeca,
              width: larguraCabeca,
              height: alturaCabeca,
              objectFit: 'contain',
              filter: 'drop-shadow(0 5px 5px rgba(25,11,5,.18))',
            }}
          />
        </div>

        <div
          style={{
            position: 'absolute',
            left: 92,
            right: 92,
            bottom: 116,
            height: 190,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            border: '2px solid rgba(255,214,138,.45)',
            borderRadius: 28,
            background:
              'linear-gradient(135deg, rgba(29,17,12,.94), rgba(62,34,21,.94))',
            boxShadow: '0 14px 38px rgba(0,0,0,.42)',
          }}
        >
          {palavraAtiva && (
            <div
              style={{
                maxWidth: 850,
                padding: '0 28px',
                color: '#FFF8EA',
                fontSize: 82,
                lineHeight: 1,
                fontWeight: 950,
                letterSpacing: 1,
                textAlign: 'center',
                textTransform: 'uppercase',
                textShadow: '0 4px 0 #2C1A10, 0 9px 24px rgba(0,0,0,.7)',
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
