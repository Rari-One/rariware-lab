"""Doppler — the physics. Where a sound was when it left, and what it sounds like when it arrives.

MIT License. Copyright (c) 2026 Rari-One. See LICENSE.txt.

Sound travels at 343 metres a second. What you hear at a moment t left its
source a little earlier, at the retarded time tau, when the source was
somewhere else. For a source moving in a straight line at speed v, passing at
distance d from you, tau comes from one equation:

    the distance the sound travelled = the time it took × the speed of sound
    sqrt((x0 + v·tau)² + d²) = c · (t − tau)

Squaring both sides gives a quadratic in tau. Solve it for every audio sample,
read the source's signal at tau, and the Doppler shift, the delay and the
sonic boom all come out on their own:

- slower than sound, there is exactly one answer: one sound, pitched up as the
  source comes toward you and down as it goes away;
- faster than sound, there are either no answers (silence: the sound hasn't
  reached you yet) or two at once: you hear the source leaving, and also
  arriving, backwards. The moment the two appear together is the shock
  wave's edge, the sonic boom.
"""
import numpy as np

C = 343.0                    # speed of sound in air at 20 °C, metres per second
FPS, RATE = 15, 48000
FRAMES = 900                 # one minute

# The four passes: when each starts and ends (seconds), what goes by, how fast,
# how far from you the road is, where it starts, how wide the map shows, and
# how often a wave ring is drawn.
CHAPTERS = [
    dict(name="STANDING STILL", start=0.0, end=10.0, kind="horn", v=0.0, d=40.0, x0=70.0, view=320.0,
         ring=0.06, lesson="A sound that stays put: the waves spread in even rings, and the pitch you hear is the pitch it makes."),
    dict(name="A CAR AT 30 M/S", start=10.0, end=26.0, kind="car", v=30.0, d=18.0, x0=-240.0, view=380.0,
         ring=0.08, lesson="Ahead of the car the rings crowd together: a higher pitch. Behind, they spread apart: lower."),
    dict(name="A TRAIN AT 55 M/S", start=26.0, end=42.0, kind="train", v=55.0, d=55.0, x0=-470.0, view=700.0,
         ring=0.1, lesson="The faster the source, the bigger the drop. Every sound it makes bends together: horn and wheels."),
    dict(name="A JET AT MACH 1.4", start=42.0, end=60.0, kind="jet", v=1.4 * C, d=420.0, x0=-4700.0, view=3400.0,
         ring=0.3, lesson="Faster than sound, it outruns its own noise. The rings pile into a cone, and its edge is the sonic boom."),
]


def chapter_at(t):
    return next(i for i, ch in enumerate(CHAPTERS) if ch["start"] <= t < ch["end"] or i == len(CHAPTERS) - 1)


def source_x(ch, tau):
    """Where the source is along its road at chapter time tau."""
    return ch["x0"] + ch["v"] * tau


def retarded(ch, t):
    """Every moment tau at which a sound heard at time t could have left the source.

    Returns (tau1, tau2, ok1, ok2). Below the speed of sound only tau1 is ever
    valid. Above it, both are valid once the shock cone has passed you.
    """
    t = np.asarray(t, float)
    v, d, x0 = ch["v"], ch["d"], ch["x0"]
    a = C * C - v * v
    b = -2 * C * C * t - 2 * x0 * v
    k = C * C * t * t - x0 * x0 - d * d
    if abs(a) < 1e-9:
        return (k / -b, None, t >= 0, None)
    disc = b * b - 4 * a * k
    root = np.sqrt(np.maximum(disc, 0))
    tau1 = (-b - root) / (2 * a)
    tau2 = (-b + root) / (2 * a)
    if a > 0:                                    # slower than sound: the smaller root is the past one
        return tau1, None, disc >= 0, None
    ok = disc >= 0                               # faster than sound: both roots, or none at all
    return tau1, tau2, ok & (tau1 <= t), ok & (tau2 <= t)


def heard(ch, tau):
    """Distance, pan (−1 left to +1 right) and pitch ratio of a sound that left at tau."""
    x = source_x(ch, tau)
    r = np.hypot(x, ch["d"])
    # The source's velocity toward you (+ when approaching) sets the pitch ratio.
    closing = -ch["v"] * x / np.maximum(r, 1e-6)
    ratio = 1 / np.maximum(1e-3, np.abs(1 - closing / C))
    return r, x / np.maximum(r, 1e-6), ratio


def boom_time(ch):
    """When the shock cone's edge reaches you (supersonic only)."""
    v, d, x0 = ch["v"], ch["d"], ch["x0"]
    mach = v / C
    if mach <= 1:
        return None
    # Setting the quadratic's discriminant to zero: the cone reaches you when
    # the jet is d·sqrt(M² − 1) past the point where it was closest to you.
    return (-x0 + d * np.sqrt(mach * mach - 1)) / v
