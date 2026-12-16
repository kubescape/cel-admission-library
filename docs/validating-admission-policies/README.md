# Introduction to Kubernetes Validating Admission Policies

## Cluster

[Validating Admission Policies](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) have been introduced in Kubernetes 1.26 and they are under feature-gate. This feature was released for GA in Kubernetes 1.30 (without feature-gate).

### Older Kubernetes versions (1.26 throughout 1.29)

You need to enable the feature-gate in the API Server. In order to enable them:
* turn on `ValidatingAdmissionPolicy` feature gate
* turn on `admissionregistration.k8s.io/v1alpha1` or `admissionregistration.k8s.io/v1beta1` depending on whether you are using 1.26/1.27 (alpha) or 1.28 (beta)

For minikube users, this is an example of how to enable:

```bash
minikube start --kubernetes-version=v1.28.0-rc.1 --extra-config=apiserver.runtime-config=admissionregistration.k8s.io/v1beta1  --feature-gates='ValidatingAdmissionPolicy=true'
```

### Newer versions (1.30 and above)

You don't need to do anything, *VAP* is available out of the box 😉

### Release bundles and version-specific limitations

Release artifacts are rendered from the overlays in `apis/`. Each overlay now patches every bundled `ValidatingAdmissionPolicy`, including policies authored with the GA `v1` API:

| Overlay | Rendered `apiVersion` | Intended cluster |
|---|---|---|
| `apis/k8s-v1` | `admissionregistration.k8s.io/v1` | 1.30 and above (GA) |
| `apis/k8s-v1beta1` | `admissionregistration.k8s.io/v1beta1` | 1.28/1.29 with the beta API enabled |
| `apis/k8s-v1alpha1` | `admissionregistration.k8s.io/v1alpha1` | 1.28/1.29 with the alpha API enabled; see field limits below for 1.26/1.27 |
| `apis/x-k8s-v1alpha1` | `admissionregistration.x-k8s.io/v1alpha1` | early alpha clusters; same field limits as `v1alpha1` below |

The embedded policy fields also matter, not just `apiVersion`:

- `spec.variables` is used by 40 of the 76 bundled policies. It exists in `v1beta1` and in `v1alpha1` from Kubernetes 1.28, but not in the 1.26/1.27 alpha APIs. Do not apply those policies to 1.26/1.27 clusters.
- `validations[].messageExpression` is used by 42 policies. It exists in `v1beta1` and in `v1alpha1` from Kubernetes 1.27; 1.26 alpha clusters only accept a static `message`.
- 30 policies use neither field and are the compatible subset for 1.26/1.27 alpha clusters. All 76 policies are supported by the `v1beta1` (1.28/1.29) and `v1` (1.30+) bundles.
- `validations[].reason` (used by C-0012) is available in every alpha, beta and GA API version covered by these overlays.

`scripts/verify-release-bundles.sh` renders every overlay and checks that its policies use the expected API version. It runs in CI and before release artifacts are created:

```sh
./scripts/verify-release-bundles.sh
```

## Overview

We suggest reading:
* [Validating Admission Policies](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/)
* [Common Expression Language - CEL](https://github.com/google/cel-spec/)
* [Feature design by SIG-api-machinery](https://github.com/kubernetes/enhancements/tree/master/keps/sig-api-machinery/3488-cel-admission-control#alpha)

## Check it out in action

Create a namespace for playing with the feature and label it
```bash
kubectl create namespace vap-playground
kubectl label namespace vap-playground vap=enabled
```

Here is an example policy for denying Pods without `app` label:
```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: deny-pods-without-app-label
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
    - apiGroups:   [""]
      apiVersions: ["v1"]
      operations:  ["CREATE", "UPDATE"]
      resources:   ["pods"]
  validations:
    - expression: "has(object.metadata.labels) && has(object.metadata.labels.app)"
      message: "Pods must have app label!"
```
Note the `matchConstraints`. This definition means that this policy is only applicable to Pod objects. The `validation` part contains the CEL expression which is a boolean query on the object which is subject of this admission policy.

You can apply this directly with:
```bash
kubectl apply -f https://raw.githubusercontent.com/kubescape/cel-admission-library/main/docs/validating-admission-policies/deny-pods-without-app-label-policy.yaml
```

In order to apply this policy on a namespace, you have to create a binding. Here is a binding to namespaces with the label `vap: enabled`

```yaml
apiVersion: admissionregistration.k8s.io/v1beta1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: deny-pods-without-app-label-binding
spec:
  policyName: deny-pods-without-app-label
  matchResources:
    namespaceSelector:
      matchLabels:
        vap: enabled
```

Note that using `policyName` this binding object points to `deny-pods-without-app-label` and applies this policy only to objects in namespaces with the above label.

You can apply this directly with:
```bash
kubectl apply -f https://raw.githubusercontent.com/kubescape/cel-admission-library/main/docs/validating-admission-policies/deny-pods-without-app-label-policy-binding.yaml
```

If you now trying to create a pod inside this namespace without a label, you should be denied.

Check this out:
```bash
kubectl -n vap-playground  run nginx --image=nginx
```
It should be denied with:
```
The pods "nginx" is invalid: : ValidatingAdmissionPolicy 'deny-pods-without-app-label' with binding 'deny-pods-without-app-label-binding' denied request: Pods must have app label!
```

On the other hand, if you create it with `app` label
```
kubectl -n vap-playground  run nginx --image=nginx --labels="app=nginx"
```
it will work:
```
pod/nginx created
```