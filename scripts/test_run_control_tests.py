"""Exercise control test runner cleanup without a Kubernetes cluster."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

MOCK_KUBECTL = r'''
import json
import os
from pathlib import Path
import sys
import yaml

state_file = Path(os.environ['KUBECTL_STATE'])
state = json.loads(state_file.read_text())
args = sys.argv[1:]
state['calls'].append(args)

TEST_POLICY_NAME = yaml.safe_load(Path('policy.yaml').read_text())['metadata']['name'] + '-control-test'
OWNER_LABEL = 'cel-admission-library.kubescape.io/test-run'


def resource_key(obj, namespace=''):
    kind = obj.get('kind', 'Unknown')
    name = obj.get('metadata', {}).get('name', '')
    ns = obj.get('metadata', {}).get('namespace', namespace)
    return f'{kind}:{ns}:{name}'


def flag_value(flag):
    if flag in args:
        idx = args.index(flag)
        if idx + 1 < len(args):
            return args[idx + 1]
    return ''


def target_matches(spec, obj):
    kind = obj.get('kind', '')
    name = obj.get('metadata', {}).get('name', '')
    roles = {
        'policy': kind == 'ValidatingAdmissionPolicy',
        'binding': kind == 'ValidatingAdmissionPolicyBinding',
        'params': name.endswith('-params'),
        'parameters': name.endswith('-params'),
    }
    if spec in roles:
        return roles[spec]
    return name.endswith(spec)


rc = 0
cmd = next((a for a in args if not a.startswith('-')), '')
ns = flag_value('-n')

if cmd == 'create':
    if len(args) >= 3 and args[1] == 'namespace':
        ns_name = args[2]
        if ns_name in state['namespaces']:
            sys.stderr.write(f'Error from server (AlreadyExists): namespaces "{ns_name}" already exists\n')
            rc = 1
        else:
            state['namespaces'].append(ns_name)
    elif '--raw' in args:
        rc = 0
    elif len(args) >= 2 and args[1] == 'job':
        source = next((a for a in args if a.startswith('--from=cronjob/')), '')
        cronjob_name = source[len('--from=cronjob/'):]
        if f'CronJob:{ns}:{cronjob_name}' not in state['resources']:
            sys.stderr.write(f'Error from server (NotFound): cronjobs.batch "{cronjob_name}" not found\n')
            rc = 1
        elif os.environ.get('DENY_JOB'):
            sys.stderr.write(
                'The jobs "' + args[2] + '" is invalid: : ValidatingAdmissionPolicy '
                f"'{TEST_POLICY_NAME}' with binding '{TEST_POLICY_NAME}-binding' denied request\n"
            )
            rc = 1
    else:
        target = flag_value('-f')
        if target:
            obj = yaml.safe_load(Path(target).read_text())
            key = resource_key(obj, ns)
            if key in state['resources']:
                sys.stderr.write(f'Error from server (AlreadyExists): object "{key}" already exists\n')
                rc = 1
            else:
                stored = json.loads(json.dumps(obj))
                foreign = os.environ.get('FOREIGN_CREATE_TARGET', '')
                if foreign and target_matches(foreign, obj):
                    # Another client takes the name between preflight and create.
                    stored.setdefault('metadata', {}).setdefault('labels', {})[OWNER_LABEL] = 'someone-else'
                    state['resources'][key] = stored
                    sys.stderr.write(f'Error from server (AlreadyExists): object "{key}" already exists\n')
                    rc = 1
                else:
                    state['uid_counter'] = state.get('uid_counter', 0) + 1
                    stored.setdefault('metadata', {})['uid'] = 'uid-' + str(state['uid_counter'])
                    state['resources'][key] = stored
                    lost = os.environ.get('LOST_CREATE_TARGET', '')
                    if lost and target_matches(lost, obj):
                        # Server commits the write, but the response never reaches kubectl.
                        sys.stderr.write(f'error: lost response creating {key}\n')
                        rc = 1
elif cmd == 'apply':
    dry_run = any(a.startswith('--dry-run') for a in args)
    target = flag_value('-f')
    if os.environ.get('FAIL_CRD_APPLY') and target.endswith('policy-configuration-definition.yaml'):
        sys.stderr.write('error: failed to apply CRD\n')
        rc = 1
    elif not dry_run:
        obj = yaml.safe_load(Path(target).read_text())
        if obj.get('kind') == 'CustomResourceDefinition':
            crd_name = obj.get('metadata', {}).get('name', '')
            if crd_name and crd_name not in state['crds']:
                state['crds'].append(crd_name)
        else:
            key = resource_key(obj, ns)
            existing = state['resources'].get(key)
            if existing is not None and obj.get('kind') == 'Pod':
                old_init = existing.get('spec', {}).get('initContainers', [])
                new_init = obj.get('spec', {}).get('initContainers', [])
                if len(old_init) != len(new_init):
                    sys.stderr.write(
                        f'The Pod "{obj["metadata"]["name"]}" is invalid: '
                        'spec.initContainers: Forbidden: pod updates may not add or remove containers\n'
                    )
                    rc = 1
                else:
                    state['resources'][key] = obj
            else:
                state['resources'][key] = obj
elif cmd == 'get':
    target = flag_value('-f')
    obj = yaml.safe_load(Path(target).read_text())
    key = resource_key(obj, ns)
    ignore = '--ignore-not-found' in args
    fail_target = os.environ.get('FAIL_GET_TARGET', '')
    if fail_target and target_matches(fail_target, obj):
        sys.stderr.write(f'error: simulated get failure for {target}\n')
        rc = 2
    elif '-o' in args and 'json' in args:
        counts = state.setdefault('json_get_counts', {})
        counts[key] = counts.get(key, 0) + 1
        if key in state['resources']:
            stored = state['resources'][key]
            replace = os.environ.get('REPLACE_ON_GET_TARGET', '')
            if replace and target_matches(replace, obj) and counts[key] >= 2:
                # A different instance with the same name exists by cleanup time.
                stored.setdefault('metadata', {})['uid'] = 'replacement-uid'
                stored.get('metadata', {}).get('labels', {}).pop(OWNER_LABEL, None)
            print(json.dumps(stored))
        rc = 0
    elif '-o' in args and 'name' in args:
        if key in state['resources']:
            print(f'{obj.get("kind", "unknown").lower()}/{obj.get("metadata", {}).get("name", "")}')
        rc = 0 if ignore else (0 if key in state['resources'] else 1)
    else:
        if key not in state['resources'] and not ignore:
            rc = 1
elif cmd == 'patch':
    rc = 0
elif cmd == 'delete':
    target = flag_value('-f')
    ignore_not_found = '--ignore-not-found' in args
    fail_target = os.environ.get('FAIL_DELETE_TARGET', '')
    obj = yaml.safe_load(Path(target).read_text()) if target else None
    key = resource_key(obj, ns) if obj else ''
    if fail_target == 'policy' and obj and obj.get('kind') == 'ValidatingAdmissionPolicy':
        sys.stderr.write(f'error: simulated delete failure for {target}\n')
        rc = 1
    elif fail_target and target.endswith(fail_target):
        sys.stderr.write(f'error: simulated delete failure for {target}\n')
        rc = 1
    elif target:
        if key in state['resources']:
            del state['resources'][key]
        elif not ignore_not_found:
            rc = 1
    elif 'namespaces' in args:
        ns_name = args[args.index('namespaces') + 1]
        if ns_name in state['namespaces']:
            state['namespaces'].remove(ns_name)
            state['resources'] = {
                k: v for k, v in state['resources'].items()
                if k.split(':', 2)[1] != ns_name
            }
        elif not ignore_not_found:
            rc = 1
elif cmd == 'wait':
    rc = 0
else:
    rc = 99

state_file.write_text(json.dumps(state))
sys.exit(rc)
'''

POLICY_YAML = """apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: "kubescape-c-test-policy"
spec:
  failurePolicy: Fail
