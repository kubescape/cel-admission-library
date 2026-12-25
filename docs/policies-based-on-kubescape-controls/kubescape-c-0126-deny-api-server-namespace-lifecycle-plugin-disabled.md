# Kubescape C-0126: Ensure that the admission control plugin NamespaceLifecycle is set

## Why this policy is required:
Without the NamespaceLifecycle admission plugin objects can be created in a namespace that is being terminated, and the built-in namespaces are not protected from deletion.

## Severity Level: Low

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Pod

## What does this policy do:
This policy finds the API server Pod and denies it when `--disable-admission-plugins` lists `NamespaceLifecycle`. The plugins of every occurrence of the flag, in `command` and `args`, add up. The plugin is on by default, so a missing flag is allowed. kube-apiserver does not start when a plugin is in both `--enable-admission-plugins` and `--disable-admission-plugins`.

The API server Pod is identified as in the Rego rule: a Pod in the `kube-system` namespace with one container whose first command word ends in `kube-apiserver`. Flags are read from `command` and `args` together because kubeadm puts them in `command` and RKE2 puts them in `args`. That only decides where the flags are read from: the policy still judges only a Pod that matches the rule above. K3s is not covered, because it runs the API server inside the `k3s server` process, so there is no API server Pod for this policy to see.

Flag names are matched with `_` read as `-`, as Kubernetes does. Flags are matched as `--name=value`. The policy does not know which flags take a value, so after `--audit-log-path` a value such as `--enable-admission-plugins=NodeRestriction` could be a real flag or the file name that pflag consumed. A Pod with any argument after the binary that is not written as `--name=value` is therefore denied, and the message says why. So is an argument with a `$(VAR)` reference, which the kubelet expands before the API server starts, and a plugin list with a quote or a line break, which pflag reads as CSV.

A static Pod is started by the kubelet without the API server, so this policy can only judge the mirror Pod that the kubelet creates in the API. It does not stop a static Pod from running. See [the migration inventory](/docs/rego-cel-migration.md).

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
