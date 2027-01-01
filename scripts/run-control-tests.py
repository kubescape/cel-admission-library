import json, yaml
import re
import subprocess
import os
import sys
import time
import tempfile
import uuid
from termcolor import colored


SCRIPTS_DIR = os.path.join('..', '..', 'scripts')
TEST_RESOURCES_DIR = os.path.join('..', '..', 'test-resources')
CONFIGURATION_DIR = os.path.join('..', '..', 'configuration')

# Tests use their own policy identity so a control installed in the cluster is
# never overwritten by the test apply or removed by the test cleanup.
TEST_POLICY_SUFFIX = '-control-test'

# Query parameters for tests that send a CONNECT request to a Pod subresource
# ("connect": "exec" in tests.json) instead of applying the test object.
CONNECT_QUERIES = {
    'attach': 'stdout=true',
    'exec': 'command=true&stdout=true',
    'portforward': 'ports=8086',
}

DONT_CLEANUP = False
if len(sys.argv) > 1:
    if '--dont-cleanup' in sys.argv or '-d' in sys.argv:
        DONT_CLEANUP = True

# Get the name of the python executable
python_executable = 'python3'
try:
    subprocess.check_call([python_executable, '--version'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
except:
    python_executable = 'python'


# check access to scripts folder
if not os.path.exists(SCRIPTS_DIR):
    raise Exception('Scripts folder not found')
# check access to test-resources folder
if not os.path.exists(TEST_RESOURCES_DIR):
    raise Exception('Test resources folder not found')

# Every identity used by a run carries this marker. Creation is create-only so a
# resource that appears after preflight is never overwritten, and cleanup checks
# the marker and UID so it never removes a foreign object or a later successor.
OWNER_LABEL = 'cel-admission-library.kubescape.io/test-run'


def confirmed_absent(label, manifest):
    """Abort unless kubectl positively confirms the test-owned identity is absent."""
    proc = subprocess.run(
        ['kubectl', 'get', '--ignore-not-found', '-o', 'name', '-f', manifest],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise Exception(
            'could not confirm test-owned ' + label + ' is absent: '
            + (proc.stderr or proc.stdout).strip()
        )
    if proc.stdout.strip():
        raise Exception('test-owned ' + label + ' already exists; refusing to overwrite it')


def read_test_object(manifest):
    """Return the live object, {} when confirmed absent, or None on lookup error."""
    proc = subprocess.run(
        ['kubectl', 'get', '--ignore-not-found', '-o', 'json', '-f', manifest],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        return None
    output = proc.stdout.strip()
    return json.loads(output) if output else {}


def create_test_object(label, manifest, run_id):
    """Create-only write; reconcile an ambiguous response against our marker.

    Returns (uid, error). When error is set the write may still have committed;
    the returned marker is enough for cleanup to decide whether it is ours.
    """
    proc = subprocess.run(['kubectl', 'create', '-f', manifest], capture_output=True, text=True)
    obj = read_test_object(manifest)
    message = (proc.stderr or proc.stdout).strip()
    if obj is None:
        return '', 'failed to create test-owned ' + label + ': ' + (message or 'unknown error') + ' (ownership lookup failed)'
    if not obj:
        return '', 'failed to create test-owned ' + label + ': ' + (message or 'object not found after create')
    metadata = obj.get('metadata', {})
    if metadata.get('labels', {}).get(OWNER_LABEL) != run_id:
        return '', 'failed to create test-owned ' + label + ': identity belongs to another owner: ' + message
    uid = metadata.get('uid', '')
    if proc.returncode != 0:
        # The API committed the write but kubectl lost the response. Report the
        # error while keeping this instance eligible for ownership-checked cleanup.
        return uid, 'lost response while creating test-owned ' + label + ': ' + message
    return uid, ''


def resource_delete_path(obj):
    """Return the raw API path for deleting this object."""
    api_version = obj['apiVersion']
    kind = obj['kind']
    name = obj['metadata']['name']
    namespace = obj['metadata'].get('namespace')
    if '/' in api_version:
        group, version = api_version.split('/', 1)
        prefix = '/apis/' + group + '/' + version
    else:
        prefix = '/api/' + api_version

    plurals = {
        'ValidatingAdmissionPolicy': 'validatingadmissionpolicies',
        'ValidatingAdmissionPolicyBinding': 'validatingadmissionpolicybindings',
        'ControlConfiguration': 'controlconfigurations',
    }
    resource = plurals.get(kind)
    if not resource:
        lower = kind.lower()
        resource = lower[:-1] + 'ies' if lower.endswith('y') else lower + 's'

    if namespace:
        return prefix + '/namespaces/' + namespace + '/' + resource + '/' + name
    return prefix + '/' + resource + '/' + name


def kubectl_raw_delete(path, body):
    """DELETE a raw API path with a JSON body (for preconditions)."""
    # Try kubectl raw delete form first (works with mock; real kubectl may not support it).
    proc = subprocess.run(
        ['kubectl', 'delete', '--raw', path, '-f', '-'],
        input=json.dumps(body), capture_output=True, text=True,
    )
    if proc.returncode == 0:
        return 0, proc.stdout, proc.stderr
    err = (proc.stderr or proc.stdout).lower()
    if not ('unknown flag' in err or 'unknown shorthand' in err or 'raw must be' in err or 'unknown command' in err):
        return proc.returncode, proc.stdout, proc.stderr
    # Fallback: kubectl proxy + curl for clusters where kubectl delete has no raw+body support.
    proxy = subprocess.Popen(
        ['kubectl', 'proxy', '--port=0', '--address=127.0.0.1'],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        port_line = proxy.stdout.readline()
        import re as _re
        m = _re.search(r'127\.0\.0\.1:(\d+)', port_line)
        if not m:
            return 1, '', 'kubectl proxy did not report port: ' + (port_line or '').strip()
        url = 'http://127.0.0.1:' + m.group(1) + path
        curl = subprocess.run(
            ['curl', '-sS', '-o', '-', '-w', '\n__HTTP:%{http_code}__',
             '-X', 'DELETE', '-H', 'Content-Type: application/json',
             '--data', json.dumps(body), url],
            capture_output=True, text=True,
        )
        out = curl.stdout or ''
        marker = '\n__HTTP:'
        if marker in out:
            body_out, code = out.rsplit(marker, 1)
            code = code.strip().rstrip('_')
        else:
            body_out, code = out, '0'
        if code in ('200', '202', '404'):
            return 0, body_out, ''
        return 1, body_out, 'http ' + code + ': ' + body_out
    finally:
        proxy.terminate()
        try:
            proxy.wait(timeout=2)
        except Exception:
            proxy.kill()


def _is_ours(metadata, run_id, uid):
    if metadata.get('labels', {}).get(OWNER_LABEL) != run_id:
        return False, 'foreign owner'
    if uid and metadata.get('uid') != uid:
        return False, 'different uid'
    return True, ''


def wait_for_owned_uid_gone(label, manifest, run_id, uid, timeout=None, interval=0.1):
    """Poll until the deleted owned UID is gone or replaced by a successor."""
    if timeout is None:
        try:
            timeout = float(os.environ.get('DELETE_WAIT_TIMEOUT', '10'))
        except ValueError:
            timeout = 10.0
    deadline = time.monotonic() + max(timeout, 0.0)
    target_uid = uid
    while True:
        obj = read_test_object(manifest)
        if obj is not None:
            if not obj:
                return True
            metadata = obj.get('metadata', {})
            ours, _ = _is_ours(metadata, run_id, target_uid)
            if not ours:
                return True  # successor replaced our UID; leave it untouched
        if time.monotonic() >= deadline:
            if obj is None:
                print(colored('Cleanup failed for ' + label + ': could not confirm owned UID disappeared after delete', 'red'))
            else:
                print(colored('Cleanup failed for ' + label + ': owned object with UID ' + str(target_uid) + ' still exists after delete', 'red'))
            return False
        time.sleep(min(interval, max(deadline - time.monotonic(), 0.0)))


def cleanup_owned_resource(label, manifest, run_id, uid):
    """Delete only this run's instance. Returns False when cleanup could not be verified."""
    obj = read_test_object(manifest)
    if obj is None:
        print(colored('Cleanup failed for ' + label + ': ownership lookup failed', 'red'))
        return False
    if not obj:
        return True
    metadata = obj.get('metadata', {})
    ours, reason = _is_ours(metadata, run_id, uid)
    if not ours:
        return True  # foreign object or successor; leave it untouched
    verified_uid = uid or metadata.get('uid')

    for attempt in range(3):
        body = {'preconditions': {'uid': metadata.get('uid')}}
        resource_version = metadata.get('resourceVersion')
        if resource_version:
            body['preconditions']['resourceVersion'] = resource_version
        try:
            path = resource_delete_path(obj)
        except Exception as e:
            print(colored('Cleanup failed for ' + label + ': ' + str(e), 'red'))
            return False
        rc, stdout, stderr = kubectl_raw_delete(path, body)
        if rc == 0:
            return wait_for_owned_uid_gone(label, manifest, run_id, verified_uid)
        msg = (stderr or stdout).strip()
        low = msg.lower()
        # Object already gone.
        if 'notfound' in low or 'not found' in low or '"code":404' in low:
            return True
        # A precondition conflict can mean a successor replaced it, or the same
        # owned object changed (e.g. annotation update). Re-read before deciding.
        if 'precondition' in low or 'conflict' in low or '"code":409' in low or ('uid' in low and 'match' in low):
            obj = read_test_object(manifest)
            if obj is None:
                print(colored('Cleanup failed for ' + label + ': ownership lookup failed after delete conflict', 'red'))
                return False
            if not obj:
                return True
            metadata = obj.get('metadata', {})
            ours, reason = _is_ours(metadata, run_id, verified_uid)
            if not ours:
                print(colored('Cleanup skipped for ' + label + ': object changed before delete (' + reason + ')', 'yellow'))
                return True
            # Same owned UID, newer resourceVersion: retry with refreshed preconditions.
            continue
        print(colored('Cleanup failed for ' + label + ': ' + msg, 'red'))
        return False

    print(colored('Cleanup failed for ' + label + ': delete precondition conflict persisted for owned object', 'red'))
    return False




def is_vap_denial(stderr):
    low = stderr.lower()
    return ('denied request' in low) or ('is forbidden' in low and 'validatingadmissionpolicy' in low)


def vap_denial_name(stderr):
    # Match strictly within a single non-warning line so a warning line (even
    # one whose message mentions "denied request") cannot be misread as a denial.
    non_warning = '\n'.join(
        line for line in (stderr or '').splitlines()
        if not line.lstrip().lower().startswith('warning:')
    )
    m = re.search(r"ValidatingAdmissionPolicy '([^']+)'[^\r\n]*denied request", non_warning)
    if m:
        return m.group(1)
    if not is_vap_denial(non_warning):
        return None
    # Fallback to an explicit policy-name token only on non-warning denial lines.
    for line in non_warning.splitlines():
        low = line.lower()
        if 'denied request' in low or ('is forbidden' in low and 'validatingadmissionpolicy' in low):
            m = re.search(r"\b(kubescape-c-[0-9a-z-]+)\b", line)
            if m:
                return m.group(1)
    return None


def vap_denied_by(stderr, name):
    return vap_denial_name(stderr) == name


def vap_warning_names(stderr):
    names = re.findall(r"Validation failed for ValidatingAdmissionPolicy '([^']+)'", stderr)
    if names:
        return names
    if 'warning' not in stderr.lower():
        return []
    warning_lines = [line for line in stderr.splitlines() if 'warning' in line.lower()]
    return re.findall(r"\b(kubescape-c-[0-9a-z-]+)\b", '\n'.join(warning_lines))


def vap_warning_name(stderr):
    names = vap_warning_names(stderr)
    return names[0] if names else None


def vap_denial_diagnostic(stderr, policy_name):
    """Return the denial line(s) emitted specifically by policy_name."""
    non_warning = '\n'.join(
        line for line in (stderr or '').splitlines()
        if not line.lstrip().lower().startswith('warning:')
    )
    exact_re = re.compile(
        r"ValidatingAdmissionPolicy '" + re.escape(policy_name) + r"'[^\r\n]*denied request[^\r\n]*"
    )
    matches = exact_re.findall(non_warning)
    if matches:
        return '\n'.join(matches)
    token_re = re.compile(r'\b' + re.escape(policy_name) + r'\b')
    lines = []
    for line in non_warning.splitlines():
        low = line.lower()
        if ('denied request' in low or ('is forbidden' in low and 'validatingadmissionpolicy' in low)) and token_re.search(line):
            lines.append(line)
    return '\n'.join(lines)


def vap_warning_diagnostic(stderr, policy_name):
    """Return the warning line(s) emitted specifically by policy_name."""
    exact_re = re.compile(
        r"Validation failed for ValidatingAdmissionPolicy '" + re.escape(policy_name) + r"'[^\r\n]*"
    )
    matches = exact_re.findall(stderr or '')
    if matches:
        return '\n'.join(matches)
    token_re = re.compile(r'\b' + re.escape(policy_name) + r'\b')
    lines = [
        line for line in (stderr or '').splitlines()
        if 'warning' in line.lower() and token_re.search(line)
    ]
    return '\n'.join(lines)


def classify_result(proc, policy_name, release_policy_name):
    stderr = proc.stderr or ''
    denied_by = vap_denial_name(stderr)
    if denied_by == policy_name:
        return 'denied_candidate'
    if denied_by == release_policy_name:
        return 'denied_release'
    if denied_by:
        return 'denied_other'
    if proc.returncode == 0:
        return 0
    return 'error'


def classify_connect_result(proc, policy_name, release_policy_name):
    stderr = proc.stderr or ''
    denied_by = vap_denial_name(stderr)
    if denied_by == policy_name:
        return 'denied_candidate'
    if denied_by == release_policy_name:
        return 'denied_release'
    if denied_by:
        return 'denied_other'
    # Post-admission connect/runtime failure is not an admission denial.
    return 0
# Open tests.json file and read it into a variable
with open('tests.json', 'r') as f:
    tests = json.load(f)

# Create a test namespace
subprocess.check_call(['kubectl', 'create', 'namespace','test-namespace'])

try:
    # Apply the configuraton CRD
    subprocess.check_call(['kubectl', 'apply', '-f', os.path.join(CONFIGURATION_DIR, 'policy-configuration-definition.yaml')])

    # Open policy yaml
    with open(os.path.join('policy.yaml'), 'r') as f:
        policy = yaml.load(f, Loader=yaml.FullLoader)
    release_policy_name = policy['metadata']['name']
    policy_name = release_policy_name + TEST_POLICY_SUFFIX

    # Test result variable
    all_tests_passed = True

    # One ownership marker per run; cleanup only removes objects carrying it.
    run_id = uuid.uuid4().hex

    # Loop through the tests
    for test in tests:
        name = test['name']
        template = test['template']
        field_change_list = test['field_change_list'] if 'field_change_list' in test else []
        expected = test['expected']
        expected_message = test.get('expected_message')
        binding_template = test['binding_template'] if 'binding_template' in test else 'policy-binding.yaml'
        param_template = test['param_template'] if 'param_template' in test else 'default-control-configuration.yaml'
        connect = test.get('connect')
        resize = test.get('resize')
        job_from_cronjob = test.get('job_from_cronjob', False)
        if resize is not None and not isinstance(resize, dict):
            raise Exception('resize must be an object with field_change_list and optionally template')
        if sum(bool(mode) for mode in (connect, resize, job_from_cronjob)) > 1:
            raise Exception('a test can use only one of connect, resize and job_from_cronjob')
        creates_object = bool(connect or resize or job_from_cronjob)
        namespace_args = ['-n', 'test-namespace'] if creates_object else []

        print('-'*120)
        print('Running test: ' + name)

        test_object_yaml = None
        test_policy_file_name = None
        policy_bind_temp_file_name = None
        param_file_name = None
        resize_object_yaml = None
        patch_file = None
        owned = {}
        object_existed = False
        object_apply_attempted = False
        test_passed = False

        try:
            # Generate temporary file name for the output file with tempfile
            with tempfile.NamedTemporaryFile() as temp_file:
                test_object_yaml = temp_file.name

            # Run the change yaml field script
            if len(field_change_list) > 0:
                print('Changing fields: ' + str(field_change_list))
                subprocess.check_call([python_executable, os.path.join(SCRIPTS_DIR, 'change-yaml-field.py'), '-i', os.path.join(TEST_RESOURCES_DIR, template), '-o', test_object_yaml] + field_change_list)
            else:
                subprocess.check_call(['cp', os.path.join(TEST_RESOURCES_DIR, template), test_object_yaml])
            print('Generated test object: ' + test_object_yaml)

            # Generate a test-owned copy of the policy. Applying or deleting this
            # file must never touch the release policy with the original name.
            with tempfile.NamedTemporaryFile() as temp_file:
                test_policy_file_name = temp_file.name
            subprocess.check_call([python_executable, os.path.join(SCRIPTS_DIR, 'change-yaml-field.py'), '-i', 'policy.yaml', '-o', test_policy_file_name, 'metadata.name=' + policy_name])
            print('Generated test-owned policy: ' + test_policy_file_name)

            # Generate temporary file name for the binding file with tempfile
            with tempfile.NamedTemporaryFile() as temp_file:
                policy_bind_temp_file_name = temp_file.name
            # Create the policy binding file
            policy_bind_change_list = ['spec.policyName=' + policy_name, 'metadata.name=' + policy_name + '-binding']
            if not test.get('omit_param_ref', False):
                policy_bind_change_list.append('spec.paramRef.name=' + policy_name + '-params')
            subprocess.check_call([python_executable, os.path.join(SCRIPTS_DIR, 'change-yaml-field.py'), '-i', os.path.join(TEST_RESOURCES_DIR, binding_template), '-o', policy_bind_temp_file_name] + policy_bind_change_list)
            print('Generated policy binding: ' + policy_bind_temp_file_name)

            # Create parameter file
            with tempfile.NamedTemporaryFile() as temp_file:
                param_file_name = temp_file.name
            param_file_change_list = ['metadata.name=' + policy_name + '-params']
            subprocess.check_call([python_executable, os.path.join(SCRIPTS_DIR, 'change-yaml-field.py'), '-i', os.path.join(TEST_RESOURCES_DIR, param_template), '-o', param_file_name] + param_file_change_list)
            print('Generated parameter file: ' + param_file_name)

            # Mark every generated identity with this run's ownership label so
            # cleanup can tell our instances apart from anything at the same name.
            manifests = {
                'policy': test_policy_file_name,
                'binding': policy_bind_temp_file_name,
                'parameters': param_file_name,
            }
            for manifest in manifests.values():
                with open(manifest, 'r') as f:
                    obj = yaml.load(f, Loader=yaml.FullLoader)
                metadata = obj.setdefault('metadata', {})
                labels = metadata.get('labels')
                if labels is None:
                    labels = {}
                labels[OWNER_LABEL] = run_id
                metadata['labels'] = labels
                with open(manifest, 'w') as f:
                    yaml.dump(obj, f)

            # Abort on any lookup error and refuse any identity that exists. Only
            # a positively confirmed absence allows the writes below to proceed.
            for label, manifest in manifests.items():
                confirmed_absent(label, manifest)

            # Create-only: if another client takes a name after preflight the
            # write fails instead of overwriting it. Record ownership before
            # raising so even a lost response remains cleanup-eligible.
            for label in ('parameters', 'binding', 'policy'):
                manifest = manifests[label]
                # Register before create so an interrupt/exception during create
                # or read-back still triggers ownership-checked cleanup.
                owned[label] = (manifest, None)
                uid, error = create_test_object(label, manifest, run_id)
                owned[label] = (manifest, uid)
                if error:
                    raise Exception(error)

            time.sleep(1)

            # Only connect, resize and job_from_cronjob tests create a live object
            # in test-namespace; the others apply with --dry-run=server. Preserve
            # any object that already existed in the cluster before this test ran.
            object_existed = creates_object and subprocess.call(
                ['kubectl', 'get'] + namespace_args + ['-f', test_object_yaml],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            ) == 0

            if connect:
                # CONNECT requests (pods/exec, pods/attach, pods/portforward) can't
                # be dry-run: create the Pod in the test namespace and send the
                # request to its subresource. Without a running container the
                # request still fails after admission, so only the policy decision
                # counts: the request is denied when the error names the policy.
                if connect not in CONNECT_QUERIES:
                    raise Exception('unsupported connect subresource "' + str(connect) + '"')
                with open(test_object_yaml, 'r') as f:
                    pod_name = yaml.load(f, Loader=yaml.FullLoader)['metadata']['name']
                # A new namespace gets its default ServiceAccount a moment after
                # creation, and Pod admission rejects the Pod until it exists.
                object_apply_attempted = True
                for attempt in range(30):
                    if subprocess.call(['kubectl', 'apply'] + namespace_args + ['-f', test_object_yaml]) == 0:
                        break
                    time.sleep(1)
                else:
                    raise Exception('could not create ' + pod_name + ' in test-namespace')
                path = '/api/v1/namespaces/test-namespace/pods/' + pod_name + '/' + connect + '?' + CONNECT_QUERIES[connect]
                proc = subprocess.run(
                    ['kubectl', 'create', '--raw', path, '-f', os.devnull, '--request-timeout=30s'],
                    capture_output=True, text=True
                )
                # Classify admission outcome. A post-admission connection/runtime
                # error is not a policy denial and must keep the old "not denied"
                # meaning for CONNECT tests.
                result = classify_connect_result(proc, policy_name, release_policy_name)
            elif resize:
                # In-place resize goes through the pods/resize subresource: the Pod
                # has to exist first, and only its container resources may change.
                # Create the Pod from the test object, then PATCH the resources of
                # the object built from the resize template onto that subresource.
                with open(test_object_yaml, 'r') as f:
                    pod_name = yaml.load(f, Loader=yaml.FullLoader)['metadata']['name']
                object_apply_attempted = True
                for attempt in range(30):
                    if subprocess.call(['kubectl', 'apply'] + namespace_args + ['-f', test_object_yaml]) == 0:
                        break
                    time.sleep(1)
                else:
                    raise Exception('could not create ' + pod_name + ' in test-namespace')

                resize_template = resize.get('template', template)
                with tempfile.NamedTemporaryFile() as temp_file:
                    resize_object_yaml = temp_file.name
                resize_change_list = resize.get('field_change_list', [])
                if len(resize_change_list) > 0:
                    subprocess.check_call([python_executable, os.path.join(SCRIPTS_DIR, 'change-yaml-field.py'), '-i', os.path.join(TEST_RESOURCES_DIR, resize_template), '-o', resize_object_yaml] + resize_change_list)
                else:
                    subprocess.check_call(['cp', os.path.join(TEST_RESOURCES_DIR, resize_template), resize_object_yaml])
                with open(resize_object_yaml, 'r') as f:
                    resize_object = yaml.load(f, Loader=yaml.FullLoader)
                # A strategic merge patch keeps the untouched fields of every
                # container, so only the resources built above reach the server.
                patch = {'spec': {}}
                for container_field in ('containers', 'initContainers'):
                    containers = [c for c in resize_object['spec'].get(container_field, []) if 'resources' in c]
                    if len(containers) > 0:
                        patch['spec'][container_field] = [{'name': c['name'], 'resources': c['resources']} for c in containers]
                patch_file = resize_object_yaml + '.json'
                with open(patch_file, 'w') as f:
                    json.dump(patch, f)
                proc = subprocess.run(
                    ['kubectl', 'patch', 'pod', pod_name] + namespace_args + ['--subresource', 'resize', '--type', 'strategic', '--patch-file', patch_file, '--request-timeout=30s'],
                    capture_output=True, text=True
                )
                result = classify_result(proc, policy_name, release_policy_name)
            elif job_from_cronjob:
                # The CronJob controller builds each Job from spec.jobTemplate, taking
                # the Job's labels from spec.jobTemplate.metadata.labels, and
                # `kubectl create job --from=cronjob/<name>` builds the same Job
                # without waiting for the schedule. Create the CronJob in the test
                # namespace (it must be admitted), then create its Job with
                # --dry-run=server, so only the Job's admission decision counts and
                # no Job is left behind. Templates should set spec.suspend so the
                # controller does not start scheduled Jobs during the test.
                with open(test_object_yaml, 'r') as f:
                    cronjob = yaml.load(f, Loader=yaml.FullLoader)
                if cronjob.get('kind') != 'CronJob':
                    raise Exception('job_from_cronjob needs a CronJob template, got ' + str(cronjob.get('kind')))
                cronjob_name = cronjob['metadata']['name']
                object_apply_attempted = True
                create_proc = subprocess.run(
                    ['kubectl', 'apply'] + namespace_args + ['-f', test_object_yaml],
                    capture_output=True, text=True
                )
                if create_proc.returncode != 0:
                    raise Exception('could not create CronJob ' + cronjob_name + ' in test-namespace: ' + create_proc.stderr.strip())
                proc = subprocess.run(
                    ['kubectl', 'create', 'job', cronjob_name + '-manual', '--from=cronjob/' + cronjob_name, '--dry-run=server'] + namespace_args,
                    capture_output=True, text=True
                )
                result = classify_result(proc, policy_name, release_policy_name)
            else:
                # Run kubectl apply on the test object and capture output
                proc = subprocess.run(
                    ['kubectl', '--dry-run=server', 'apply', '-f', test_object_yaml],
                    capture_output=True, text=True
                )
                result = classify_result(proc, policy_name, release_policy_name)

            valid_expected = {'pass', 'fail', 'warn'}
            if expected not in valid_expected:
                print(colored('Test failed: unsupported expected value "' + str(expected) + '"','red'))
            elif expected_message is not None and expected == 'pass':
                print(colored('Test failed: expected_message needs "expected" to be "fail" or "warn"','red'))
            elif expected == 'pass':
                if result == 0:
                    test_passed = True
                    print(colored('Test passed!','green'))
                elif result == 'denied_candidate':
                    print(colored('Test failed: expected to pass but denied by "' + policy_name + '"','red'))
                    print(proc.stderr)
                elif result == 'denied_release':
                    print(colored('Test failed: candidate not verified (denied by installed policy "' + release_policy_name + '"); cannot prove "' + policy_name + '" would pass','red'))
                    print(proc.stderr)
                elif result == 'denied_other':
                    print(colored('Test failed: denied by an unrelated admission policy','red'))
                    print(proc.stderr)
                else:
                    print(colored('Test failed: expected to pass but failed','red'))
                    print(proc.stderr)
            elif expected == 'fail':
                if result == 0:
                    print(colored('Test failed: expected to fail but passed','red'))
                elif result == 'denied_candidate':
                    if expected_message is not None and expected_message not in vap_denial_diagnostic(proc.stderr, policy_name):
                        print(colored('Test failed: expected the message "' + expected_message + '" but got a different one','red'))
                        print(proc.stderr)
                    else:
                        test_passed = True
                        print(colored('Test passed!','green'))
                elif result == 'denied_release':
                    print(colored('Test failed: candidate not verified (denied by installed policy "' + release_policy_name + '"); cannot prove "' + policy_name + '" would deny','red'))
                    print(proc.stderr)
                elif result == 'denied_other':
                    print(colored('Test failed: expected VAP denial from "' + policy_name + '" but got denial from another policy','red'))
                    print(proc.stderr)
                else:
                    denied_by = vap_denial_name(proc.stderr)
                    if denied_by == policy_name:
                        if expected_message is not None and expected_message not in vap_denial_diagnostic(proc.stderr, policy_name):
                            print(colored('Test failed: expected the message "' + expected_message + '" but got a different one','red'))
                            print(proc.stderr)
                        else:
                            test_passed = True
                            print(colored('Test passed!','green'))
                    elif denied_by == release_policy_name:
                        print(colored('Test failed: candidate not verified (denied by installed policy "' + release_policy_name + '"); cannot prove "' + policy_name + '" would deny','red'))
                        print(proc.stderr)
                    elif denied_by:
                        print(colored('Test failed: expected VAP denial from "' + policy_name + '" but got denial from "' + denied_by + '"','red'))
                        print(proc.stderr)
                    else:
                        print(colored('Test failed: expected VAP denial from "' + policy_name + '" but got different error','red'))
                        print(proc.stderr)
            elif expected == 'warn':
                if result != 0:
                    print(colored('Test failed: expected to pass with a warning but failed','red'))
                    print(proc.stderr)
                else:
                    warned_by = vap_warning_names(proc.stderr)
                    if policy_name in warned_by:
                        if expected_message is not None and expected_message not in vap_warning_diagnostic(proc.stderr, policy_name):
                            print(colored('Test failed: expected the message "' + expected_message + '" but got a different one','red'))
                            print(proc.stderr)
                        else:
                            test_passed = True
                            print(colored('Test passed!','green'))
                    elif release_policy_name in warned_by:
                        print(colored('Test failed: candidate not verified (warning from installed policy "' + release_policy_name + '"); cannot prove "' + policy_name + '" would warn','red'))
                        print(proc.stderr)
                    elif warned_by:
                        print(colored('Test failed: expected VAP warning from "' + policy_name + '" but got warning from "' + warned_by[0] + '"','red'))
                        print(proc.stderr)
                    else:
                        print(colored('Test failed: expected VAP warning from "' + policy_name + '" but none was emitted','red'))
                        print(proc.stderr)
        finally:
            print(colored('Cleaning up...', 'yellow'))
            # Delete each resource created by this test independently so one
            # failure does not leave later resources behind to poison other tests.
            # Only this run's instances (same marker and UID) are removed.
            cleanup_commands = []
            for label in ('policy', 'binding', 'parameters'):
                if label in owned:
                    manifest, uid = owned[label]
                    if os.path.exists(manifest) and not cleanup_owned_resource(label, manifest, run_id, uid):
                        all_tests_passed = False
            if creates_object and object_apply_attempted and not object_existed and test_object_yaml and os.path.exists(test_object_yaml):
                cleanup_commands.append(
                    ['kubectl', 'delete'] + namespace_args
                    + ['-f', test_object_yaml, '--ignore-not-found', '--wait=true', '--grace-period=1', '--timeout=360s']
                )

            for command in cleanup_commands:
                cleanup_proc = subprocess.run(command, capture_output=True, text=True)
                if cleanup_proc.returncode != 0:
                    print(colored('Cleanup failed for ' + ' '.join(command) + ': ' + cleanup_proc.stderr.strip(), 'red'))
                    all_tests_passed = False

            for temp_path in (patch_file, resize_object_yaml):
                if temp_path and os.path.exists(temp_path):
                    os.remove(temp_path)

            if not DONT_CLEANUP:
                for temp_path in (test_policy_file_name, policy_bind_temp_file_name, test_object_yaml, param_file_name):
                    if temp_path and os.path.exists(temp_path):
                        os.remove(temp_path)
                print(colored('Done', 'yellow'))
            elif not test_passed:
                print(colored('Done (left generated object in place)', 'yellow'))
            else:
                print(colored('Done', 'yellow'))

        all_tests_passed = all_tests_passed and test_passed

        print('-'*120)
        print('')
except Exception as e:
    print(colored('Exception: ' + str(e),'red'))
    all_tests_passed = False
finally:
    # Delete the test namespace
    ns_proc = subprocess.run(['kubectl', 'delete', '--ignore-not-found', 'namespaces', 'test-namespace'], capture_output=True, text=True)
    if ns_proc.returncode != 0:
        print(colored('Cleanup failed for namespace test-namespace: ' + ns_proc.stderr.strip(), 'red'))
        all_tests_passed = False

if all_tests_passed:
    print(colored('Control tests passed!','green'))
    sys.exit(0)
else:
    print(colored('Some control tests failed','red'))
    sys.exit(1)

