# Kubescape C-0317: Agent Substrate Worker Pod resource ceilings

## Why this policy is required:
A WorkerPool runs Worker Pods for an agent platform, and the code in them is often untrusted. A Worker Pod without CPU and memory limits, or with limits far above what it needs, can use as much of the node as it can get and starve the workloads that share it. The limits on a WorkerPool bound each Worker Pod. They are not per-actor limits. Ceilings bound the limits themselves.

## Severity Level: High

## Configuration Parameters:
* [`cpuLimitMax`](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#cpu_limit_max): the highest CPU limit a Worker Pod may set, in cores, for example `1`. The shipped configuration does not set it, which sets no CPU ceiling.
* [`memoryLimitMax`](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_limit_max): the highest memory limit a Worker Pod may set, for example `512Mi`. The shipped configuration sets it to an empty string, which sets no memory ceiling.

These are the same two settings that C-0050 and C-0004 read for Pods and workloads. Setting one of them turns the ceiling on for those controls and for this one. The Rego control accepts a list of maxima and denies a limit that exceeds any of them. Here each setting holds one value, as it does for C-0050, so set the smallest one.

A ceiling of `0` is a ceiling, not an unset value. Each ceiling works on its own: without `cpuLimitMax` the CPU limit is not checked, and without `memoryLimitMax` the memory limit is not checked.

## Resources this policy could be applied to:
* WorkerPool (`ate.dev/v1alpha1` and `ate.dev/v1`)

## What does this policy do:
When `cpuLimitMax` is set, this Policy denies a WorkerPool when `spec.template.resources.limits.cpu`:
* is missing, `null` or empty, or
* is not a valid Kubernetes quantity, or
* is above `cpuLimitMax`.

When `memoryLimitMax` is set, it denies a WorkerPool in the same way for `spec.template.resources.limits.memory` and `memoryLimitMax`.

Quantities are compared by value, so `1`, `1000m`, `1000000n` and `1k` of a CPU are the same limit. Only `limits` count, not `requests`. With no ceiling set, or no parameter object bound, the policy allows every WorkerPool, as the Rego control does.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
