# Kubescape C-0315: Agent Sandbox strict egress policy

## Why this policy is required:
With managed networking, the Agent Sandbox controller creates the network policy for each sandbox, but the managed default still permits traffic to the public internet. Untrusted code running in a sandbox can use that to leak data or fetch more payloads. In strict mode, the template has to ask for a default-deny egress policy explicitly.

## Severity Level: High

## Configuration Parameters:
* `agentSandboxEgressMode`: a list of modes. Only the value `strict` turns this policy on. The shipped configuration sets it to `managed`, so the policy allows every template until you add `strict`. With the parameter missing or empty, the policy also allows every template.

## Resources this policy could be applied to:
* SandboxTemplate (`extensions.agents.x-k8s.io/v1beta1`)

## What does this policy do:
When `agentSandboxEgressMode` contains `strict`, this Policy denies a SandboxTemplate unless both of these hold:
* `spec.networkPolicyManagement` is omitted, `null` or `Managed`.
* `spec.networkPolicy.egress` is set to an empty list (`[]`), which is a managed default-deny egress policy with no allowed destinations.

A template without `spec.networkPolicy`, one whose `networkPolicy` or `egress` is `null`, one with any egress rule (even a scoped one) and one with `networkPolicyManagement: Unmanaged` are all denied. See also C-0314, which only requires the network policy to be managed.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
