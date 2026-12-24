# Kubescape C-0306: Deny Images Not Pinned to a Digest

## Why this policy is required:
A tag can be moved to a different image after it was reviewed or its signature was verified. A digest always refers to the same content.

## Severity Level: Low

## Configuration Parameters:
* `imageDigestExemptRepositories`: repositories whose images do not need a digest. An entry matches the repository itself and anything that follows it after `/`, `:` or `@`, so `registry.example.com/app` does not exempt `registry.example.com/app-other`. Empty by default.

## Resources this policy could be applied to:
* Pod
* Deployment
* ReplicaSet
* DaemonSet
* StatefulSet
* Job
* CronJob

## What does this policy do:
This policy denies a workload when any container, init container or ephemeral container has an image that does not end in a digest. `sha256`, `sha512` and `blake3` digests must have their exact length in lowercase hexadecimal; other algorithms must follow the OCI digest form.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
