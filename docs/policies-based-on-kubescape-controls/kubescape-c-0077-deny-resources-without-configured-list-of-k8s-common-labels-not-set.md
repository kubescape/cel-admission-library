# Kubescape C-0077: Deny resources without configured list of k8s common labels not set.

## Why this policy is required:
Kubernetes common labels help manage and monitor Kubernetes cluster using different tools such as kubectl, dashboard and others in an interoperable way. Refer to [this link](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/) for more information.

## Severity Level: Low

## Configuration Parameters:
* [k8sRecommendedLabels]( https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#k8srecommendedlabels)

## Resources this policy could be applied to:
* CronJob
* DaemonSet
* Deployment
* Job
* Pod
* ReplicaSet
* StatefulSet

## What does this policy do:
This Policy checks if resource sets the labels defined in the configurable [k8sRecommendedLabels](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#k8srecommendedlabels). If not set, the resource is denied from being deployed in the cluster.

## CronJobs and the Jobs they create:
For a CronJob, this policy checks the CronJob's own labels and the labels of its Pod template (`spec.jobTemplate.spec.template.metadata.labels`), the same way the Rego control does.

If a binding also matches Jobs, each Job the CronJob schedules is checked on its own, and its `metadata.labels` come from the CronJob's `spec.jobTemplate.metadata.labels`:
* If you set `spec.jobTemplate.metadata.labels`, include a label from [k8sRecommendedLabels](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#k8srecommendedlabels). Otherwise the CronJob is admitted, but every Job it schedules is denied.
* If you leave `spec.jobTemplate.metadata.labels` unset, Kubernetes gives the Job the labels of its Pod template, so the Job is admitted too.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)