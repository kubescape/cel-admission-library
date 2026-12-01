# Kubescape C-0297: Agent Sandbox runtime isolation

## Why this policy is required:
Agent Sandbox workloads often run untrusted or multi-tenant code. With a standard container runtime, that code shares the host kernel, so a kernel exploit reaches the node. Sandboxed runtimes such as gVisor or Kata Containers add an isolation boundary between the workload and the host kernel. This policy makes Sandbox and SandboxTemplate resources select one of the RuntimeClasses you have approved as hardened.

## Severity Level: High

## Configuration Parameters:
* [hardenedSandboxRuntimeClasses](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#hardenedsandboxruntimeclasses)

## Resources this policy could be applied to:
* Sandbox (`agents.x-k8s.io/v1beta1`)
* SandboxTemplate (`extensions.agents.x-k8s.io/v1beta1`)

## What does this policy do:
This Policy checks that `spec.podTemplate.spec.runtimeClassName` is one of the names in the `hardenedSandboxRuntimeClasses` parameter. A resource that sets no runtimeClassName, or one outside the list, is denied.

The policy compares the name only and does not inspect the handler of the referenced RuntimeClass, so the list should contain only RuntimeClasses that use a hardened runtime. When the parameter is missing or empty, the policy allows every resource.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
