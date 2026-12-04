# The Weight of Air

A seated player is barely taller than the mouths of the front pipes. Above the bench, five towers fill a pointed stone arch. A four-note call rises from D to A, leans down to G, then touches E just before the bar turns. Listen for the same rhythm high in the central tower after the midpoint.

Open **the-weight-of-air.rwl** in Lab Player. The piece lasts 57.6 seconds. Each sounding voice lights a pipe in the elevation. The strip below follows the upper manual through four bars at a time. A timeline tick takes you to the four voices of that measure in the source viewer. For the complete written score, open [the three-staff MusicXML](the-weight-of-air.musicxml) in a notation editor.

## Listen through the room

| Measures | Passage | Listen for |
| --- | --- | --- |
| 1–4 | Timber | A stopped-flute melody above a low pedal. The inner voice waits until the second measure to enter. |
| 5–8 | Tin | The call starts on A. A principal at the octave brightens the upper manual as the lower voices begin to move. |
| 9–12 | The full height | The opening returns an octave higher. A reed and a two-foot rank reinforce the crest. |
| 13–16 | Stone | The upper ranks fall away. The hands and feet release the final D-minor chord together, leaving two beats for the room. |

## Open the score

In [score.py](score.py), read each row from left to right as upper voice, two inner voices and pedal. A token such as `G4:1.5` holds G above middle C for a dotted quarter. The pulse is one quarter every 0.9 seconds. The bars describe when keys move. The stops determine what those keys sound like.

[wind.py](wind.py) builds each rank with **additive synthesis**. Try changing the third partial of the flute, then replay the first four bars. Each pipe has a short speaking delay and a slight tuning offset. The stereo room uses **convolution** to add early reflections and a diffuse tail to the dry organ. All sounds are synthesized from the score.

[facade.py](facade.py) places longer pipes near the crown of each tower. The outer towers share the pedal voice. The central tower follows the melody, and the two inner towers follow the lower manual. Pipe heights and stonework form an imagined elevation. The diagram shows the pitches being played even when several stops speak for one key.

## Regenerate

Use Python 3.11 or newer with NumPy 2.3.5 and Pillow 13.0.0. NumPy mixes the audio and packs the Braille cells. Pillow draws the elevation and score strip. From the repository root, run:

```sh
python the-weight-of-air/pack.py
python -I player/build_package.py --check
```

The generator runs offline, reads the local source and repository license, and writes `the-weight-of-air.rwl` and `the-weight-of-air.musicxml` beside the script. A fixed seed gives the room reflections and pipe attacks a repeatable sound. The composition, synthesizer and elevation are original and use the repository’s [MIT license](../LICENSE).

Made with: GPT-6 (OpenAI), using Codex
