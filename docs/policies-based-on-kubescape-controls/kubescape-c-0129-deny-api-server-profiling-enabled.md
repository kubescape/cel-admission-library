# Kubescape C-0129: Ensure that the API Server --profiling argument is set to false

## Why this policy is required:
Profiling generates a significant amount of program data that could be exploited to uncover system and program details. Disable it unless a performance problem is being investigated.

## Severity Level: Low

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Pod

## What does this policy do:
This policy finds the API server Pod and reads the effective value of `--profiling`, which is the last occurrence in `command` and `args`. The flag is a boolean that kube-apiserver reads with Go's `strconv.ParseBool`, so `0`, `f`, `F`, `FALSE`, `false` and `False` mean false. The Pod is denied unless the value is one of those. Profiling is on by default, so a missing flag is denied, and so is a value that is not a boolean in any occurrence, not only the last: pflag parses each one, and the API server would not start.

The API server Pod is identified as in the Rego rule: a Pod in the `kube-system` namespace with one container whose first command word ends in `kube-apiserver`. Flags are read from `command` and `args` together because kubeadm puts them in `command` and RKE2 puts them in `args`. That only decides where the flags are read from: the policy still judges only a Pod that matches the rule above. K3s is not covered, because it runs the API server inside the `k3s server` process, so there is no API server Pod for this policy to see.

Flag names are matched with `_` read as `-`, as Kubernetes does. Flags are matched as `--name=value`. The policy does not know which flags take a value, so after `--audit-log-path` a value such as `--profiling=false` could be a real flag or the file name that pflag consumed. A Pod with any argument after the binary that is not written as `--name=value` is therefore denied, and the message says why. So is an argument with a `$(VAR)` reference, which the kubelet expands before the API server starts.

A static Pod is started by the kubelet without the API server, so this policy can only judge the mirror Pod that the kubelet creates in the API. It does not stop a static Pod from running. See [the migration inventory](/docs/rego-cel-migration.md).

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
