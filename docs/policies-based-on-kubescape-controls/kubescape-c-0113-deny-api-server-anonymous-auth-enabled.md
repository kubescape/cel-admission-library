# Kubescape C-0113: Ensure that the API Server --anonymous-auth argument is set to false

## Why this policy is required:
With anonymous requests enabled, anyone who can reach the API server can send requests without credentials. Authorization still applies, but any permission granted to `system:anonymous` or `system:unauthenticated` becomes public.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Pod

## What does this policy do:
This policy finds the API server Pod and reads the effective value of `--anonymous-auth`, which is the last occurrence in `command` and `args`. The Pod is allowed only when the last value is one that Go's `strconv.ParseBool` reads as false (`0`, `f`, `F`, `false`, `FALSE`, `False`). It is denied when the flag is missing, because it defaults to true, or when its value is anything else. A bare `--anonymous-auth` and every spelling that Go's `strconv.ParseBool` reads as true (`1`, `t`, `T`, `true`, `TRUE`, `True`) count as true.

The API server Pod is identified as in the Rego rule: a Pod in the `kube-system` namespace with one container whose first command word ends in `kube-apiserver`. Flags are read from `command` and `args` together because kubeadm puts them in `command` and RKE2 puts them in `args`. That only decides where the flags are read from: the policy still judges only a Pod that matches the rule above. K3s is not covered, because it runs the API server inside the `k3s server` process, so there is no API server Pod for this policy to see.

Flag names are matched with `_` read as `-`, as Kubernetes does, so `--anonymous_auth` is `--anonymous-auth`. Flags are matched as `--name=value`. The policy does not know which flags take a value, so after `--audit-log-path` a value such as `--anonymous-auth=false` could be a real flag or the file name that pflag consumed. A Pod with any argument after the binary that is not written as `--name=value` is therefore denied, and the message says why. So is an argument with a `$(VAR)` reference, which the kubelet expands before the API server starts.

A static Pod is started by the kubelet without the API server, so this policy can only judge the mirror Pod that the kubelet creates in the API. It does not stop a static Pod from running. See [the migration inventory](/docs/rego-cel-migration.md).

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
