# Kubescape C-0225: Prefer using dedicated EKS Service Accounts

## Why this policy is required:
Every namespace gets a ServiceAccount called `default`, and every pod that does not name one runs as it. So `default` is shared by everything in the namespace, and nothing that runs as it can be told apart from anything else that runs as it.

Two things follow, and this policy checks both. Granting the `default` ServiceAccount extra permissions hands those permissions to every pod in the namespace, including ones added later by someone who has no idea the binding exists. And leaving `automountServiceAccountToken` on means the token is mounted into pods that never asked for an identity at all, so anything that reads the filesystem of a compromised container gets a usable credential.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* ClusterRoleBinding
* RoleBinding
* ServiceAccount

## What does this policy do:
This policy is two independent checks under one control ID, each matching different kinds.

On a RoleBinding or ClusterRoleBinding:
* The policy denies bindings to a ServiceAccount named `default`, to its fully qualified username, or to the Kubernetes group for all ServiceAccounts or all ServiceAccounts in one namespace. These groups include the default account even when the binding itself lives in another namespace.
* Kubernetes' API server can still reconcile its built-in bindings. The exemption requires both the API server's privileged loopback identity and the `kubernetes.io/bootstrapping: rbac-defaults` label. A live admission request supplies the identity.

On a ServiceAccount:
* For the account named `default`, the validator requires an explicit `automountServiceAccountToken: false` after mutation, on both creation and update.
* The companion mutating policy fills in a missing field on creation. Kubernetes' ServiceAccount controller can therefore provision the account automatically. An explicit `true` is still denied.
* Dedicated ServiceAccounts can set their own token automount behavior.

## How to satisfy it:
Give each workload that needs permissions its own ServiceAccount and bind permissions to that account. Set `automountServiceAccountToken: false` on existing default ServiceAccounts. The companion policy applies to new accounts, including accounts the controller recreates.

## Implementing this policy in the Cluster:
Install and bind mutation before enabling the validating binding with the `Deny` action. Kubernetes creates each default ServiceAccount without the field, so validation alone blocks that provisioning.

On Kubernetes 1.36 and later, install the [companion mutating policy and binding](/controls/C-0225/default-serviceaccount-mutation.yaml) from the same checkout as the validator.

```sh
kubectl apply -f controls/C-0225/default-serviceaccount-mutation.yaml
```

On clusters without the stable MutatingAdmissionPolicy API, use a mutating admission webhook to set the missing field to `false` on CREATE for the default ServiceAccount. Ensure the mutator covers every namespace where the validating binding applies. See the [Kubernetes mutating admission policy documentation](https://kubernetes.io/docs/reference/access-authn-authz/mutating-admission-policy/) and the [library installation instructions](https://github.com/kubescape/cel-admission-library#using-the-library).
