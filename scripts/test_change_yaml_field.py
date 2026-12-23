import os
import subprocess
import sys
import tempfile
import unittest

import yaml

SCRIPT = os.path.join(os.path.dirname(__file__), 'change-yaml-field.py')


def change(document, *fields):
    with tempfile.TemporaryDirectory() as directory:
        source = os.path.join(directory, 'in.yaml')
        target = os.path.join(directory, 'out.yaml')
        with open(source, 'w') as f:
            yaml.dump(document, f)
        result = subprocess.run(
            [sys.executable, SCRIPT, '-i', source, '-o', target] + list(fields),
            capture_output=True, text=True)
        if result.returncode != 0:
            return result, None
        with open(target) as f:
            return result, yaml.safe_load(f)


class ChangeYamlFieldTests(unittest.TestCase):
    def test_sets_a_value_that_contains_an_equals_sign(self):
        result, data = change({'spec': {}}, 'spec.arg=--anonymous-auth=false')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(data['spec']['arg'], '--anonymous-auth=false')

    def test_sets_a_json_list_of_flags(self):
        result, data = change({'spec': {}}, 'spec.command=["kube-apiserver", "--a=b"]')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(data['spec']['command'], ['kube-apiserver', '--a=b'])

    def test_an_argument_without_an_equals_sign_is_refused(self):
        result, _ = change({'spec': {}}, 'spec.arg')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing '='", result.stderr)


if __name__ == '__main__':
    unittest.main()
