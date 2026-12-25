# Kubescape C-0118: Ensure that the API Server --authorization-mode argument is not set to AlwaysAllow

## Why this policy is required:
The AlwaysAllow authorization mode lets every request through without any check, which makes the API server's authentication the only barrier.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Pod

## What does this policy do:
This policy finds the API server Pod and reads the effective `--authorization-mode`, which the API server accumulates over every `--authorization-mode=` occurrence in `command` and `args`, so a mode given in an earlier occurrence stays active. The Pod is denied when any occurrence lists `AlwaysAllow`, and when an argument is not written as `--name=value`. Without `--authorization-mode` the API server authorizes with `AlwaysAllow`, so a Pod with no `--authorization-mode` is also denied, unless `--authorization-config` is set to a non-empty file name. The authorizers in that file cannot be read from the Pod, so the policy does not judge them. The Rego rule allows a Pod with no `--authorization-mode`; this policy is stricter because the default is insecure.

The API server Pod is identified as in the Rego rule: a Pod in the `kube-system` namespace with one container whose first command word ends in `kube-apiserver`. Flags are read from `command` and `args` together because kubeadm puts them in `command` and RKE2 puts them in `args`. That only decides where the flags are read from: the policy still judges only a Pod that matches the rule above. K3s is not covered, because it runs the API server inside the `k3s server` process, so there is no API server Pod for this policy to see.

Flag names are matched with `_` read as `-`, as Kubernetes does, so `--authorization_mode` is `--authorization-mode`. Flags are matched as `--name=value`. The policy does not know which flags take a value, so after `--audit-log-path` a value such as `--authorization-mode=Node` could be a real flag or the file name that pflag consumed. A Pod with any argument after the binary that is not written as `--name=value` is therefore denied, and the message says why. So is an argument with a `$(VAR)` reference, which the kubelet expands before the API server starts, and an `--authorization-mode` value with a quote or a line break, which pflag reads as CSV.

A static Pod is started by the kubelet without the API server, so this policy can only judge the mirror Pod that the kubelet creates in the API. It does not stop a static Pod from running. See [the migration inventory](/docs/rego-cel-migration.md).

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
