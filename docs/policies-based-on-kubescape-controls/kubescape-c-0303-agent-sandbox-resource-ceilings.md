# Kubescape C-0303: Agent Sandbox resource ceilings

## Why this policy is required:
An Agent Sandbox container without CPU and memory limits, or with limits far above what it needs, can use as much of the node as it can get. Code running in a sandbox is often untrusted, so a runaway or malicious workload can starve the other workloads that share the node. Limits bound what each container can consume, and ceilings bound the limits themselves.

## Severity Level: High

## Configuration Parameters:
* `sandboxCpuLimitMax`: a list of CPU quantities, for example `1000m`. The shipped configuration sets it to an empty list, which sets no ceiling.
* `sandboxMemoryLimitMax`: a list of memory quantities, for example `512Mi`. The shipped configuration sets it to an empty list, which sets no ceiling.

When a list has several entries, a limit has to stay within every one of them, so the smallest entry is the effective ceiling.

## Resources this policy could be applied to:
* SandboxTemplate (`extensions.agents.x-k8s.io/v1beta1`)

## What does this policy do:
This Policy denies a SandboxTemplate when any container in `spec.podTemplate.spec.containers`:
* has no CPU limit, or has no memory limit. A `null` or empty limit counts as not set.
* has a CPU limit above any value in `sandboxCpuLimitMax`, or a memory limit above any value in `sandboxMemoryLimitMax`. Quantities are compared by value, so `1k`, `1000` and `1000000m` are the same limit.

Init containers are not checked, as in the Rego control. See also C-0311, which requires limits on containers and init containers but sets no ceiling.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
