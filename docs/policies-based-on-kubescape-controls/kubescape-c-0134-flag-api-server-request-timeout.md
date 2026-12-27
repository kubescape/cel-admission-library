# Kubescape C-0134: Ensure that the API Server --request-timeout argument is set as appropriate

## Why this policy is required:
The request timeout is how long a handler keeps a request open. The default of 60 seconds can be too short on a slow connection and too long on a busy cluster, so a value that was set on purpose should be reviewed.

## Severity Level: Medium

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Pod

## What does this policy do:
This policy finds the API server Pod and flags it when `--request-timeout` is set, as the Rego rule does: there is no value that is right for every cluster, so a set flag is surfaced for review. A Pod without the flag, which uses the default of 1 minute, is allowed. The policy only makes sense when the binding uses `validationActions: [Warn]` or `[Audit]`; see below.

The API server Pod is identified as in the Rego rule: a Pod in the `kube-system` namespace with one container whose first command word ends in `kube-apiserver`. Flags are read from `command` and `args` together because kubeadm puts them in `command` and RKE2 puts them in `args`. That only decides where the flags are read from: the policy still judges only a Pod that matches the rule above. K3s is not covered, because it runs the API server inside the `k3s server` process, so there is no API server Pod for this policy to see.

Flag names are matched with `_` read as `-`, as Kubernetes does. Flags are matched as `--name=value`. The policy does not know which flags take a value, so after `--audit-log-path` a value such as `--request-timeout=1m0s` could be a real flag or the file name that pflag consumed. A Pod with any argument after the binary that is not written as `--name=value` is therefore flagged (admitted with a warning or audit annotation, and denied only under a `[Deny]` binding), and the message says why. So is an argument with a `$(VAR)` reference, which the kubelet expands before the API server starts.

This control is only safe when bound with `validationActions: [Audit]` or `[Warn]`. Under those actions the Pod is admitted and a Kubernetes audit annotation or API-server warning is recorded so an operator can review the value. The default `ValidatingAdmissionPolicyBinding` shipped in this repo (`test-resources/policy-binding.yaml`) uses `validationActions: [Deny]`. Binding this policy with `[Deny]` rejects every API server Pod that sets `--request-timeout`, which does not match the review intent of the source rule. An example `[Warn]` binding is provided in `test-resources/policy-binding-warn.yaml` and is the binding the tests of this control run against.

A static Pod is started by the kubelet without the API server, so this policy can only judge the mirror Pod that the kubelet creates in the API. It does not stop a static Pod from running. See [the migration inventory](/docs/rego-cel-migration.md).

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
