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
        deny_policy = os.environ.get('DENY_CONNECT_POLICY', '')
        if deny_policy:
            raw_path = flag_value('--raw')
            sys.stderr.write(
                f'Error from server: admission webhook denied the request: ValidatingAdmissionPolicy '
                f"'{deny_policy}' with binding '{deny_policy}-binding' denied request: test denial\n"
            )
            rc = 1
        else:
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
                    state['rv_counter'] = state.get('rv_counter', 0) + 1
                    stored.setdefault('metadata', {})['resourceVersion'] = str(state['rv_counter'])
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
    elif dry_run:
        deny_policy = os.environ.get('DENY_APPLY_POLICY', '')
        warn_policy = os.environ.get('WARN_APPLY_POLICY', '')
        if deny_policy and target and not target.endswith('policy-configuration-definition.yaml'):
            obj = yaml.safe_load(Path(target).read_text())
            kind = obj.get('kind', '')
            if kind not in ('ValidatingAdmissionPolicy', 'ValidatingAdmissionPolicyBinding', 'ControlConfiguration'):
                name = obj.get('metadata', {}).get('name', 'obj')
                deny_msg = os.environ.get('DENY_MESSAGE') or 'test denial'
                sys.stderr.write(
                    f'The {kind.lower()}s "{name}" is invalid: : ValidatingAdmissionPolicy '
                    f"'{deny_policy}' with binding '{deny_policy}-binding' denied request: {deny_msg}\n"
                )
                rc = 1
        if warn_policy and target and rc == 0 and not target.endswith('policy-configuration-definition.yaml'):
            obj = yaml.safe_load(Path(target).read_text())
            kind = obj.get('kind', '')
            if kind not in ('ValidatingAdmissionPolicy', 'ValidatingAdmissionPolicyBinding', 'ControlConfiguration'):
                name = obj.get('metadata', {}).get('name', 'obj')
                warn_msg = os.environ.get('WARN_MESSAGE') or 'test warning'
                sys.stderr.write(
                    f'Warning: Validation failed for ValidatingAdmissionPolicy '
                    f"'{warn_policy}' with binding '{warn_policy}-binding': {warn_msg}\n"
                )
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
elif cmd == '--dry-run=server':
    if os.environ.get('WARN_MESSAGE'):
        sys.stderr.write(
            "Warning: Validation failed for ValidatingAdmissionPolicy 'kubescape-c-test-policy' "
            "with binding 'kubescape-c-test-policy-binding': " + os.environ['WARN_MESSAGE'] + '\n'
        )
    elif os.environ.get('DENY_MESSAGE'):
        sys.stderr.write(
            "The pods \"test-pod\" is invalid: : ValidatingAdmissionPolicy 'kubescape-c-test-policy' "
            "with binding 'kubescape-c-test-policy-binding' denied request: " + os.environ['DENY_MESSAGE'] + '\n'
        )
        rc = 1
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
                # UID replacement test: keep our ownership label so only the UID
                # check can prevent deletion (label mismatch is covered separately).
                stored.setdefault('metadata', {})['uid'] = 'replacement-uid'
                state['rv_counter'] = state.get('rv_counter', 0) + 1
                stored.setdefault('metadata', {})['resourceVersion'] = str(state['rv_counter'])
            replace_after_read = os.environ.get('REPLACE_AFTER_VERIFY_TARGET', '')
            if replace_after_read and target_matches(replace_after_read, obj) and counts[key] >= 2:
                # Verification read sees our object; replacement happens before delete.
                print(json.dumps(stored))
                replaced = json.loads(json.dumps(stored))
                replaced.setdefault('metadata', {})['uid'] = 'replacement-uid'
                state['rv_counter'] = state.get('rv_counter', 0) + 1
                replaced.setdefault('metadata', {})['resourceVersion'] = str(state['rv_counter'])
                replaced.setdefault('metadata', {}).setdefault('labels', {})[OWNER_LABEL] = 'someone-else'
                state['resources'][key] = replaced
                rc = 0
                state_file.write_text(json.dumps(state))
                sys.exit(rc)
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
    if '--raw' in args:
        raw_path = flag_value('--raw')
        # Raw delete: /apis/<group>/<ver>/(namespaces/<ns>/)?<resource>/<name>
        # or /api/<ver>/...
        parts = raw_path.strip('/').split('/')
        name = parts[-1]
        resource = parts[-2]
        obj_ns = ''
        if 'namespaces' in parts:
            nsi = parts.index('namespaces')
            obj_ns = parts[nsi + 1]
        # resolve resource kind by scanning stored objects
        key = None
        obj = None
        for k, v in state['resources'].items():
            kind = v.get('kind', '')
            kname = v.get('metadata', {}).get('name', '')
            kns = v.get('metadata', {}).get('namespace', '')
            # crude plural match: kind lower + s/es
            plural = kind.lower() + ('es' if kind.lower().endswith('y') else 's')
            if kind.lower().endswith('y'):
                plural = kind.lower()[:-1] + 'ies'
            # also handle common k8s plurals
            alt = kind.lower() + 's'
            if kname == name and kns == obj_ns and resource in (plural, alt, kind.lower()):
                key, obj = k, v
                break
        if obj is None:
            # try looser match by name/ns
            for k, v in state['resources'].items():
                kname = v.get('metadata', {}).get('name', '')
                kns = v.get('metadata', {}).get('namespace', '')
                if kname == name and kns == obj_ns:
                    key, obj = k, v
                    break
        body = None
        if '-f' in args:
            body_path = flag_value('-f')
            if body_path == '-':
                body = json.loads(sys.stdin.read() or '{}')
            else:
                body = json.loads(Path(body_path).read_text())
        bump_rv = os.environ.get('BUMP_RV_ON_DELETE_TARGET', '')
        if bump_rv and obj is not None and target_matches(bump_rv, obj):
            # Simulate same-object metadata change after verification read.
            state['bump_count'] = state.get('bump_count', 0) + 1
            if state['bump_count'] == 1:
                state['rv_counter'] = state.get('rv_counter', 0) + 1
                obj.setdefault('metadata', {})['resourceVersion'] = str(state['rv_counter'])
                state['resources'][key] = obj
        if obj is None:
            if not ignore_not_found:
                sys.stderr.write(f'Error from server (NotFound): "{name}" not found\n')
                rc = 1
        else:
            pre = (body or {}).get('preconditions', {})
            uid = pre.get('uid')
            rv = pre.get('resourceVersion')
            meta = obj.get('metadata', {})
            if uid and meta.get('uid') != uid:
                sys.stderr.write(f'Error from server (Conflict): uid precondition failed for {name}\n')
                rc = 1
            elif rv and str(meta.get('resourceVersion')) != str(rv):
                sys.stderr.write(f'Error from server (Conflict): resourceVersion precondition failed for {name}\n')
                rc = 1
            elif fail_target and (fail_target == 'policy' and obj.get('kind') == 'ValidatingAdmissionPolicy' or target_matches(fail_target, obj) or name.endswith(fail_target)):
                sys.stderr.write(f'error: simulated delete failure for {name}\n')
                rc = 1
            else:
                del state['resources'][key]
    else:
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
elif cmd == 'api-resources':
    # Return enough columns for the runner's resolver.
    group = ''
    for a in args:
        if a.startswith('--api-group='):
            group = a[len('--api-group='):]
    if group == 'admissionregistration.k8s.io':
        print('validatingadmissionpolicies                  admissionregistration.k8s.io/v1   false   ValidatingAdmissionPolicy')
        print('validatingadmissionpolicybindings           admissionregistration.k8s.io/v1   false   ValidatingAdmissionPolicyBinding')
    elif group == 'kubescape.io':
        print('controlconfigurations                        kubescape.io/v1                   false   ControlConfiguration')
    else:
        print('configmaps                                   v1                                true    ConfigMap')
        print('pods                                         v1                                true    Pod')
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
        self.assertIn('denied by', result.stdout)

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

    def test_expected_deny_release_policy_denial_is_inconclusive(self):
        # Release policy and test-owned policy can both match; a release-only
        # denial does not prove the candidate would deny.
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'fail'}]
        result, state = self.run_runner(
            tests,
            DENY_APPLY_POLICY='kubescape-c-test-policy',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('candidate not verified', result.stdout)
        self.assertIn('denied by installed policy', result.stdout)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_expected_pass_release_policy_denial_is_inconclusive(self):
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'pass'}]
        result, state = self.run_runner(
            tests,
            DENY_APPLY_POLICY='kubescape-c-test-policy',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('candidate not verified', result.stdout)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_prefix_collision_policy_name_does_not_match_release(self):
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'fail'}]
        result, state = self.run_runner(
            tests,
            DENY_APPLY_POLICY='kubescape-c-test-policy-other',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('denial from another policy', result.stdout)
        self.assertNotIn('candidate not verified', result.stdout)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_prefix_collision_policy_name_does_not_match_candidate(self):
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'fail'}]
        result, state = self.run_runner(
            tests,
            DENY_APPLY_POLICY='kubescape-c-test-policy-control-test-other',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('denial from another policy', result.stdout)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_release_policy_warning_is_inconclusive(self):
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'warn'}]
        result, state = self.run_runner(
            tests,
            WARN_APPLY_POLICY='kubescape-c-test-policy',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('candidate not verified', result.stdout)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_prefix_collision_warning_does_not_match(self):
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'warn'}]
        result, state = self.run_runner(
            tests,
            WARN_APPLY_POLICY='kubescape-c-test-policy-other',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('warning from', result.stdout)
        self.assertNotIn('candidate not verified', result.stdout)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_connect_release_policy_denial_is_inconclusive_for_fail_expectation(self):
        tests = [{
            'name': 'Exec denied by release policy only',
            'template': 'pod.yaml',
            'expected': 'fail',
            'field_change_list': [
                "spec.containers[0].image=nginx",
                "spec.containers[0].name=test"
            ],
            'connect': 'exec',
        }]
        result, state = self.run_runner(
            tests,
            DENY_CONNECT_POLICY='kubescape-c-test-policy',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('candidate not verified', result.stdout)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_connect_release_policy_denial_is_inconclusive_for_pass_expectation(self):
        tests = [{
            'name': 'Exec denied by release policy only',
            'template': 'pod.yaml',
            'expected': 'pass',
            'field_change_list': [
                "spec.containers[0].image=nginx",
                "spec.containers[0].name=test"
            ],
            'connect': 'exec',
        }]
        result, state = self.run_runner(
            tests,
            DENY_CONNECT_POLICY='kubescape-c-test-policy',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('candidate not verified', result.stdout)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_connect_candidate_denial_still_passes_fail_expectation(self):
        tests = [{
            'name': 'Exec denied by candidate',
            'template': 'pod.yaml',
            'expected': 'fail',
            'field_change_list': [
                "spec.containers[0].image=nginx",
                "spec.containers[0].name=test"
            ],
            'connect': 'exec',
        }]
        result, state = self.run_runner(
            tests,
            DENY_CONNECT_POLICY='kubescape-c-test-policy-control-test',
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_same_owned_object_rv_conflict_is_retried_and_cleaned(self):
        # Same UID, changed resourceVersion: cleanup should re-read and retry.
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'pass'}]
        result, state = self.run_runner(
            tests,
            BUMP_RV_ON_DELETE_TARGET='policy',
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def test_expected_deny_still_fails_on_unrelated_error(self):
        tests = [{'name': 'Dry run test', 'template': 'pod.yaml', 'expected': 'fail'}]
        result, state = self.run_runner(
            tests,
            DENY_APPLY_POLICY='some-other-policy',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('denial from', result.stdout)
        self.assertIn('some-other-policy', result.stdout)
        self.assertEqual(state['resources'], {})
        self.assertEqual(state['namespaces'], [])

    def run_expected_message(self, expected, expected_message, **extra_env):
        result, _ = self.run_runner([{
            'name': 'Message test',
            'template': 'pod.yaml',
            'expected': expected,
            'expected_message': expected_message,
        }], **extra_env)
        return result

    def test_expected_message_matches_warning_or_denial(self):
        for expected, variable, policy_env in (
            ('warn', 'WARN_MESSAGE', 'WARN_APPLY_POLICY'),
            ('fail', 'DENY_MESSAGE', 'DENY_APPLY_POLICY'),
        ):
            with self.subTest(expected=expected):
                result = self.run_expected_message(
                    expected,
                    'the flag is not set',
                    **{
                        variable: 'the flag is not set; set it',
                        policy_env: 'kubescape-c-test-policy-control-test',
                    },
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_expected_message_rejects_another_message_of_the_policy(self):
        for expected, variable, policy_env in (
            ('warn', 'WARN_MESSAGE', 'WARN_APPLY_POLICY'),
            ('fail', 'DENY_MESSAGE', 'DENY_APPLY_POLICY'),
        ):
            with self.subTest(expected=expected):
                result = self.run_expected_message(
                    expected,
                    'the flag is not set',
                    **{
                        variable: 'the flag is set; check it',
                        policy_env: 'kubescape-c-test-policy-control-test',
                    },
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('expected the message "the flag is not set" but got a different one', result.stdout)

    def test_expected_message_cannot_be_used_with_pass(self):
        result = self.run_expected_message('pass', 'the flag is not set')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('expected_message needs "expected" to be "fail" or "warn"', result.stdout)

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
        self.assertIn('Cleanup failed for policy:', result.stdout)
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



    def test_replacement_between_verification_and_delete_is_not_deleted(self):
        # Verification GET sees our object, but it is replaced before DELETE.
        # The DELETE must carry our UID precondition so Kubernetes refuses it.
        tests = [
            {
                'name': 'Dry run test',
                'template': 'pod.yaml',
                'expected': 'pass',
            }
        ]
        result, state = self.run_runner(
            tests,
            REPLACE_AFTER_VERIFY_TARGET='policy',
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('object changed before delete', result.stdout + result.stderr)

        policy_name = 'kubescape-c-test-policy-control-test'
        policy_key = f'ValidatingAdmissionPolicy::{policy_name}'
        self.assertIn(policy_key, state['resources'])
        resources = {k.split(':')[-1]: v for k, v in state['resources'].items()}
        self.assertEqual(resources[policy_name]['metadata'].get('uid'), 'replacement-uid')
        self.assertEqual(
            resources[policy_name]['metadata'].get('labels', {}).get('cel-admission-library.kubescape.io/test-run'),
            'someone-else',
        )
        self.assertEqual(state['namespaces'], [])

    def _load_classifier_helpers(self):
        import ast, re, time as time_mod
        src_path = Path(__file__).with_name('run-control-tests.py')
        tree = ast.parse(src_path.read_text(encoding='utf-8'), filename=str(src_path))
        wanted = {
            'is_vap_denial',
            'vap_denial_name',
            'vap_denied_by',
            'vap_warning_names',
            'vap_warning_name',
            'vap_denial_diagnostic',
            'vap_warning_diagnostic',
            '_is_ours',
            'wait_for_owned_uid_gone',
        }
        nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
        ns = {
            're': re,
            'os': os,
            'time': time_mod,
            'OWNER_LABEL': 'cel-admission-library.kubescape.io/test-run',
            'colored': lambda s, *_: s,
        }
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(src_path), 'exec'), ns)
        return ns

    def test_expected_message_ignores_installed_policy_warning_for_candidate_warn(self):
        helpers = self._load_classifier_helpers()
        stderr = (
            "Warning: Validation failed for ValidatingAdmissionPolicy 'kubescape-c-test-policy' "
            "with binding 'kubescape-c-test-policy-binding': expected text\n"
            "Warning: Validation failed for ValidatingAdmissionPolicy 'kubescape-c-test-policy-control-test' "
            "with binding 'kubescape-c-test-policy-control-test-binding': wrong message\n"
        )
        candidate_diag = helpers['vap_warning_diagnostic'](stderr, 'kubescape-c-test-policy-control-test')
        self.assertIn('wrong message', candidate_diag)
        self.assertNotIn('expected text', candidate_diag)

    def test_expected_message_ignores_installed_policy_warning_for_candidate_denial(self):
        helpers = self._load_classifier_helpers()
        stderr = (
            "Warning: Validation failed for ValidatingAdmissionPolicy 'kubescape-c-test-policy' "
            "with binding 'kubescape-c-test-policy-binding': expected text\n"
            "The pods \"test\" is invalid: : ValidatingAdmissionPolicy 'kubescape-c-test-policy-control-test' "
            "with binding 'kubescape-c-test-policy-control-test-binding' denied request: wrong message\n"
        )
        candidate_diag = helpers['vap_denial_diagnostic'](stderr, 'kubescape-c-test-policy-control-test')
        self.assertIn('wrong message', candidate_diag)
        self.assertNotIn('expected text', candidate_diag)

    def test_cleanup_wait_fails_when_owned_uid_remains(self):
        helpers = self._load_classifier_helpers()
        helpers['read_test_object'] = lambda _m: {
            'metadata': {
                'uid': 'owned-uid',
                'labels': {'cel-admission-library.kubescape.io/test-run': 'run-1'},
            }
        }
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok = helpers['wait_for_owned_uid_gone']('policy', 'policy.yaml', 'run-1', 'owned-uid', timeout=0.05, interval=0.01)
        self.assertFalse(ok)
        self.assertIn('still exists after delete', buf.getvalue())

    def test_warning_containing_denied_request_is_not_treated_as_denial(self):
        helpers = self._load_classifier_helpers()
        stderr = (
            "Warning: Validation failed for ValidatingAdmissionPolicy 'kubescape-c-test-policy-control-test' "
            "with binding 'kubescape-c-test-policy-control-test-binding': denied request in message text\n"
        )
        self.assertIsNone(helpers['vap_denial_name'](stderr))
        self.assertEqual(helpers['vap_denial_diagnostic'](stderr, 'kubescape-c-test-policy-control-test'), '')

    def test_cleanup_wait_succeeds_when_successor_replaces_owned_uid(self):
        helpers = self._load_classifier_helpers()
        calls = {'n': 0}
        def fake_read(_m):
            calls['n'] += 1
            if calls['n'] == 1:
                return {
                    'metadata': {
                        'uid': 'owned-uid',
                        'labels': {'cel-admission-library.kubescape.io/test-run': 'run-1'},
                    }
                }
            return {
                'metadata': {
                    'uid': 'successor-uid',
                    'labels': {'cel-admission-library.kubescape.io/test-run': 'run-2'},
                }
            }
        helpers['read_test_object'] = fake_read
        ok = helpers['wait_for_owned_uid_gone']('policy', 'policy.yaml', 'run-1', 'owned-uid', timeout=0.5, interval=0.01)
        self.assertTrue(ok)
        self.assertGreaterEqual(calls['n'], 2)

    def test_warning_from_release_then_denial_from_candidate(self):
        # A warning line from the installed release policy followed by a denial
        # line from the candidate must attribute the denial to the candidate.
        helpers = self._load_classifier_helpers()

        stderr = (
            "Warning: Validation failed for ValidatingAdmissionPolicy 'kubescape-c-test-policy' "
            "with binding 'kubescape-c-test-policy-binding': warning\n"
            "The pods \"test\" is invalid: : ValidatingAdmissionPolicy 'kubescape-c-test-policy-control-test' "
            "with binding 'kubescape-c-test-policy-control-test-binding' denied request: denied\n"
        )
        self.assertEqual(helpers['vap_denial_name'](stderr), 'kubescape-c-test-policy-control-test')

        # Fallback path when stderr lacks the exact quoted denial template:
        # ignore warning lines when extracting the denying policy name.
        fallback_stderr = (
            "Warning: kubescape-c-test-policy emitted warning\n"
            "Error from server (Forbidden): pods \"test\" is forbidden: "
            "validatingadmissionpolicy kubescape-c-test-policy-control-test\n"
        )
        self.assertEqual(helpers['vap_denial_name'](fallback_stderr), 'kubescape-c-test-policy-control-test')

    def test_warning_names_in_both_orders(self):
        helpers = self._load_classifier_helpers()

        release_warn = (
            "Warning: Validation failed for ValidatingAdmissionPolicy 'kubescape-c-test-policy' "
            "with binding 'kubescape-c-test-policy-binding': warning"
        )
        candidate_warn = (
            "Warning: Validation failed for ValidatingAdmissionPolicy 'kubescape-c-test-policy-control-test' "
            "with binding 'kubescape-c-test-policy-control-test-binding': warning"
        )
        both_release_first = release_warn + "\n" + candidate_warn + "\n"
        both_candidate_first = candidate_warn + "\n" + release_warn + "\n"

        self.assertIn('kubescape-c-test-policy-control-test', helpers['vap_warning_names'](both_release_first))
        self.assertIn('kubescape-c-test-policy', helpers['vap_warning_names'](both_release_first))
        self.assertIn('kubescape-c-test-policy-control-test', helpers['vap_warning_names'](both_candidate_first))
        self.assertIn('kubescape-c-test-policy', helpers['vap_warning_names'](both_candidate_first))


if __name__ == '__main__':
    unittest.main()
