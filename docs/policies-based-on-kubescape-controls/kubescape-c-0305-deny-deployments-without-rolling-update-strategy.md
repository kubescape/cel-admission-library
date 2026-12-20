# Kubescape C-0305: Deny Deployments Without a Rolling Update Strategy

## Why this policy is required:
A Deployment that uses the `Recreate` strategy stops all of its Pods before it starts the new ones, which interrupts the service on every update.

## Severity Level: Low

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Deployment

## What does this policy do:
This policy denies a Deployment whose `spec.strategy.type` is set to anything other than `RollingUpdate`. A Deployment that does not set the type is allowed, because Kubernetes defaults it to `RollingUpdate`.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
