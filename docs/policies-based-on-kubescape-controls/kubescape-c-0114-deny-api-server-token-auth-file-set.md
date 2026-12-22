# Kubescape C-0114: Ensure that the API Server --token-auth-file parameter is not set

## Why this policy is required:
Static token files keep credentials in clear text on the control plane node, never expire and cannot be revoked without restarting the API server. Another authentication mechanism should be used instead.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Pod

## What does this policy do:
This policy finds the API server Pod and reads the effective value of `--token-auth-file`, which is the last occurrence in `command` and `args`. The Pod is denied when the flag is set to a non-empty file name. A Pod with an argument that is not written as `--name=value` is denied, see below.

The API server Pod is identified as in the Rego rule: a Pod in the `kube-system` namespace with one container whose first command word ends in `kube-apiserver`. Flags are read from `command` and `args` together, so the check covers kubeadm, which puts them in `command`, and RKE2 or k3s, which pass them through `args`.

Flag names are matched with `_` read as `-`, as Kubernetes does, so `--authorization_mode` is `--authorization-mode`. Flags are matched as `--name=value`. The policy does not know which flags take a value, so after `--audit-log-path` a value such as `--authorization-mode=Node` could be a real flag or the file name that pflag consumed. A Pod with any argument after the binary that is not written as `--name=value` is therefore denied, and the message says why. So is an argument with a `$(VAR)` reference, which the kubelet expands before the API server starts, and a quoted `--authorization-mode` value, which pflag reads as CSV.

A static Pod is started by the kubelet without the API server, so this policy can only judge the mirror Pod that the kubelet creates in the API. It does not stop a static Pod from running. See [the migration inventory](/docs/rego-cel-migration.md).

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
