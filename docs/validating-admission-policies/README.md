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

Release artifacts are rendered from the overlays in `apis/`. Each overlay patches every bundled `ValidatingAdmissionPolicy` to the target `apiVersion`, but **API version alone does not guarantee a policy compiles on that cluster** (CEL feature availability depends on the cluster's CEL compatibility version).

| Overlay | Rendered `apiVersion` | Intended cluster |
|---|---|---|
| `apis/k8s-v1` | `admissionregistration.k8s.io/v1` | 1.30+ (GA) |
| `apis/k8s-v1beta1` | `admissionregistration.k8s.io/v1beta1` | 1.28/1.29 with the beta API enabled |
| `apis/k8s-v1alpha1` | `admissionregistration.k8s.io/v1alpha1` | 1.26–1.29 with the alpha API enabled (subset only; see below) |
| `apis/x-k8s-v1alpha1` | `admissionregistration.x-k8s.io/v1alpha1` | **not** served by stock Kubernetes (1.26 registers native alpha under `admissionregistration.k8s.io/v1alpha1`); only for a custom implementation/CRD serving the `admissionregistration.x-k8s.io` group (field/CEL compatibility depends on that implementation and is unverified here) |

Field/CEL constraints (counts for the 96 policies rendered by the overlays: 90 controls + 6 runtime-policies):

- `spec.variables`: 59 policies. Present in `v1beta1` and in `v1alpha1` from Kubernetes 1.28, but **not** in 1.26/1.27 alpha APIs.
- `validations[].messageExpression`: 44 policies. Present in `v1beta1` and in `v1alpha1` from Kubernetes 1.27; 1.26 alpha accepts only a static `message`.
- `spec.matchConditions`: 18 policies. Available from Kubernetes 1.27, including in `v1alpha1`.
- `quantity()` (7: C-0004, C-0050, C-0268, C-0269, C-0270, C-0271, C-0303) and CEL optional syntax `.?`/`orValue()`/`[?(...)]` (8: C-0013, C-0016, C-0017, C-0055, C-0197, C-0199, C-0201, C-0210) — 15 policies total — require CEL features **not** enabled by Kubernetes 1.28's default CEL compatibility (1.27). They compile with 1.29+ defaults (and on 1.30+).
- `validations[].reason` (C-0012) is available in every covered alpha/beta/GA API version.

**Compatibility summary (bundle content, native `admissionregistration.k8s.io` overlays):**

The counts are based on field and CEL-feature screening; the 1.27 admission
check and its limits are described below. They are not exhaustive runtime
verification on every Kubernetes release or resource kind.

- **1.30+ (`v1`) / 1.29 (`v1beta1`):** full bundle (96 policies).
- **1.28 (`v1beta1`/`v1alpha1`), default CEL compat:** 81 policies — exclude the 15 `quantity()`/optional-syntax policies above. The full bundle is **not** supported on 1.28 with default settings.
- **1.27 (`v1alpha1`):** 35 policies. Start with the 29 listed for 1.26 and add C-0203, C-0212, C-0225, C-0231, C-0262 and C-0263. All six use `messageExpression`. C-0225 and C-0231 also use `matchConditions`.
- **1.26 (`v1alpha1`):** 29 policies with static messages and no `matchConditions`, `variables`, `quantity()` or optional syntax. These are C-0018, C-0026, C-0034, C-0038, C-0041, C-0042, C-0048, C-0056, C-0061, C-0073, C-0074, C-0076, C-0077, C-0200, C-0280, C-0297, C-0305, C-0309, C-0311, C-0312, C-0313, C-0314, C-0315, C-0316, C-0327, and the runtime policies `attach`, `exec`, `hostmount` and `portforward`.
- **`apis/x-k8s-v1alpha1`:** applying this bundle to a stock Kubernetes 1.26–1.30 cluster fails because `admissionregistration.x-k8s.io` is not registered by upstream `kube-apiserver`. Compatibility for a cluster serving that non-native API group depends on that implementation and has not been verified here.

The 1.27 count covers the bundled `ValidatingAdmissionPolicy` objects. On Kubernetes 1.27.16 with the alpha API and feature gate enabled and the [ControlConfiguration CRD](../../configuration/policy-configuration-definition.yaml) installed, a strict server-side dry run accepted 35 policies. It rejected 59 for the unknown field `spec.variables` and two more (C-0199 and C-0201) for unsupported CEL optional syntax. This is an admission result, not proof that every expression works for every matched resource.

After creating those 35 policies in a disposable 1.27.16 cluster, the Kubernetes type checker reported `status.typeChecking.expressionWarnings` on 17 of them, including C-0203, C-0212 and C-0225. Some warnings concern expressions that match multiple resource kinds; their effect must be evaluated for each use case. With bindings enabled, one allowed and one denied request behaved as expected for each of the six newly included policies. This sample does not cover every resource kind or policy in the bundle. Inspect type-check warnings and test the policies against representative workloads before enforcing them.

To repeat the check on a fresh 1.27 cluster with those prerequisites, run the following from the repository root. Expect a nonzero exit status for the incompatible policies.

```sh
kubectl kustomize apis/k8s-v1alpha1 | kubectl create --dry-run=server --validate=strict -f - -o name
```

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
