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

The API server Pod is identified as in the Rego rule: a Pod in the `kube-system` namespace with one container whose first command word ends in `kube-apiserver`. Flags are read from `command` and `args` together because kubeadm puts them in `command` and RKE2 puts them in `args`. That only decides where the flags are read from: the policy still judges only a Pod that matches the rule above. K3s is not covered, because it runs the API server inside the `k3s server` process, so there is no API server Pod for this policy to see.

Flag names are matched with `_` read as `-`, as Kubernetes does, so `--authorization_mode` is `--authorization-mode`. Flags are matched as `--name=value`. The policy does not know which flags take a value, so after `--audit-log-path` a value such as `--authorization-mode=Node` could be a real flag or the file name that pflag consumed. A Pod with any argument after the binary that is not written as `--name=value` is therefore denied, and the message says why. So is an argument with a `$(VAR)` reference, which the kubelet expands before the API server starts, and a quoted `--authorization-mode` value, which pflag reads as CSV.

A static Pod is started by the kubelet without the API server, so this policy can only judge the mirror Pod that the kubelet creates in the API. It does not stop a static Pod from running. See [the migration inventory](/docs/rego-cel-migration.md).

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
