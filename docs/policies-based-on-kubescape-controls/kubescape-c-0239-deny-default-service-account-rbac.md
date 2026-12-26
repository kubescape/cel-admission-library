# Kubescape C-0239: Prefer using dedicated AKS Service Accounts

## Why this policy is required:
Every namespace gets a ServiceAccount called `default`, and every pod that does not name one runs as it. Binding extra roles or cluster roles to the `default` ServiceAccount grants those permissions to every pod in the namespace that does not specify a dedicated ServiceAccount, including workloads added later.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* ClusterRoleBinding
* RoleBinding

## What does this policy do:
On a RoleBinding or ClusterRoleBinding:
* The policy denies bindings to a ServiceAccount named `default`, to its fully qualified username (`system:serviceaccount:<namespace>:default`), or to the Kubernetes group for all ServiceAccounts (`system:serviceaccounts`) or all ServiceAccounts in one namespace (`system:serviceaccounts:<namespace>`). These groups include the default account even when the binding itself lives in another namespace.
* Kubernetes' API server can still reconcile its built-in bindings. The exemption requires both the API server's privileged loopback identity (`system:apiserver` in `system:masters`) and the `kubernetes.io/bootstrapping: rbac-defaults` label.

## How to satisfy it:
Create a dedicated ServiceAccount for each workload that needs Kubernetes API permissions and bind roles or cluster roles to that dedicated account instead of `default`.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
