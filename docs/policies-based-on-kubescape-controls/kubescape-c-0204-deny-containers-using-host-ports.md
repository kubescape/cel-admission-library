# Kubescape C-0204: Minimize the admission of containers which use HostPorts

## Why this policy is required:
Host ports connect containers directly to the host's network. This can bypass controls such as network policy.

There should be at least one admission control policy defined which does not permit containers which require the use of HostPorts.

If you need to run containers which require HostPorts, this should be defined in a separate policy and you should carefully check to ensure that only limited service accounts and users are given permission to use that policy.

## Severity Level: Medium

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* CronJob
* DaemonSet
* Deployment
* Job
* Pod
* ReplicaSet
* StatefulSet

## What does this policy do:
This policy denies resources with a nonzero `hostPort` in a container port declaration, including declarations on init containers. For Pods without host networking and for workload templates, containers with no ports, only `containerPort`, or `hostPort: 0` pass this check.

For a Pod with `spec.hostNetwork: true`, the Kubernetes API server defaults an omitted or zero `hostPort` to the declared `containerPort` on regular and init containers. The policy therefore denies a host-networked Pod with a nonzero `containerPort` even when `hostPort` is omitted or set to `0`. A host-networked Pod with no port declarations passes this check. See the [Kubernetes Pod API reference](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/#PodSpec).

Kubernetes applies this default before evaluating Pod admission. A workload template, such as a Deployment or CronJob template, may pass this check with `hostNetwork: true` and only `containerPort` set, while the Pods created from it are denied if the policy also applies to those Pods.

## How this relates to C-0044:
Both policies check regular and init containers and handle host-networked Pod ports the same way. C-0204 also includes ephemeral containers in its check and matches requests to the `pods/ephemeralcontainers` subresource. Kubernetes forbids port declarations on ephemeral containers, but C-0204 can deny an update to that subresource if an existing regular or init container uses a host port.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
