# Kubescape C-0076: Deny resources without configured list of labels not set

## Why this policy is required:
It is recommended to set labels that identify semantic attributes of your application or deployment. For example, { app: myapp, tier: frontend, phase: test, deployment: v3 }. These labels can used to assign policies to logical groups of the deployments as well as for presentation and tracking purposes.

## Severity Level: Low

## Configuration Parameters:
* [recommendedLabels](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#recommendedlabels)

## Resources this policy could be applied to:
* CronJob
* DaemonSet
* Deployment
* Job
* Pod
* ReplicaSet
* StatefulSet

## What does this policy do:
This Policy checks if resource sets the labels defined in the configurable [recommendedLabels](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#recommendedlabels). If not set, the resource is denied from being deployed in the cluster.

## CronJobs and the Jobs they create:
For a CronJob, this policy checks the CronJob's own labels and the labels of its Pod template (`spec.jobTemplate.spec.template.metadata.labels`), the same way the Rego control does.

If a binding also matches Jobs, each Job the CronJob schedules is checked on its own, and its `metadata.labels` come from the CronJob's `spec.jobTemplate.metadata.labels`:
* If you set `spec.jobTemplate.metadata.labels`, include a label from [recommendedLabels](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#recommendedlabels). Otherwise the CronJob is admitted, but every Job it schedules is denied.
* If you leave `spec.jobTemplate.metadata.labels` unset, Kubernetes gives the Job the labels of its Pod template, so the Job is admitted too.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)