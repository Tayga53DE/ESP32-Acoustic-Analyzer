"""Generate a ten-second reference clip with no hardware or network."""
from analysis import record
import numpy as np


def signal():
    t = np.arange(10 * record.RATE) / record.RATE
    y = np.zeros_like(t)
    for start, duration, freq, slope, gain in [
        (0.5, 2, 1000, 0, .35), (3, 4, 500, 3000, .62),
        (7.5, .25, 3000, 0, .85), (8.5, .25, 3000, 0, .45)
    ]:
        u = t - start
        env = np.clip(np.minimum(u, duration - u) * 40, 0, 1)
        y += gain * env * np.sin(2 * np.pi * (freq*u + slope*u*u/2))
    return np.rint(y*32767).astype('<i2').tobytes()


if __name__ == '__main__':
    print(*record.save(signal(), name='Reference'), sep='\n')
