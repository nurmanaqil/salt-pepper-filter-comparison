"""Uji struktur run baru dari CLI generator sampai evaluator."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

from evaluasi.batch_evaluasi import run_batch
from src.psmf.psmf import process_folder

ROOT = Path(__file__).resolve().parents[1]


class PipelineTests(unittest.TestCase):
    def test_crop_count_and_excluded_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            raw = base / 'raw'
            raw.mkdir()
            arr = np.full((1000, 1000), 240, np.uint8)
            arr[100:103, 100:900] = 0
            arr[850:853, 100:900] = 0
            arr[400:440, 400:500] = 80
            for name in ('a', 'b', 'c'):
                Image.fromarray(arr).save(raw / f'{name}.png')
            result = subprocess.run([sys.executable, '-B', '-m', 'src.crop.crop_tulisan',
                                     '--input', str(raw), '--output', str(base/'crop'),
                                     '--sizes', '32', '--count', '1', '--exclude-pages', 'a'],
                                    cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            crops = list((base/'crop').rglob('*.png'))
            self.assertEqual(len(crops), 1)
            self.assertTrue(crops[0].name.startswith('b_'))
            with Image.open(crops[0]) as image:
                self.assertEqual(image.size, (32, 32))

    def test_cli_runs_and_evaluation_exclude_masks(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            clean = base / 'clean'
            (clean / 'size_16').mkdir(parents=True)
            Image.fromarray(np.full((16, 16), 120, np.uint8)).save(clean / 'size_16/sample.png')
            noisy = base / 'noisy'

            def run(module, *args):
                result = subprocess.run([sys.executable, '-B', '-m', module, *map(str, args)],
                                        cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)

            run('src.generator_derau.generator_derau', '--input', clean, '--output', noisy)
            self.assertEqual(len(list(noisy.rglob('*_derau.png'))), 6)
            runs = base / 'experiments'
            for module, name, extra in [
                ('src.smf.smf', 'smf_w3', []),
                ('src.psmf.psmf', 'psmf_wf3', []),
                ('src.ipsmf.ipsmf', 'ipsmf_gp3', ['--gp', '3']),
                ('src.ipsmf.ipsmf', 'ipsmf_gp5', ['--gp', '5']),
            ]:
                run(module, '--input', noisy, '--output', runs/name/'restored',
                    '--mask_output', runs/name/'mask', *extra)
            csv = runs / 'evaluasi/rekap.csv'
            self.assertEqual(run_batch(clean, noisy, runs, csv), 24)
            # Folder evaluasi tidak boleh diperlakukan sebagai run pada pengulangan.
            self.assertEqual(run_batch(clean, noisy, runs, csv, overwrite=True), 24)
            missing = next((runs/'ipsmf_gp3/restored').rglob('*_derau.png'))
            missing.unlink()
            with self.assertRaisesRegex(ValueError, 'tidak lengkap'):
                run_batch(clean, noisy, runs, csv, overwrite=True)
            self.assertEqual(len(csv.read_text(encoding='utf-8-sig').splitlines()), 25)
            with self.assertRaises(ValueError):
                process_folder(str(noisy), str(runs/'psmf_wf3/restored'), str(base/'other_mask'))


if __name__ == '__main__':
    unittest.main()