"""


class RunControlTestsCleanupTests(unittest.TestCase):
    def run_runner(self, tests, resources=None, **extra_env):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for shared_dir in ('scripts', 'test-resources', 'configuration'):
                (root / shared_dir).symlink_to(ROOT / shared_dir)

            control_dir = root / 'controls' / 'C-TEST'
            control_dir.mkdir(parents=True)
            (control_dir / 'policy.yaml').write_text(POLICY_YAML)
            (control_dir / 'tests.json').write_text(json.dumps(tests))

            bin_dir = root / 'bin'
            bin_dir.mkdir()
            state_file = root / 'state.json'
            state_file.write_text(json.dumps({
                'namespaces': [],
                'crds': [],
                'resources': resources or {},
                'calls': [],
            }))
            kubectl = bin_dir / 'kubectl'
            kubectl.write_text('#!' + sys.executable + '\n' + MOCK_KUBECTL)
            kubectl.chmod(0o755)
            # The runner invokes `python3` for change-yaml-field.py; point it at
            # the interpreter running the tests so temporary PATH changes suffice.
            py = bin_dir / 'python3'
            py.write_text(
                '#' + '!' + sys.executable + '\n'
                'import os, sys\n'
                'os.execv(sys.executable, [sys.executable] + sys.argv[1:])\n'
            )
            py.chmod(0o755)

            env = dict(
                os.environ,
                PATH=str(bin_dir) + os.pathsep + os.environ['PATH'],
                KUBECTL_STATE=str(state_file),
                **extra_env,
            )
            result = subprocess.run(
                [sys.executable, '../../scripts/run-control-tests.py'],
                cwd=control_dir,
                env=env,
                capture_output=True,
                text=True,
            )
            return result, json.loads(state_file.read_text())

    def test_consecutive_resize_tests_delete_pod_in_namespace_and_wait(self):
        tests = [
            {
                'name': 'Resize regular pod',
                'template': 'pod.yaml',
                'expected': 'pass',
                'field_change_list': [
                    'spec.containers.[0].resources.requests.cpu=200m',
                    'spec.containers.[0].resources.limits.cpu=1',
                ],
                'resize': {
                    'field_change_list': [
                        'spec.containers.[0].resources.requests.cpu=300m',
                    ],
                },
            },
            {
                'name': 'Resize pod with init container',
                'template': 'pod-with-init-container.yaml',
                'expected': 'pass',
                'field_change_list': [
                    'spec.containers.[0].resources.requests.cpu=200m',
                    'spec.containers.[0].resources.limits.cpu=1',
                ],
                'resize': {
                    'field_change_list': [
                        'spec.initContainers.[0].resources.requests.cpu=100m',
                    ],
                },
            },
        ]
        result, state = self.run_runner(tests)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])
        self.assertFalse(any(c[0] == 'wait' for c in state['calls']))

        pod_deletes = [
            c for c in state['calls']
            if c[0] == 'delete' and '-n' in c and 'test-namespace' in c and '--wait=true' in c
        ]
        self.assertEqual(len(pod_deletes), 2)
        for cmd in pod_deletes:
            self.assertIn('--ignore-not-found', cmd)
            self.assertIn('--grace-period=1', cmd)
            self.assertIn('--timeout=360s', cmd)

    def test_preexisting_pod_is_preserved_for_resize_and_connect(self):
        preexisting = {
            'Pod:test-namespace:test-pod': {
                'apiVersion': 'v1',
                'kind': 'Pod',
                'metadata': {'name': 'test-pod'},
                'spec': {'containers': [{'name': 'sleep', 'image': 'alpine'}]},
            }
        }
        tests = [
            {
                'name': 'Resize using preexisting pod',
                'template': 'pod.yaml',
                'expected': 'pass',
                'resize': {
                    'field_change_list': [
                        'spec.containers.[0].resources.requests.cpu=300m',
                    ],
                },
            },
            {
                'name': 'Connect using preexisting pod',
                'template': 'pod.yaml',
                'expected': 'pass',
                'connect': 'exec',
            },
        ]
        result, state = self.run_runner(tests, resources=preexisting)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        pod_gets = [
            c for c in state['calls']
            if c[0] == 'get' and '-n' in c and 'test-namespace' in c
        ]
        self.assertEqual(len(pod_gets), 2)

        pod_deletes = [
            c for c in state['calls']
            if c[0] == 'delete' and '-n' in c and 'test-namespace' in c and '-f' in c
        ]
        self.assertEqual(pod_deletes, [])

    def test_exception_during_connect_cleans_up_policy_binding_and_param(self):
        tests = [
            {
                'name': 'Unsupported connect subresource',
                'template': 'pod.yaml',
                'expected': 'fail',
                'connect': 'invalid-subresource',
            }
        ]
        result, state = self.run_runner(tests)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('unsupported connect subresource', result.stdout)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_exception_after_resize_pod_creation_cleans_up_all_resources(self):
        tests = [
            {
                'name': 'Resize template missing after pod created',
                'template': 'pod.yaml',
                'expected': 'pass',
                'resize': {
                    'template': 'does-not-exist.yaml',
                },
            }
        ]
        result, state = self.run_runner(tests)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

        pod_deletes = [
            c for c in state['calls']
            if c[0] == 'delete' and '-n' in c and 'test-namespace' in c and '--wait=true' in c
        ]
        self.assertEqual(len(pod_deletes), 1)

    def job_from_cronjob_test(self, expected):
        return {
            'name': 'Job from CronJob',
            'template': 'cronjob.yaml',
            'expected': expected,
            'field_change_list': ['spec.suspend=true'],
            'binding_template': 'policy-binding-namespace.yaml',
            'job_from_cronjob': True,
        }

    def test_job_from_cronjob_creates_cronjob_and_dry_runs_its_job(self):
        result, state = self.run_runner([self.job_from_cronjob_test('pass')])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        cronjob_applies = [
            c for c in state['calls']
            if c[0] == 'apply' and '-n' in c and 'test-namespace' in c
        ]
        self.assertEqual(len(cronjob_applies), 1)
        self.assertNotIn('--dry-run=server', cronjob_applies[0])

        job_creates = [c for c in state['calls'] if c[:2] == ['create', 'job']]
        self.assertEqual(job_creates, [[
            'create', 'job', 'test-cronjob-manual', '--from=cronjob/test-cronjob',
            '--dry-run=server', '-n', 'test-namespace',
        ]])

        # The CronJob is deleted after the test, and no Job was persisted.
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_job_from_cronjob_reports_a_denied_job(self):
        result, state = self.run_runner([self.job_from_cronjob_test('fail')], DENY_JOB='1')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Test passed!', result.stdout)
        self.assertEqual(state['resources'], {})

        result, _ = self.run_runner([self.job_from_cronjob_test('pass')], DENY_JOB='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('expected to pass but failed', result.stdout)

    def test_job_from_cronjob_needs_a_cronjob_template(self):
        test = self.job_from_cronjob_test('pass')
        test['template'] = 'pod.yaml'
        test['field_change_list'] = []
        result, state = self.run_runner([test])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('job_from_cronjob needs a CronJob template, got Pod', result.stdout)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_job_from_cronjob_cannot_be_combined_with_connect(self):
        test = self.job_from_cronjob_test('pass')
        test['connect'] = 'exec'
        result, state = self.run_runner([test])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('only one of connect, resize and job_from_cronjob', result.stdout)
        self.assertEqual(state['namespaces'], [])

    def test_installed_release_policy_is_preserved(self):
        preexisting = {
            'ValidatingAdmissionPolicy::kubescape-c-test-policy': {
                'apiVersion': 'admissionregistration.k8s.io/v1',
                'kind': 'ValidatingAdmissionPolicy',
                'metadata': {'name': 'kubescape-c-test-policy'},
            }
        }
        tests = [
            {
                'name': 'Dry run test',
                'template': 'pod.yaml',
                'expected': 'pass',
            }
        ]
        result, state = self.run_runner(tests, resources=preexisting)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(state['resources'], preexisting)
        self.assertEqual(state['namespaces'], [])
        self.assertFalse(
            any('policy.yaml' in c for c in state['calls'] if c[0] in ('apply', 'delete'))
        )
        self.assertTrue(
            any(c[0] == 'get' and '-f' in c for c in state['calls'])
        )

    def test_refuses_existing_test_policy_identity(self):
        preexisting = {
            'ValidatingAdmissionPolicy::kubescape-c-test-policy-control-test': {
                'apiVersion': 'admissionregistration.k8s.io/v1',
                'kind': 'ValidatingAdmissionPolicy',
                'metadata': {'name': 'kubescape-c-test-policy-control-test'},
            }
        }
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'pass'}]
        result, state = self.run_runner(tests, resources=preexisting)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('test-owned policy already exists', result.stdout)
        self.assertEqual(state['resources'], preexisting)
        self.assertEqual(state['namespaces'], [])
        # Only the configuration CRD was applied; no test-owned identity was.
        self.assertEqual(len([c for c in state['calls'] if c[0] == 'apply']), 1)

    def test_refuses_existing_test_binding_identity(self):
        preexisting = {
            'ValidatingAdmissionPolicyBinding::kubescape-c-test-policy-control-test-binding': {
                'apiVersion': 'admissionregistration.k8s.io/v1',
                'kind': 'ValidatingAdmissionPolicyBinding',
                'metadata': {'name': 'kubescape-c-test-policy-control-test-binding'},
            }
        }
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'pass'}]
        result, state = self.run_runner(tests, resources=preexisting)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('test-owned binding already exists', result.stdout)
        self.assertEqual(state['resources'], preexisting)

    def test_independent_cleanup_continues_on_delete_error(self):
        tests = [
            {
                'name': 'Resize pod with failing policy delete',
                'template': 'pod.yaml',
                'expected': 'pass',
                'resize': {
                    'field_change_list': [
                        'spec.containers.[0].resources.requests.cpu=300m',
                    ],
                },
            }
        ]
        result, state = self.run_runner(tests, FAIL_DELETE_TARGET='policy')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Cleanup failed for kubectl delete --ignore-not-found -f', result.stdout)
        # Only the test-owned policy should remain; binding, param, and Pod were still deleted.
        self.assertEqual(
            list(state['resources'].keys()),
            ['ValidatingAdmissionPolicy::kubescape-c-test-policy-control-test'],
        )
        self.assertEqual(state['namespaces'], [])

    def test_preflight_aborts_on_lookup_error_without_creating(self):
        preexisting = {
            'ValidatingAdmissionPolicy::kubescape-c-test-policy': {
                'apiVersion': 'admissionregistration.k8s.io/v1',
                'kind': 'ValidatingAdmissionPolicy',
                'metadata': {'name': 'kubescape-c-test-policy'},
            }
        }
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'pass'}]
        result, state = self.run_runner(
            tests, resources=preexisting, FAIL_GET_TARGET='policy'
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('could not confirm test-owned policy is absent', result.stdout)
        self.assertEqual(state['resources'], preexisting)
        self.assertEqual([c for c in state['calls'] if c[0] == 'create' and '-f' in c], [])
        self.assertEqual(state['namespaces'], [])

    def test_lost_create_response_is_reconciled_and_cleaned_up(self):
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'pass'}]
        result, state = self.run_runner(tests, LOST_CREATE_TARGET='params')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('lost response while creating test-owned parameters', result.stdout)
        # The committed parameter is still removed by ownership-checked cleanup.
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_foreign_object_created_after_preflight_is_not_deleted(self):
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'pass'}]
        result, state = self.run_runner(tests, FOREIGN_CREATE_TARGET='params')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('identity belongs to another owner', result.stdout)
        self.assertEqual(len(state['resources']), 1)
        foreign = next(iter(state['resources'].values()))
        self.assertEqual(
            foreign['metadata']['labels']['cel-admission-library.kubescape.io/test-run'],
            'someone-else',
        )
        self.assertEqual([c for c in state['calls'] if c[0] == 'delete' and '-f' in c], [])
        self.assertEqual(state['namespaces'], [])

    def test_replacement_after_our_create_is_not_deleted(self):
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'pass'}]
        result, state = self.run_runner(tests, REPLACE_ON_GET_TARGET='policy')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            list(state['resources'].keys()),
            ['ValidatingAdmissionPolicy::kubescape-c-test-policy-control-test'],
        )
        replacement = state['resources'][
            'ValidatingAdmissionPolicy::kubescape-c-test-policy-control-test'
        ]
        self.assertEqual(replacement['metadata']['uid'], 'replacement-uid')
        self.assertEqual(state['namespaces'], [])


if __name__ == '__main__':
    unittest.main()
