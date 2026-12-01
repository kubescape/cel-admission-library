# Kubescape C-0311: Agent Sandbox container resource limits

## Why this policy is required:
An Agent Sandbox container without CPU and memory limits can use as much of the node as it can get. Code running in a sandbox is often untrusted, so a runaway or malicious workload can starve other workloads on the node. Limits bound what each container can consume.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Sandbox (`agents.x-k8s.io/v1beta1`)
* SandboxTemplate (`extensions.agents.x-k8s.io/v1beta1`)

## What does this policy do:
This Policy checks every container and init container under `spec.podTemplate.spec`. Each one must set both `resources.limits.cpu` and `resources.limits.memory`. A resource whose `spec.podTemplate.spec` has no `containers` field is also denied; an empty `containers: []` list passes, since there is no container to check.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
