# Kubescape C-0044: Deny resources with hostPort set

## Why this policy is required:
Workloads (like pod, deployment, etc) that contain a container with hostport. The problem that arises is that if the scale of your workload is larger than the number of nodes in your Kubernetes cluster, the deployment fails. And any two workloads that specify the same HostPort cannot be deployed to the same node. In addition, if the host where your pods are running becomes unavailable, Kubernetes reschedules the pods to different nodes. Thus, if the IP address for your workload changes, external clients of your application will lose access to the pod. The same thing happens when you restart your pods — Kubernetes reschedules them to a different node if available.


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
This policy denies resources with a nonzero `hostPort` in a regular or init container port declaration. For Pods without host networking and for workload templates, containers with no ports, only `containerPort`, or `hostPort: 0` pass this check.

For a Pod with `spec.hostNetwork: true`, the Kubernetes API server defaults an omitted or zero `hostPort` to the declared `containerPort` on regular and init containers. The policy therefore denies a host-networked Pod with a nonzero `containerPort` even when `hostPort` is omitted or set to `0`. A host-networked Pod with no port declarations passes this check. See the [Kubernetes Pod API reference](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/#PodSpec).

Kubernetes applies this default before evaluating Pod admission. A workload template, such as a Deployment or CronJob template, may pass this check with `hostNetwork: true` and only `containerPort` set, while the Pods created from it are denied if the policy also applies to those Pods.

Ephemeral containers (added with `kubectl debug`) are not checked, because the Kubernetes API does not allow ports on ephemeral containers and rejects them before this policy runs. This policy also does not match the `pods/ephemeralcontainers` subresource, so it does not evaluate requests that add an ephemeral debug container to a Pod, even when the Pod's existing containers use `hostPort`.

`kubectl debug --copy-to` and node debugging (`kubectl debug node/<node>`) work differently: they create a new Pod with a normal `pods` CREATE request, and this policy does evaluate that request. A `--copy-to` Pod includes the ports of the containers and init containers it copies, so it is denied if a copied container or init container still has a nonzero `hostPort`. With `--keep-init-containers=false`, kubectl leaves the init containers out of the copy (except with the deprecated `legacy` profile), so a nonzero `hostPort` that only an init container has is not copied and does not cause a denial.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
