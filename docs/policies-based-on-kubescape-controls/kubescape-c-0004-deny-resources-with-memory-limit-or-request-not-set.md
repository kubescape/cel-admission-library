# Kubescape C-0004: Deny Resources with memory limit or request not set

## Severity Level: High

## Configuration Parameters:
* [memoryRequestMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_request_min).
* [memoryRequestMax](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_request_max).
* [memoryLimitMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_limit_min).
* [memoryLimitMax](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_limit_max).

## Resources this policy could be applied to:
* CronJob
* DaemonSet
* Deployment
* Job
* Pod
* ReplicaSet
* StatefulSet

## What does this policy do:
### This Policy checks for every container and init container in the resource, including native sidecars (init containers with `restartPolicy: Always`):
* If `resources.requests.memory` is set.
* If `resources.requests.memory` >= [memoryRequestMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_request_min).
* If `resources.requests.memory` <= [memoryRequestMax](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_request_max).

* If `resources.limits.memory` is set.
* If `resources.limits.memory` >= [memoryLimitMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_limit_min).
* If `resources.limits.memory` <= [memoryLimitMax](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_limit_max).

If any of the above checks fail, the resource is denied from being deployed in the cluster.

The shipped parameters set the minimum to `0` and leave the maximum empty, which matches the Rego defaults. An empty maximum means no upper bound, so by default only the presence of each field is enforced. Set the minimum and maximum in the `ControlConfiguration` to enforce a range.

The minimum values apply to init containers too, so a small init container that runs one short command still needs a memory request of at least [memoryRequestMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_request_min) and a memory limit of at least [memoryLimitMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_limit_min).

Ephemeral containers (added with `kubectl debug`) are not checked, because the Kubernetes API does not allow `resources` on ephemeral containers.

Container resources can also change in place, through the `pods/resize` subresource. The policy matches that subresource too, so a resize that moves a container outside the configured range is denied like any other update.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)