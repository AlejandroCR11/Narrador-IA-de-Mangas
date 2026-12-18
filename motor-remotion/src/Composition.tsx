import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
  Series,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import escenas from './escenas.json';
import configVideo from './config_video.json';

interface EscenaData {
  imagen: string;
  texto: string;
  audio_voz: string;
  duracion_seg: number;
  camara: string;
  sfx: string;
}

const Escena: React.FC<{ data: EscenaData; duracionFrames: number }> = ({
  data,
  duracionFrames,
}) => {
  const frame = useCurrentFrame();

  // Movimientos de cámara
  let scale = 1;
  let translateX = 0;
  let translateY = 0;

  switch (data.camara) {
    case 'zoom_in_lento':
      scale = interpolate(frame, [0, duracionFrames], [1.0, 1.15]);
      break;
    case 'zoom_out':
      scale = interpolate(frame, [0, duracionFrames], [1.15, 1.0]);
      break;
    case 'pan_izq_der':
      scale = 1.15;
      translateX = interpolate(frame, [0, duracionFrames], [-40, 40]);
      break;
    case 'pan_arriba_abajo':
      scale = 1.15;
      translateY = interpolate(frame, [0, duracionFrames], [-60, 60]);
      break;
    case 'shake':
      scale = 1.1;
      if (frame < 15) {
        translateX = Math.sin(frame * 1.8) * 14;
      }
      break;
  }

  // Divide el texto en bloques de 4 palabras para que no se amontone
  const palabras = data.texto.split(' ');
  const bloques: string[] = [];
  for (let i = 0; i < palabras.length; i += 4) {
    bloques.push(palabras.slice(i, i + 4).join(' '));
  }

  const framesPorBloque = duracionFrames / bloques.length;
  const indiceActual = Math.min(
    Math.floor(frame / framesPorBloque),
    bloques.length - 1
  );
  const textoActual = bloques[indiceActual] || '';

  return (
    <AbsoluteFill style={{ backgroundColor: '#000', overflow: 'hidden' }}>
      {/* Fondo desenfocado para 9:16 */}
      <Img
        src={staticFile(data.imagen)}
        style={{
          position: 'absolute',
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          filter: 'blur(24px) brightness(0.35)',
          transform: 'scale(1.15)',
        }}
      />

      {/* Página del manga */}
      <AbsoluteFill
        style={{
          justifyContent: 'center',
          alignItems: 'center',
          transform: `scale(${scale}) translate(${translateX}px, ${translateY}px)`,
        }}
      >
        <Img
          src={staticFile(data.imagen)}
          style={{
            width: '96%',
            height: '82%',
            objectFit: 'contain',
            boxShadow: '0 20px 50px rgba(0,0,0,0.85)',
          }}
        />
      </AbsoluteFill>

      {/* Voz de narración */}
      <Audio src={staticFile(data.audio_voz)} />

      {/* SFX dinámico elegido por Gemini */}
      {configVideo.usar_sfx && data.sfx && data.sfx !== 'ninguno' && (
        <Audio
          src={staticFile(`sfx/${data.sfx}`)}
          volume={configVideo.volumen_sfx}
        />
      )}

      {/* Subtítulo limpio en zona segura de TikTok */}
      <div
        style={{
          position: 'absolute',
          bottom: 320,
          left: 50,
          right: 110,
          display: 'flex',
          justifyContent: 'center',
        }}
      >
        <div
          style={{
            backgroundColor: 'rgba(0, 0, 0, 0.82)',
            padding: '16px 28px',
            borderRadius: 16,
            color: '#FFE600',
            fontSize: 44,
            fontWeight: 900,
            fontFamily: 'sans-serif',
            lineHeight: 1.25,
            textAlign: 'center',
            textShadow: '3px 3px 0px #000',
            maxWidth: '100%',
          }}
        >
          {textoActual}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const MangaComposition: React.FC = () => {
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill>
      {/* Música de fondo en bucle */}
      {configVideo.usar_musica && configVideo.musica && (
        <Audio
          src={staticFile(configVideo.musica)}
          volume={configVideo.volumen_musica}
          loop
        />
      )}

      <Series>
        {(escenas as EscenaData[]).map((escena, index) => {
          const duracionFrames = Math.ceil((escena.duracion_seg + 0.2) * fps);
          return (
            <Series.Sequence key={index} durationInFrames={duracionFrames}>
              <Escena data={escena} duracionFrames={duracionFrames} />
            </Series.Sequence>
          );
        })}
      </Series>
    </AbsoluteFill>
  );
};