# Kubescape C-0012: Deny if application credentials found in configuration files

## Why this policy is required:
Developers store secrets in the Kubernetes configuration files, such as environment variables in the pod configuration. Such behavior is commonly seen in clusters that are monitored by Azure Security Center. Attackers who have access to those configurations, by querying the API server or by accessing those files on the developer’s endpoint, can steal the stored secrets and use them.Note, this control is configurable. See below the details.

## Severity Level: High

## Configuration Parameters:
* [sensitiveValues](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#sensitivevalues)
* [sensitiveValuesAllowed](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#sensitivevaluesallowed)
* [sensitiveKeyNames](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#sensitivekeynames)
* [sensitiveKeyNamesAllowed](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#sensitivekeynames)

## Resources this policy could be applied to:
* ConfigMap
* CronJob
* DaemonSet
* Deployment
* Job
* Pod
* ReplicaSet
* StatefulSet

## What does this policy do:
### This Policy checks for every container (regular, init, and ephemeral containers added with `kubectl debug`) in the resource:
* If pod has sensitive information in environment variables, by using list of known sensitive key names and values.
  * Values are matched against `sensitiveValues` without regard to case, as in the Rego control.
  * An environment variable whose value starts with `/` is a file path and is not reported, whether its name matches `sensitiveKeyNames` or its value matches `sensitiveValues`.

### This Policy checks for every configMap in the resource:
* If configMap contains sensitive information.
  * Values are matched against `sensitiveValues` case-sensitively, and the file path exception does not apply, as in the Rego control.

## A note on `kubectl debug`:
This policy checks every container in the Pod, not only the new debug container. By default, `kubectl debug` adds the debug container by updating the existing Pod, so the request is denied if any of the Pod's existing containers have sensitive environment variables that this policy does not permit, for example because the Pod was created before this policy was bound. A `--custom` profile can add environment variables to the new debug container, so the request is also denied if the profile adds a sensitive one that this policy does not permit. An environment variable is permitted when its value is listed in `sensitiveValuesAllowed`, its name matches a regular expression in `sensitiveKeyNamesAllowed`, or its value starts with `/` (a file path), even if its name or value matches `sensitiveKeyNames` or `sensitiveValues`. An environment variable with no `value` or an empty `value` is also permitted, even if its name matches `sensitiveKeyNames` and neither allow list matches it. This includes one that gets its value through `valueFrom`, for example from a Secret or ConfigMap key; this policy does not read that key when it checks the container.

`kubectl debug --copy-to` instead creates a new Pod that copies the original Pod's containers and, by default, its init containers. This policy checks that new Pod when it is created, so it is denied if any copied container has a sensitive environment variable that this policy does not permit.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)