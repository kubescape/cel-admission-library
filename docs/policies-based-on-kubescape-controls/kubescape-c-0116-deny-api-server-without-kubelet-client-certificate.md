# Kubescape C-0116: Ensure that the API Server --kubelet-client-certificate and --kubelet-client-key arguments are set as appropriate

## Why this policy is required:
Without a client certificate and key the API server cannot authenticate to the kubelets with certificates, so the connection to a kubelet is not authenticated by the API server's own identity.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Pod

## What does this policy do:
This policy finds the API server Pod and requires both `--kubelet-client-certificate` and `--kubelet-client-key` to be set, in `command` or `args`, to a non-empty value. The Pod is denied when either is missing or empty, or when an argument is not written as `--name=value`.

The API server Pod is identified as in the Rego rule: a Pod in the `kube-system` namespace with one container whose first command word ends in `kube-apiserver`. Flags are read from `command` and `args` together, so the check covers kubeadm, which puts them in `command`, and RKE2 or k3s, which pass them through `args`.

Flag names are matched with `_` read as `-`, as Kubernetes does, so `--authorization_mode` is `--authorization-mode`. Flags are matched as `--name=value`. The policy does not know which flags take a value, so after `--audit-log-path` a value such as `--authorization-mode=Node` could be a real flag or the file name that pflag consumed. A Pod with any argument after the binary that is not written as `--name=value` is therefore denied, and the message says why. So is an argument with a `$(VAR)` reference, which the kubelet expands before the API server starts, and a quoted `--authorization-mode` value, which pflag reads as CSV.

A static Pod is started by the kubelet without the API server, so this policy can only judge the mirror Pod that the kubelet creates in the API. It does not stop a static Pod from running. See [the migration inventory](/docs/rego-cel-migration.md).

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
