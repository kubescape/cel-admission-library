# Kubescape C-0314: Agent Sandbox managed network policy

## Why this policy is required:
With managed networking, the Agent Sandbox controller creates the network policy for each sandbox, which blocks private and internal destinations. Turning management off leaves the sandbox's network access up to whatever other policies exist, so untrusted code may reach internal services.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* SandboxTemplate (`extensions.agents.x-k8s.io/v1beta1`)

## What does this policy do:
This Policy denies a SandboxTemplate whose `spec.networkPolicyManagement` is set to anything other than `Managed`. Omitting the field, or setting it to `null`, is allowed, since `Managed` is the API default.

The managed default still permits traffic to the public internet; it is not a strict default-deny egress policy.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
