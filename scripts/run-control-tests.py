import json, yaml
import subprocess
import os
import sys
import time
import tempfile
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

    # Loop through the tests
    for test in tests:
        name = test['name']
        template = test['template']
        field_change_list = test['field_change_list'] if 'field_change_list' in test else []
        expected = test['expected']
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
        param_applied = False
        binding_applied = False
        policy_applied = False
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

            # Refuse to reuse an identity that is already in the cluster. A
            # pre-existing object would otherwise be overwritten and then
            # deleted by this test's cleanup.
            for label, manifest in (
                ('policy', test_policy_file_name),
                ('binding', policy_bind_temp_file_name),
                ('parameters', param_file_name),
            ):
                probe = subprocess.run(['kubectl', 'get', '-f', manifest], capture_output=True, text=True)
                if probe.returncode == 0:
                    raise Exception('test-owned ' + label + ' already exists; refusing to overwrite it')

            # Run kubectl apply on the policy and policy binding
            subprocess.check_call(['kubectl', 'apply', '-f', param_file_name])
            param_applied = True
            subprocess.check_call(['kubectl', 'apply', '-f', policy_bind_temp_file_name])
            binding_applied = True
            subprocess.check_call(['kubectl', 'apply', '-f', test_policy_file_name])
            policy_applied = True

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
                result = 1 if policy_name in proc.stderr else 0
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
                result = proc.returncode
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
                result = proc.returncode
            else:
                # Run kubectl apply on the test object and capture output
                proc = subprocess.run(
                    ['kubectl', '--dry-run=server', 'apply', '-f', test_object_yaml],
                    capture_output=True, text=True
                )
                result = proc.returncode

            valid_expected = {'pass', 'fail', 'warn'}
            if expected not in valid_expected:
                print(colored('Test failed: unsupported expected value "' + str(expected) + '"','red'))
            elif expected == 'pass' and result != 0:
                print(colored('Test failed: expected to pass but failed','red'))
                print(proc.stderr)
            elif expected == 'fail' and result == 0:
                print(colored('Test failed: expected to fail but passed','red'))
            elif expected == 'fail' and result != 0 and policy_name not in proc.stderr:
                print(colored('Test failed: expected VAP denial from "' + policy_name + '" but got different error','red'))
                print(proc.stderr)
            elif expected == 'warn' and result != 0:
                print(colored('Test failed: expected to pass with a warning but failed','red'))
                print(proc.stderr)
            elif expected == 'warn' and result == 0 and policy_name not in proc.stderr:
                print(colored('Test failed: expected VAP warning from "' + policy_name + '" but none was emitted','red'))
                print(proc.stderr)
            else:
                test_passed = True
                print(colored('Test passed!','green'))
        finally:
            print(colored('Cleaning up...', 'yellow'))
            # Delete each resource applied by this test independently so one
            # failure does not leave later resources behind to poison other tests.
            cleanup_commands = []
            if policy_applied and test_policy_file_name and os.path.exists(test_policy_file_name):
                cleanup_commands.append(['kubectl', 'delete', '--ignore-not-found', '-f', test_policy_file_name])
            if binding_applied and policy_bind_temp_file_name and os.path.exists(policy_bind_temp_file_name):
                cleanup_commands.append(['kubectl', 'delete', '--ignore-not-found', '-f', policy_bind_temp_file_name])
            if param_applied and param_file_name and os.path.exists(param_file_name):
                cleanup_commands.append(['kubectl', 'delete', '--ignore-not-found', '-f', param_file_name])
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

