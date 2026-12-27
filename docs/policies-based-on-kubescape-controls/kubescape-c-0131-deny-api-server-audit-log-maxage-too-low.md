# Kubescape C-0131: Ensure that the API Server --audit-log-maxage argument is set to 30 or as appropriate

## Why this policy is required:
Keeping audit logs for at least 30 days makes it possible to go back in time and investigate or correlate events.

## Severity Level: Medium

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Pod

## What does this policy do:
This policy finds the API server Pod and requires `--audit-log-maxage` to be set to 30 or more. The value is the last occurrence in `command` and `args`, but every occurrence has to be a plain decimal number of at most 18 digits, because pflag parses each one. The flag is an integer that kube-apiserver reads with Go's `strconv.ParseInt` and base 0, so `030` is octal, and hexadecimal, binary and underscore forms are valid too. The policy accepts only a plain decimal number, with an optional `+`, and denies any other spelling instead of guessing what it means. A missing flag is denied, because the benchmark asks for an explicit retention. A value of `0` keeps old files for ever in kube-apiserver but is below 30 here, as in the Rego rule. A value above 106751 is denied too: the audit logger counts the retention in nanoseconds, so a larger value overflows.

The API server Pod is identified as in the Rego rule: a Pod in the `kube-system` namespace with one container whose first command word ends in `kube-apiserver`. Flags are read from `command` and `args` together because kubeadm puts them in `command` and RKE2 puts them in `args`. That only decides where the flags are read from: the policy still judges only a Pod that matches the rule above. K3s is not covered, because it runs the API server inside the `k3s server` process, so there is no API server Pod for this policy to see.

Flag names are matched with `_` read as `-`, as Kubernetes does. Flags are matched as `--name=value`. The policy does not know which flags take a value, so after `--audit-log-path` a value such as `--audit-log-maxage=30` could be a real flag or the file name that pflag consumed. A Pod with any argument after the binary that is not written as `--name=value` is therefore denied, and the message says why. So is an argument with a `$(VAR)` reference, which the kubelet expands before the API server starts.

A static Pod is started by the kubelet without the API server, so this policy can only judge the mirror Pod that the kubelet creates in the API. It does not stop a static Pod from running. See [the migration inventory](/docs/rego-cel-migration.md).

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
