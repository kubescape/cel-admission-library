import os
import re
import unittest

import yaml

ROOT = os.path.join(os.path.dirname(__file__), '..')
README = os.path.join(ROOT, 'docs', 'validating-admission-policies', 'README.md')


def load(directory):
    with open(os.path.join(ROOT, directory, 'kustomization.yaml')) as f:
        resources = yaml.safe_load(f)['resources']
    policies = {}
    for resource in resources:
        with open(os.path.join(ROOT, directory, resource), encoding='utf-8') as f:
            policies[os.path.dirname(resource)] = yaml.safe_load(f)['spec']
    return policies


def expressions(spec):
    for item in spec.get('variables', []) + spec.get('matchConditions', []):
        yield item['expression']
    for validation in spec['validations']:
        yield validation['expression']
        yield validation.get('messageExpression', '')


def using(policies, pattern):
    return sorted(name for name, spec in policies.items()
                  if any(re.search(pattern, e) for e in expressions(spec)))


class CompatibilityCountsTests(unittest.TestCase):
    def test_readme_counts_match_the_bundled_policies(self):
        controls = load('controls')
        policies = {**controls, **load('runtime-policies')}
        variables = [name for name, spec in policies.items() if 'variables' in spec]
        message_expressions = [name for name, spec in policies.items()
                               if any('messageExpression' in v for v in spec['validations'])]
        quantity = using(policies, r'quantity\(')
        optional = using(policies, r'\.\?|\[\?|orValue\(')
        newer_cel = set(quantity + optional)
        with open(README, encoding='utf-8') as f:
            readme = f.read()

        expected = [
            f'counts for the {len(policies)} policies rendered by the overlays: '
            f'{len(controls)} controls + {len(policies) - len(controls)} runtime-policies',
            f'`spec.variables`: {len(variables)} policies',
            f'`validations[].messageExpression`: {len(message_expressions)} policies',
            f'`quantity()` ({len(quantity)}: {", ".join(quantity)})',
            f'`[?(...)]` ({len(optional)}: {", ".join(optional)})',
            f'{len(newer_cel)} policies total',
            f'full bundle ({len(policies)} policies)',
            f'default CEL compat:** {len(policies) - len(newer_cel)} policies',
        ]
        self.assertEqual([line for line in expected if line not in readme], [])


if __name__ == '__main__':
    unittest.main()
