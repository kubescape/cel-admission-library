# Kubescape C-0120: Ensure that the API Server --authorization-mode argument includes RBAC

## Why this policy is required:
Without the RBAC authorizer the cluster has no role based access control, so permissions cannot be limited per user or workload.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Pod

## What does this policy do:
This policy finds the API server Pod and reads the effective `--authorization-mode`, which is the last `--authorization-mode=` occurrence in `command` and `args`. The Pod is denied when the comma-separated list does not include `RBAC`, or when the flag is missing. A flag given as a separate argument (`--authorization-mode RBAC`) is not evaluated and the Pod is allowed, as in the Rego rule.

The API server Pod is identified as in the Rego rule: a Pod in the `kube-system` namespace with one container whose first command word ends in `kube-apiserver`. Flags are read from `command` and `args` together, so the check covers kubeadm, which puts them in `command`, and RKE2 or k3s, which pass them through `args`.

A static Pod is started by the kubelet without the API server, so this policy can only judge the mirror Pod that the kubelet creates in the API. It does not stop a static Pod from running. See [the migration inventory](/docs/rego-cel-migration.md).

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
