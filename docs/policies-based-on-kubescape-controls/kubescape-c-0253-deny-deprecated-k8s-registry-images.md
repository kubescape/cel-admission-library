# Kubescape C-0253: Deny Images From the Deprecated Kubernetes Registry

## Why this policy is required:
The `k8s.gcr.io` registry is deprecated and frozen. Kubernetes images are published to `registry.k8s.io`.

## Severity Level: Medium

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Pod
* Deployment
* ReplicaSet
* DaemonSet
* StatefulSet
* Job
* CronJob

## What does this policy do:
This policy denies a workload in the `kube-system` namespace when a container image starts with `k8s.gcr.io/`. Init containers are checked too, and ephemeral containers are checked on Pods. Workloads in other namespaces are not checked.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
