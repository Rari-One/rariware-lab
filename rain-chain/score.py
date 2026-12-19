"""The score for Rain Chain: one list of droplets drives picture and sound.

A rain chain (kusari-doi) hangs from a roof edge and guides rainwater
down link by link into a basin. Here each droplet is born at the top
link, slides down the chain, and rings every link it passes. The links
are tuned like a scale, high at the top, low at the bottom, so a single
droplet plays a falling phrase and the basin answers with a soft splash.

    python score.py     # prints every droplet and the notes it will ring

Standard library only. Fixed seed: the same score every run.
"""
import random

FPS = 30
LOOP = 20.0                    # seconds; 600 frames, inside the 900 limit
FRAMES = int(FPS * LOOP)
SAMPLE_RATE = 48000
SEED = 20261218

LINKS = 12                     # chain links from eave to basin
# A minor pentatonic, descending: link 0 is the highest note.
SCALE = [880.00, 783.99, 659.25, 587.33, 523.25, 440.00,
         392.00, 329.63, 293.66, 261.63, 220.00, 196.00]


def hz(link):
    """Frequency of a link. Pitch falls as the droplet falls."""
    return SCALE[link]


def compose():
    """Write the loop as a list of droplets.

    Each droplet is (start_seconds, speed, size). Speed is links per
    second; bigger droplets are slower and ring louder. Starts follow
    a seeded Poisson-like spacing (exponential gaps) so the rain feels
    unhurried but never metronomic, and the last droplet is timed to
    splash just before the loop restarts.
    """
    rng = random.Random(SEED)
    droplets = []
    t = 0.4
    while t < LOOP - 3.2:
        size = rng.choice([1, 1, 2, 2, 3])
        speed = 5.2 - 0.55 * size + rng.uniform(-0.3, 0.3)
        droplets.append((round(t, 3), round(speed, 3), size))
        t += min(1.6, rng.expovariate(1 / 0.7))
    return droplets


def link_times(droplet):
    """When a droplet reaches each link: (seconds, link) pairs.

    The droplet accelerates as it falls (gravity, softened), so the
    notes bunch closer together toward the basin, like a phrase
    hurrying to its end. Position follows s = v*t + 0.5*a*t^2, solved
    for t at each whole link.
    """
    start, speed, _size = droplet
    accel = 1.6                # links per second squared, gentle gravity
    out = []
    for link in range(LINKS):
        # Solve 0.5*a*t^2 + v*t - link = 0 for the positive root.
        t = (-speed + (speed * speed + 2 * accel * link) ** 0.5) / accel
        out.append((start + t, link))
    return out


def splash_time(droplet):
    """When the droplet leaves the last link and hits the basin."""
    return link_times(droplet)[-1][0] + 0.18


if __name__ == "__main__":
    drops = compose()
    print("%d droplets in %.0f s" % (len(drops), LOOP))
    for d in drops:
        notes = " ".join("%.0fHz@%.2fs" % (hz(l), t) for t, l in link_times(d))
        print("start %.2fs size %d splash %.2fs  %s"
              % (d[0], d[2], splash_time(d), notes))
