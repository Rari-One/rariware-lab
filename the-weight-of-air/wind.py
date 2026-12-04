"""Additive pipes and a synthetic stereo room. No recordings are used."""
import numpy as np
from score import BEAT, NOTES, RATE, SECONDS

# Relative partial strengths. A stopped flute favors odd harmonics.
FLUTE = (1, .045, .24, .014, .08, .008, .035)
PRINCIPAL = (1, .44, .31, .15, .12, .07, .035, .022)
REED = (.75, .56, .49, .32, .29, .18, .17, .09, .065, .04)

def pipe(hz, t, partials, cents, attack, hold, rng):
    hz *= 2 ** (cents / 1200)
    # The air column takes a little time to settle at speaking pitch.
    cycles = hz * (t - .00020 * (1 - np.exp(-t / .023)))
    tone = np.zeros_like(t)
    for n, strength in enumerate(partials, 1):
        tone += strength * np.sin(2*np.pi*n*cycles + rng.uniform(-.28,.28))
    envelope = (1 - np.exp(-t/attack)) ** 1.7 * np.exp(-np.maximum(0,t-hold)/.047)
    chiff = .033 * np.sin(2*np.pi*(hz*4.07)*t) * np.exp(-t/.035)
    return (tone + chiff) * envelope

def render():
    rng = np.random.default_rng(1849)
    samples = round(RATE * SECONDS)
    dry = np.zeros((samples,2))
    for note in NOTES:
        start = round(note.beat * BEAT * RATE)
        hold = note.length * BEAT - .048
        count = min(samples-start, round((hold+.32)*RATE))
        t = np.arange(count)/RATE
        hz = 440 * 2**((note.pitch-69)/12)
        section = note.bar//4
        if note.voice == 3:
            ranks = [(1, PRINCIPAL, .64), (.5, FLUTE, .60)]
        elif note.voice == 0:
            ranks = [(1, FLUTE if section==0 else PRINCIPAL, 1)]
            if section in (1,2): ranks.append((2, PRINCIPAL, .38))
            if section==2: ranks.extend([(1, REED, .44), (4, PRINCIPAL, .17)])
        else:
            ranks = [(1, FLUTE, .53 if note.voice==1 else .61)]
            if section==2: ranks.append((2, PRINCIPAL, .23))
        for index,(ratio,partials,gain) in enumerate(ranks):
            # A rank occupies a different place in the case and has its own tuning.
            cents = 2.2*np.sin(note.pitch*1.7 + index*2 + note.voice)
            pan = .5 + .23*np.sin(note.pitch*2.2 + note.voice + index)
            tone = pipe(hz*ratio,t,partials,cents,.021+.018/ratio,hold,rng)*gain
            dry[start:start+count] += tone[:,None]*np.sqrt([1-pan,pan])
    # A few distinct stone reflections precede a dense, darkening tail.
    wet = np.zeros_like(dry)
    for ch in range(2):
        ir_t = np.arange(2*RATE)/RATE
        noise = np.convolve(rng.standard_normal(len(ir_t)),np.ones(12)/12,mode="same")
        ir = .012 * noise * np.exp(-ir_t/.47) * (1-np.exp(-ir_t/.09))
        for lag, level in zip((.047,.081,.139,.211),(.26,.16,.12,.09)):
            ir[round(RATE*(lag+.009*ch))] += level
        nfft = 1 << (samples+len(ir)-2).bit_length()
        wet[:,ch] = np.fft.irfft(np.fft.rfft(dry[:,ch]*.65+dry[:,1-ch]*.35,nfft)
                                 * np.fft.rfft(ir,nfft),nfft)[:samples]
    mix = dry + .64*wet
    mix[-RATE//5:] *= np.linspace(1,0,RATE//5)[:,None]
    return np.rint(mix*(.91*32767/np.max(np.abs(mix)))).astype("<i2").tobytes()
