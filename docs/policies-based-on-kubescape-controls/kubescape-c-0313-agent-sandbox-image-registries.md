# Kubescape C-0313: Agent runtime image registries

## Why this policy is required:
Images pulled from an arbitrary registry may not have gone through your scanning, signing or review. Restricting agent runtimes to registries you trust reduces the risk of running a malicious or tampered image.

## Severity Level: High

## Configuration Parameters:
* [imageRepositoryAllowList](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#imagerepositoryallowlist)

## Resources this policy could be applied to:
* Sandbox (`agents.x-k8s.io/v1beta1`)
* SandboxTemplate (`extensions.agents.x-k8s.io/v1beta1`)
* WorkerPool (`ate.dev/v1alpha1` and `ate.dev/v1`)

## What does this policy do:
This Policy checks that each image comes from a registry in the `imageRepositoryAllowList` parameter:
* For a Sandbox or SandboxTemplate, every container and init container image under `spec.podTemplate.spec`.
* For a WorkerPool, `spec.workerImage`.

An image matches an entry when it starts with that entry followed by `/`. The entry `docker.io` also matches images that name no registry, such as `nginx` or `library/nginx`. When the parameter is missing or empty, the policy allows every resource.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
