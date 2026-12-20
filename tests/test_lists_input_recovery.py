"""Confirm the retained inputs match the original Lists contract without ELF tools."""
import ast
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / 'docs/lists-retained-inputs.json').read_text())


class ListsInputs(unittest.TestCase):
    def test_exact_originals_match_the_independent_packager(self):
        module = ast.parse((ROOT / 'scripts/package_shared_lists.py').read_text())
        contracts = [ast.literal_eval(node.value) for node in module.body
                     if isinstance(node, ast.Assign) and any(
                         isinstance(target, ast.Name) and target.id == 'INPUTS'
                         for target in node.targets)]
        self.assertEqual(contracts, [{name: item['sha256']
                                      for name, item in LOCK['inputs'].items()}])
        self.assertEqual(set(LOCK['inputs']),
                         {'watch.zip', 'wave.zip', 'x4-store.bin', 'x4-sd.zip'})

    def test_only_original_members_are_selected(self):
        for name, item in LOCK['inputs'].items():
            with self.subTest(name=name):
                self.assertEqual(item['member'], 'inputs/' + name)
                self.assertGreater(item['bytes'], 0)
                self.assertRegex(item['sha256'], r'^[a-f0-9]{64}$')

    def test_provider_identity_is_bound_to_the_viewer_product_job(self):
        artifact = LOCK['artifact']
        self.assertEqual(artifact['repository'], 'michaelrolphone-cmyk/RiscRTE-Utilities')
        self.assertEqual(artifact['workflow_path'], '.github/workflows/shared-viewer.yml')
        self.assertEqual(artifact['head_sha'], LOCK['source_heads']['utilities'])
        self.assertEqual(artifact['name'], 'shared-viewer-products-' + artifact['head_sha'])
        self.assertRegex(artifact['sha256'], r'^[a-f0-9]{64}$')
        self.assertRegex(LOCK['product_receipt_sha256'], r'^[a-f0-9]{64}$')
