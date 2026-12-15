# Kubescape C-0316: Agent Sandbox claim override restrictions

## Why this policy is required:
A SandboxTemplate can let a claim replace the template's environment variables and volume claim templates. When it does, whoever can create a claim can change what the template was reviewed to run, such as injecting variables or mounting different volumes, even though the template itself looked safe.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* SandboxTemplate (`extensions.agents.x-k8s.io/v1beta1`)

## What does this policy do:
This Policy denies a SandboxTemplate whose `spec.envVarsInjectionPolicy` or `spec.volumeClaimTemplatesPolicy` is set to `Overrides`. Each field is checked on its own, so the denial names the field. Omitting a field, setting it to `null`, `Allowed` or `Disallowed` is allowed.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
