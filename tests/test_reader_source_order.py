"""The target linker must see the same ordered objects on every filesystem."""
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'


class ReaderSourceOrder(unittest.TestCase):
    def test_target_and_host_order_ignore_directory_enumeration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Two entries per wildcard group; the Epub pair also tests recursion.
            paths = [
                'up/lib/Epub/z/B.cpp', 'up/lib/Epub/a/A.cpp', 'up/lib/Epub/BookKey.cpp',
                'up/lib/uzlib/C2.c', 'up/lib/uzlib/C1.c',
                'up/lib/uzlib/src/D2.c', 'up/lib/uzlib/src/D1.c',
                'up/freeink-font/src/freetype/F2.c', 'up/freeink-font/src/freetype/F1.c',
                'reader/port/P2.cpp', 'reader/port/P1.cpp',
                'reader/ReaderApp.cpp', 'reader/ReaderEngine.cpp',
                'png/src/N2.c', 'png/src/N1.c',
            ]
            for name in paths:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            for target in (True, False):
                with self.subTest(target=target):
                    forward = self.objects(root, target, False)
                    backward = self.objects(root, target, True)
                    self.assertEqual(forward, backward)
                    self.assertEqual(forward, [
                        'A', 'B', 'ReaderFontSizes', 'FtFont', 'Gpos', 'Gsub', 'P1', 'P2',
                        *(['ReaderApp'] if target else []), 'ReaderEngine',
                        *(['RiscCppRuntime', 'tree', 'hash_bytes'] if target else []),
                        'PNGdec', 'JPEGDEC', 'C1', 'C2', 'xmlparse', 'xmlrole', 'xmltok',
                        'miniz_impl', 'F1', 'F2', 'FontAlloc', 'D1', 'D2', 'N1', 'N2',
                    ])

    def objects(self, root, target, reverse):
        output = root / f'objects-{target}-{reverse}'
        args = [str(SCRIPTS / 'compile_reader.py'), '--upstream', str(root / 'up'),
                '--runtime', str(root / 'rt'), '--system', str(root / 'system'),
                '--png', str(root / 'png'), '--jpeg', str(root / 'jpeg'),
                '--output', str(output)]
        if target:
            args.append('--target')

        def enumeration(method):
            def ordered(path, *args, **kwargs):
                return iter(sorted(method(path, *args, **kwargs), reverse=reverse))
            return ordered

        # Exercise the real source selection, compiler queue and objects.json writer.
        # Only source bytes, SDK preparation and external compiler are test doubles.
        with patch.object(sys, 'path', [str(SCRIPTS), *sys.path]), \
             patch.object(sys, 'argv', args), patch.dict(sys.modules):
            import reader_sources
            from types import SimpleNamespace
            sys.modules['scene_sdk'] = SimpleNamespace(stage_sdk=lambda *args: root / 'sdk')
            with patch.object(reader_sources, 'ROOT', root), \
                 patch.object(Path, 'glob', enumeration(Path.glob)), \
                 patch.object(Path, 'rglob', enumeration(Path.rglob)), \
                 patch.object(Path, 'read_bytes', return_value=b''), \
                 patch('subprocess.run', return_value=SimpleNamespace(returncode=0)):
                runpy.run_path(args[0], run_name='__main__')
        objects = json.loads((output / 'objects.json').read_text())
        return [Path(name).stem.split('-', 1)[1] for name in objects]
