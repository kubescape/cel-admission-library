# Kubescape C-0312: Agent runtime image digest pinning

## Why this policy is required:
A tag such as `:latest` or `:v1` can be moved to point at a different image at any time, so the code an agent runtime runs can change without any change to the resource. Pinning images to an exact SHA-256 digest makes every pod run exactly the image that was reviewed.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Sandbox (`agents.x-k8s.io/v1beta1`)
* SandboxTemplate (`extensions.agents.x-k8s.io/v1beta1`)
* WorkerPool (`ate.dev/v1alpha1`)

## What does this policy do:
This Policy requires image references that end in `@sha256:` followed by exactly 64 lowercase hexadecimal characters:
* For a Sandbox or SandboxTemplate, every container and init container image under `spec.podTemplate.spec`. A resource whose `spec.podTemplate.spec` has no `containers` field is denied; an empty `containers: []` list passes.
* For a WorkerPool, `spec.workerImage`, which must be set.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
