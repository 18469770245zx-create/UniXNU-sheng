#!/usr/bin/env python3
"""Exercise the dual-boot checkout edits and image limits without a device."""
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest

DEVICE = Path(__file__).resolve().parents[1]
SCRIPTS = DEVICE / 'scripts'
configure = runpy.run_path(str(SCRIPTS / 'patch-dualboot-unixnu.py'))['configure']
check_layout = runpy.run_path(str(SCRIPTS / 'build-dualboot-root.py'))['check_layout']
GIB = 1 << 30


class DualBoot(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.device = Path(folder.name)
        self.driver = self.device / 'drivers/ShengUfs/RootLayout.h'
        self.driver.parent.mkdir(parents=True)
        self.board = self.device / 'board.toml'
        shutil.copytree(DEVICE / 'configs', self.device / 'configs')
        shutil.copyfile(DEVICE / 'board.toml', self.board)
        shutil.copyfile(DEVICE / 'drivers/ShengUfs/RootLayout.h', self.driver)

    def test_profiles(self):
        for name in ('macos27', 'ipados27'):
            for page in ('16k', '4k'):
                with self.subTest(name=name, page=page):
                    options = configure(self.device, name, page)
                    board = tomllib.loads(self.board.read_text())
                    profile = Path(options['work_dir']).parent.name
                    self.assertEqual(options['os_arg'], '27' if name == 'ipados27' else 'macos-27')
                    self.assertEqual(options['defconfig'], board['package']['defconfig'][profile])
                    self.assertEqual(Path(options['work_dir']).name + '_defconfig', options['defconfig'])
                    self.assertEqual('_4k_' in options['defconfig'], page == '4k')
                    selected = board if name == 'ipados27' else board['os_overrides'][profile]
                    self.assertEqual(selected['payload']['runtime']['data_gib'], 58)
                    self.assertIn('wanted[] = "unixnu"', self.driver.read_text())
                    self.assertNotIn('wanted[] = "userdata"', self.driver.read_text())

    def test_wrong_partition(self):
        self.board.write_text(self.board.read_text().replace('43035392', '43035393'))
        with self.assertRaises(ValueError):
            configure(self.device, 'ipados27', '16k')

    def test_unknown_driver(self):
        self.driver.write_text('static const char wanted[] = "other";')
        with self.assertRaises(ValueError):
            configure(self.device, 'ipados27', '16k')

    def test_layout(self):
        seed = self.device / 'data.dbr'
        for gib in (58, 215):
            seed.write_bytes(struct.pack('<8sIIQ', b'DBRDISK1', 1, 4096, gib * GIB))
            if gib == 58:
                check_layout(seed, 16 * GIB, 80 * GIB)
            else:
                with self.assertRaises(ValueError):
                    check_layout(seed, 16 * GIB, 80 * GIB)
            with self.assertRaises(ValueError):
                check_layout(seed, 21 * GIB, 80 * GIB)
            with self.assertRaises(ValueError):
                check_layout(seed, 16 * GIB, 79 * GIB)

    def test_sparse_tail(self):
        raw, sparse = self.device / 'root.img', self.device / 'root.sparse.img'
        raw.write_bytes(b'X' * 4096)
        subprocess.run([sys.executable, SCRIPTS / 'make-userdata-full.py', '--raw',
                        raw, str(80 * GIB), sparse], check=True)
        data = sparse.read_bytes()
        self.assertEqual(struct.unpack_from('<IHHHHIIII', data),
                         (0xed26ff3a, 1, 0, 28, 12, 4096, 80 * GIB // 4096, 2, 0))
        self.assertEqual(data[40:-16], raw.read_bytes())
        self.assertEqual(struct.unpack('<HHIII', data[-16:]), (0xcac2, 0, 80 * GIB // 4096 - 1, 16, 0))


if __name__ == '__main__':
    unittest.main()
