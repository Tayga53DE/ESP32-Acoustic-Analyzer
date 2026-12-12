import tempfile
import unittest
import wave
from pathlib import Path
from demo import signal
from analysis.record import plots, save


class Reference(unittest.TestCase):
    def test_timing_frequency_and_export(self):
        data = signal()
        bounds, spec = plots(data)
        self.assertEqual(spec.shape, (1000, 256))
        self.assertEqual(spec[20].max(), 0)
        for t, hz in [(1, 1000), (4, 3500), (6, 9500), (8.6, 3000)]:
            center = (int(spec[round(t*100)].argmax()) + .5)*93.75
            self.assertLess(abs(center - hz), 94)
        self.assertGreater(bounds[760, 1], bounds[860, 1])
        with tempfile.TemporaryDirectory() as d:
            wav, html = save(data, Path(d))
            with wave.open(str(wav)) as f:
                self.assertEqual(f.getparams()[:4], (1, 2, 48000, 480000))
                self.assertEqual(f.readframes(480000), data)
            page = html.read_text(encoding='utf8')
            self.assertIn('../recordings/' + wav.name, page)
            self.assertNotIn('PIXELS', page)
