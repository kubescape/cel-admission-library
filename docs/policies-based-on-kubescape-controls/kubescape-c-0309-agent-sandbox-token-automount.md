# Kubescape C-0309: Agent Sandbox service account token isolation

## Why this policy is required:
Agent Sandbox workloads commonly execute untrusted or model-generated code. Mounting a Kubernetes service account token gives that code an identity it can use against the Kubernetes API. This policy keeps the token out of Agent Sandbox pods unless it is set on purpose.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Sandbox (`agents.x-k8s.io/v1beta1`)
* SandboxTemplate (`extensions.agents.x-k8s.io/v1beta1`)

## What does this policy do:
This Policy checks `spec.podTemplate.spec.automountServiceAccountToken`:
* A Sandbox must set it explicitly to `false`. A Sandbox that omits it is denied.
* A SandboxTemplate may omit it, because the Agent Sandbox template controller defaults it to `false`, but it is denied when it sets the field to `true`.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
