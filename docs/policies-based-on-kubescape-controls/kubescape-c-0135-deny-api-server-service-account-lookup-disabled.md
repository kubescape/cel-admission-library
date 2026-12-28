# Kubescape C-0135: Ensure that the API Server --service-account-lookup argument is set to true

## Why this policy is required:
Without the lookup the API server does not check that the Secret and ServiceAccount of a legacy (Secret-based) service account token still exist, so such a token keeps working after they are deleted. Tokens issued through the TokenRequest API are checked against their service account whatever this flag says.

## Severity Level: Medium

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Pod

## What does this policy do:
This policy finds the API server Pod and reads the effective value of `--service-account-lookup`, which is the last occurrence in `command` and `args`. The flag is a boolean that kube-apiserver reads with Go's `strconv.ParseBool`, so `0`, `f`, `F`, `FALSE`, `false` and `False` turn the lookup off. The Pod is denied unless the value is one of the true spellings `1`, `t`, `T`, `TRUE`, `true` and `True`. The lookup is on by default, so a missing flag is allowed. A value that is not a boolean is denied in any occurrence, not only the last, because pflag parses each one and the API server would not start.

The API server Pod is identified as in the Rego rule: a Pod in the `kube-system` namespace with one container whose first command word ends in `kube-apiserver`. Flags are read from `command` and `args` together because kubeadm puts them in `command` and RKE2 puts them in `args`. That only decides where the flags are read from: the policy still judges only a Pod that matches the rule above. K3s is not covered, because it runs the API server inside the `k3s server` process, so there is no API server Pod for this policy to see.

Flag names are matched with `_` read as `-`, as Kubernetes does. Flags are matched as `--name=value`. The policy does not know which flags take a value, so after `--audit-log-path` a value such as `--service-account-lookup=true` could be a real flag or the file name that pflag consumed. A Pod with any argument after the binary that is not written as `--name=value` is therefore denied, and the message says why. So is an argument with a `$(VAR)` reference, which the kubelet expands before the API server starts.

A static Pod is started by the kubelet without the API server, so this policy can only judge the mirror Pod that the kubelet creates in the API. It does not stop a static Pod from running. See [the migration inventory](/docs/rego-cel-migration.md).

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
