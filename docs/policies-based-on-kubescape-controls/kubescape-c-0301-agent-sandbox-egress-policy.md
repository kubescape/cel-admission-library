# Kubescape C-0301: Agent Sandbox egress policy enforcement

## Why this policy is required:
With managed networking, the Agent Sandbox controller builds the network policy for each sandbox, and the managed default allows egress to the public internet. A sandbox runs code that is often untrusted, and open egress lets that code send data out or fetch more payloads. A SandboxTemplate has to define its own network policy and keep every egress rule scoped to named destinations.

## Severity Level: High

## Configuration Parameters:
This policy is not configurable.

## Resources this policy could be applied to:
* SandboxTemplate (`extensions.agents.x-k8s.io/v1beta1`)

## What does this policy do:
This Policy denies a SandboxTemplate when:
* `spec.networkPolicyManagement` is set to anything other than `Managed`. An omitted or `null` value means `Managed`.
* `spec.networkPolicy` is missing or `null`, or is not an object.
* `spec.networkPolicy.egress` is set and is not a list.
* an egress rule has no scoped destination. A rule is scoped when its `to` list is not empty and every entry names a destination: an `ipBlock` whose `cidr` has a prefix length above 0, or a `podSelector` or `namespaceSelector` with a non-empty `matchLabels` or `matchExpressions`. A rule without `to`, an empty peer, an empty selector and a universal CIDR (even with `except` ranges) are not scoped. Every CIDR with a prefix length of 0 is universal, however it is written, so `0.0.0.0/0`, `::/0`, `0::/0`, `0:0:0:0:0:0:0:0/0` and `10.0.0.0/0` are all rejected.

A network policy with no egress rules (an empty list, a missing `egress` or a `null` `egress`) is allowed, because it grants no egress beyond the default deny. See also C-0314, which only requires the policy to be managed, and C-0315, which in strict mode requires `egress` to be an empty list.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
