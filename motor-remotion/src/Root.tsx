import React from 'react';
import { Composition } from 'remotion';
import { MangaComposition } from './Composition';
import escenas from './escenas.json';

const FPS = 30;

const duracionTotalFrames = escenas.reduce(
  (acc, escena) => acc + Math.ceil((escena.duracion_seg + 0.3) * FPS),
  0
);

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="NarracionManga"
      component={MangaComposition}
      durationInFrames={duracionTotalFrames || 150}
      fps={FPS}
      width={1080}
      height={1920}
    />
  );
};