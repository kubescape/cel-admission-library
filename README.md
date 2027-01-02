# Kubescape Validating Admission Policy library

This is a library of policies based on [Kubescape controls](https://kubescape.io/docs/controls/) ready for use with [Kubernetes Validating Admission Policies](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/). In this library, Kubescape controls have been re-implemented in [CEL](https://github.com/google/cel-spec/) for your convenience.

## Using the library

Kubernetes Validating Admission Policy (or *VAP*) feature was released as a GA feature in version 1.30 and it is a releatively new feature (this library supports alpha and beta versions as well). Before you start playing with it, make sure you have a cluster that supports this feature. Look [here](docs/validating-admission-policies/README.md) for _how to _set up_ a playground_ even for pre-1.30 versions.*

Install latest the release of the library (`v1` version of *VAP*):
```bash
# Install configuration CRD
kubectl apply -f https://github.com/kubescape/cel-admission-library/releases/latest/download/policy-configuration-definition.yaml
# Install basic configuration
kubectl apply -f https://github.com/kubescape/cel-admission-library/releases/latest/download/basic-control-configuration.yaml
# Install policies
kubectl apply -f https://github.com/kubescape/cel-admission-library/releases/latest/download/kubescape-validating-admission-policies.yaml
```

You're good to start to use it 😎

You can apply policies to objects, for example, to apply control [C-0016](https://kubescape.io/docs/controls/c-0016/) (deny `allowPrivilegeEscalation` on containers) on workloads in the namespace with label `policy=enforced` just run this:

```bash
# Creating a binding
kubectl apply -f - <<EOT
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: c0016-binding
spec:
  policyName: kubescape-c-0016-allow-privilege-escalation
  paramRef:
    name: basic-control-configuration
    parameterNotFoundAction: Deny
  validationActions:
  - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        policy: enforced
EOT
# Creating a namespace for running the example
kubectl create namespace policy-example
kubectl label namespace policy-example policy=enforced
# The next line should fail
kubectl -n policy-example run nginx --image=nginx --restart=Never
```

## Library items
| Control ID | Name | Policy name | Configuration parameter |
| --- | --- | --- | --- |
| [C-0129](https://kubescape.io/docs/controls/c-0129/) | Ensure that the API Server --profiling argument is set to false | [kubescape-c-0129-deny-api-server-profiling-enabled](/docs/policies-based-on-kubescape-controls/kubescape-c-0129-deny-api-server-profiling-enabled.md) | not configurable |
| [C-0130](https://kubescape.io/docs/controls/c-0130/) | Ensure that the API Server --audit-log-path argument is set | [kubescape-c-0130-deny-api-server-without-audit-log-path](/docs/policies-based-on-kubescape-controls/kubescape-c-0130-deny-api-server-without-audit-log-path.md) | not configurable |
| [C-0131](https://kubescape.io/docs/controls/c-0131/) | Ensure that the API Server --audit-log-maxage argument is set to 30 or as appropriate | [kubescape-c-0131-deny-api-server-audit-log-maxage-too-low](/docs/policies-based-on-kubescape-controls/kubescape-c-0131-deny-api-server-audit-log-maxage-too-low.md) | not configurable |
| [C-0132](https://kubescape.io/docs/controls/c-0132/) | Ensure that the API Server --audit-log-maxbackup argument is set to 10 or as appropriate | [kubescape-c-0132-flag-api-server-audit-log-maxbackup](/docs/policies-based-on-kubescape-controls/kubescape-c-0132-flag-api-server-audit-log-maxbackup.md) | not configurable |
| [C-0133](https://kubescape.io/docs/controls/c-0133/) | Ensure that the API Server --audit-log-maxsize argument is set to 100 or as appropriate | [kubescape-c-0133-flag-api-server-audit-log-maxsize](/docs/policies-based-on-kubescape-controls/kubescape-c-0133-flag-api-server-audit-log-maxsize.md) | not configurable |
| [C-0134](https://kubescape.io/docs/controls/c-0134/) | Ensure that the API Server --request-timeout argument is set as appropriate | [kubescape-c-0134-flag-api-server-request-timeout](/docs/policies-based-on-kubescape-controls/kubescape-c-0134-flag-api-server-request-timeout.md) | not configurable |
| [C-0135](https://kubescape.io/docs/controls/c-0135/) | Ensure that the API Server --service-account-lookup argument is set to true | [kubescape-c-0135-deny-api-server-service-account-lookup-disabled](/docs/policies-based-on-kubescape-controls/kubescape-c-0135-deny-api-server-service-account-lookup-disabled.md) | not configurable |
| [C-0160](https://kubescape.io/docs/controls/c-0160/) | Ensure that a minimal audit policy is created | [kubescape-c-0160-deny-api-server-without-audit-policy-file](/docs/policies-based-on-kubescape-controls/kubescape-c-0160-deny-api-server-without-audit-policy-file.md) | not configurable |
| [C-0253](https://kubescape.io/docs/controls/c-0253/) | Deprecated Kubernetes image registry | [kubescape-c-0253-deny-deprecated-k8s-registry-images](/docs/policies-based-on-kubescape-controls/kubescape-c-0253-deny-deprecated-k8s-registry-images.md) | not configurable |
| [C-0297](https://kubescape.io/docs/controls/c-0297/) | Agent Sandbox runtime isolation | [kubescape-c-0297-agent-sandbox-runtime-isolation](/docs/policies-based-on-kubescape-controls/kubescape-c-0297-agent-sandbox-runtime-isolation.md) | [hardenedSandboxRuntimeClasses](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#hardenedsandboxruntimeclasses) |
| [C-0301](https://kubescape.io/docs/controls/c-0301/) | Agent Sandbox egress policy enforcement | [kubescape-c-0301-agent-sandbox-egress-policy](/docs/policies-based-on-kubescape-controls/kubescape-c-0301-agent-sandbox-egress-policy.md) | not configurable |
| [C-0303](https://kubescape.io/docs/controls/c-0303/) | Agent Sandbox resource ceilings | [kubescape-c-0303-agent-sandbox-resource-ceilings](/docs/policies-based-on-kubescape-controls/kubescape-c-0303-agent-sandbox-resource-ceilings.md) | `sandboxCpuLimitMax`, `sandboxMemoryLimitMax` |
| [C-0304](https://kubescape.io/docs/controls/c-0304/) | Agent Sandbox image provenance | [kubescape-c-0304-agent-sandbox-image-provenance](/docs/policies-based-on-kubescape-controls/kubescape-c-0304-agent-sandbox-image-provenance.md) | [imageRepositoryAllowList](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#imagerepositoryallowlist), `floatingImageTags` |
| [C-0305](https://kubescape.io/docs/controls/c-0305/) | No rolling update strategy | [kubescape-c-0305-deny-deployments-without-rolling-update-strategy](/docs/policies-based-on-kubescape-controls/kubescape-c-0305-deny-deployments-without-rolling-update-strategy.md) | not configurable |
| [C-0306](https://kubescape.io/docs/controls/c-0306/) | Images not pinned to digest | [kubescape-c-0306-deny-images-not-pinned-to-digest](/docs/policies-based-on-kubescape-controls/kubescape-c-0306-deny-images-not-pinned-to-digest.md) | `imageDigestExemptRepositories` |
| [C-0309](https://kubescape.io/docs/controls/c-0309/) | Agent Sandbox service account token isolation | [kubescape-c-0309-agent-sandbox-token-automount](/docs/policies-based-on-kubescape-controls/kubescape-c-0309-agent-sandbox-token-automount.md) | not configurable |
| [C-0311](https://kubescape.io/docs/controls/c-0311/) | Agent Sandbox container resource limits | [kubescape-c-0311-agent-sandbox-container-limits](/docs/policies-based-on-kubescape-controls/kubescape-c-0311-agent-sandbox-container-limits.md) | not configurable |
| [C-0312](https://kubescape.io/docs/controls/c-0312/) | Agent runtime image digest pinning | [kubescape-c-0312-agent-sandbox-image-digests](/docs/policies-based-on-kubescape-controls/kubescape-c-0312-agent-sandbox-image-digests.md) | not configurable |
| [C-0313](https://kubescape.io/docs/controls/c-0313/) | Agent runtime image registries | [kubescape-c-0313-agent-sandbox-image-registries](/docs/policies-based-on-kubescape-controls/kubescape-c-0313-agent-sandbox-image-registries.md) | [imageRepositoryAllowList](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#imagerepositoryallowlist) |
| [C-0314](https://kubescape.io/docs/controls/c-0314/) | Agent Sandbox managed network policy | [kubescape-c-0314-agent-sandbox-managed-networking](/docs/policies-based-on-kubescape-controls/kubescape-c-0314-agent-sandbox-managed-networking.md) | not configurable |
| [C-0315](https://kubescape.io/docs/controls/c-0315/) | Agent Sandbox strict egress policy | [kubescape-c-0315-agent-sandbox-strict-egress](/docs/policies-based-on-kubescape-controls/kubescape-c-0315-agent-sandbox-strict-egress.md) | `agentSandboxEgressMode` |
| [C-0316](https://kubescape.io/docs/controls/c-0316/) | Agent Sandbox claim override restrictions | [kubescape-c-0316-agent-sandbox-claim-overrides](/docs/policies-based-on-kubescape-controls/kubescape-c-0316-agent-sandbox-claim-overrides.md) | not configurable |
| [C-0317](https://kubescape.io/docs/controls/c-0317/) | Agent Substrate Worker Pod resource ceilings | [kubescape-c-0317-agent-substrate-worker-pod-resource-ceilings](/docs/policies-based-on-kubescape-controls/kubescape-c-0317-agent-substrate-worker-pod-resource-ceilings.md) | [cpuLimitMax](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#cpu_limit_max), [memoryLimitMax](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_limit_max) |
| [C-0327](https://kubescape.io/docs/controls/c-0327/) | Kagent MCP server unauthenticated | [kubescape-c-0327-kagent-mcp-server-unauthenticated](/docs/policies-based-on-kubescape-controls/kubescape-c-0327-kagent-mcp-server-unauthenticated.md) | not configurable |
| [C-0001](https://kubescape.io/docs/controls/c-0001/) | Forbidden Container Registries | [kubescape-c-0001-deny-forbidden-container-registries](/docs/policies-based-on-kubescape-controls/kubescape-c-0001-deny-forbidden-container-registries.md) | [untrustedRegistries](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#untrustedregistries) |
| [C-0004](https://kubescape.io/docs/controls/c-0004/) | Resources memory limit and request | [kubescape-c-0004-deny-resources-with-memory-limit-or-request-not-set](/docs/policies-based-on-kubescape-controls/kubescape-c-0004-deny-resources-with-memory-limit-or-request-not-set.md) | [memoryRequestMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_request_min), [memoryRequestMax](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_request_max), [memoryLimitMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_limit_min), [memoryLimitMax](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_limit_max) |
| [C-0009](https://kubescape.io/docs/controls/c-0009/) | Resource limits | [kubescape-c-0009-deny-resources-with-memory-or-cpu-limit-not-set](/docs/policies-based-on-kubescape-controls/kubescape-c-0009-deny-resources-with-memory-or-cpu-limit-not-set.md) | not configurable |
| [C-0012](https://kubescape.io/docs/controls/c-0012/) | Applications credentials in configuration files | [kubescape-c-0012-deny-resources-with-sensitive-information-in-environment-variables](/docs/policies-based-on-kubescape-controls/kubescape-c-0012-deny-resources-with-sensitive-information-in-environment-variables.md) | [sensitiveValues](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#sensitivekeynames), [sensitiveValuesAllowed](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#sensitivevaluesallowed), [sensitiveKeyNames](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#sensitivekeynames), [sensitiveKeyNamesAllowed](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#sensitivekeynames) |
| [C-0013](https://kubescape.io/docs/controls/c-0013/) | Non-root containers | [kubescape-c-0013-deny-resources-with-capability-to-run-as-root](/docs/policies-based-on-kubescape-controls/kubescape-c-0013-deny-resources-with-capability-to-run-as-root.md) | not configurable | 
| [C-0016](https://kubescape.io/docs/controls/c-0016/) | Allow privilege escalation | [kubescape-c-0016-allow-privilege-escalation](/docs/policies-based-on-kubescape-controls/kubescape-c-0016-allow-privilege-escalation.md) | not configurable |
| [C-0017]( https://kubescape.io/docs/controls/c-0017/) | Immutable container filesystem | [kubescape-c-0017-deny-resources-with-mutable-container-filesystem](/docs/policies-based-on-kubescape-controls/kubescape-c-0017-deny-resources-with-mutable-container-filesystem.md) | not configurable |
| [C-0018](https://kubescape.io/docs/controls/c-0018/) | Configured readiness probe | [kubescape-c-0018-deny-resources-without-configured-readiness-probes](/docs/policies-based-on-kubescape-controls/kubescape-c-0018-deny-resources-without-configured-readiness-probes.md) | not configurable |
| [C-0198](https://kubescape.io/docs/controls/c-0198/) | Deny root containers | [kubescape-c-0198-deny-root-containers](/docs/policies-based-on-kubescape-controls/kubescape-c-0198-deny-root-containers.md) | not configurable |
| [C-0199](https://kubescape.io/docs/controls/c-0199/) | Deny NET_RAW capability | [kubescape-c-0199-deny-net-raw-capability](/docs/policies-based-on-kubescape-controls/kubescape-c-0199-deny-net-raw-capability.md) | not configurable |
| [C-0020](https://kubescape.io/docs/controls/c-0020/) | Mount service principal | [kubescape-c-0020-deny-resources-having-volumes-with-potential-access-to-known-cloud-credentials](/docs/policies-based-on-kubescape-controls/kubescape-c-0020-deny-resources-having-volumes-with-potential-access-to-known-cloud-credentials.md) | [cloudProvider](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/) |
| [C-0026](https://kubescape.io/docs/controls/c-0026/) | Kubernetes CronJob | [kubescape-c-0026-deny-cronjobs](/docs/policies-based-on-kubescape-controls/kubescape-c-0026-deny-cronjobs.md) | not configurable |
| [C-0034](https://kubescape.io/docs/controls/c-0034/) | Automatic mapping of service account | [kubescape-c-0034-deny-resources-with-automount-service-account-token-enabled](/docs/policies-based-on-kubescape-controls/kubescape-c-0034-deny-resources-with-automount-service-account-token-enabled.md) | not configurable |
| [C-0038](https://kubescape.io/docs/controls/c-0038/) | Host PID/IPC privileges | [kubescape-c-0038-deny-resources-with-host-ipc-or-pid-privileges](/docs/policies-based-on-kubescape-controls/kubescape-c-0038-deny-resources-with-host-ipc-or-pid-privileges.md) | not configurable |
| [C-0041](https://kubescape.io/docs/controls/c-0041/) | HostNetwork access | [kubescape-c-0041-deny-resources-with-host-network-access](/docs/policies-based-on-kubescape-controls/kubescape-c-0041-deny-resources-with-host-network-access.md) | not configurable |
| [C-0042](https://kubescape.io/docs/controls/c-0042/) | SSH server running inside container | [kubescape-c-0042-deny-resources-with-ssh-server-running](/docs/policies-based-on-kubescape-controls/kubescape-c-0042-deny-resources-with-ssh-server-running.md) | not configurable |
| [C-0044](https://kubescape.io/docs/controls/c-0044/) | Container hostPort | [kubescape-c-0044-deny-resources-with-host-port](/docs/policies-based-on-kubescape-controls/kubescape-c-0044-deny-resources-with-host-port.md) | not configurable |
| [C-0045](https://kubescape.io/docs/controls/c-0045/) | Writable hostPath mount | [kubescape-c-0045-deny-workloads-with-hostpath-volumes-readonly-not-false](/docs/policies-based-on-kubescape-controls/kubescape-c-0045-deny-workloads-with-hostpath-volumes-readonly-not-false.md) | not configurable |
| [C-0046](https://kubescape.io/docs/controls/c-0046/) | Insecure capabilities | [kubescape-c-0046-deny-resources-with-insecure-capabilities](/docs/policies-based-on-kubescape-controls/kubescape-c-0046-deny-resources-with-insecure-capabilities.md) | [insecureCapabilities](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#insecurecapabilities) |
| [C-0048](https://kubescape.io/docs/controls/c-0048/) | HostPath mount | [kubescape-c-0048-deny-workloads-with-hostpath-mounts](/docs/policies-based-on-kubescape-controls/kubescape-c-0048-deny-workloads-with-hostpath-mounts.md) | not configurable |
| [C-0200](https://kubescape.io/docs/controls/c-0200/) | Require drop all capabilities | [kubescape-c-0200-deny-added-capabilities](/docs/policies-based-on-kubescape-controls/kubescape-c-0200-deny-added-capabilities.md) | not configurable |
| [C-0201](https://kubescape.io/docs/controls/c-0201/) | Deny capabilities assigned | [kubescape-c-0201-deny-capabilities-assigned](/docs/policies-based-on-kubescape-controls/kubescape-c-0201-deny-capabilities-assigned.md) | not configurable |
| [C-0050](https://kubescape.io/docs/controls/c-0050/) | Resources CPU limit and request | [kubescape-c-0050-deny-resources-with-cpu-limit-or-request-not-set](/docs/policies-based-on-kubescape-controls/kubescape-c-0050-deny-resources-with-cpu-limit-or-request-not-set.md) | [cpuLimitMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#cpu_limit_min) | 
| [C-0055](https://kubescape.io/docs/controls/c-0055/) | Linux hardening | [kubescape-c-0055-linux-hardening](/docs/policies-based-on-kubescape-controls/kubescape-c-0055-linux-hardening.md) | not configurable |
| [C-0056](https://kubescape.io/docs/controls/c-0056/) | Configured liveness probe | [kubescape-c-0056-deny-resources-without-configured-liveliness-probes](/docs/policies-based-on-kubescape-controls/kubescape-c-0056-deny-resources-without-configured-liveliness-probes.md) | not configurable |
| [C-0057](https://kubescape.io/docs/controls/c-0057/) | Privileged container | [kubescape-c-0057-privileged-container-denied](/docs/policies-based-on-kubescape-controls/kubescape-c-0057-privileged-container-denied.md) | not configurable |
| [C-0061](https://kubescape.io/docs/controls/c-0061/) | Pods in default namespace | [kubescape-c-0061-deny-workloads-in-default-namespace](/docs/policies-based-on-kubescape-controls/kubescape-c-0061-deny-workloads-in-default-namespace.md) | not configurable |
| [C-0062](https://kubescape.io/docs/controls/c-0062/) | Sudo in container entrypoint | [kubescape-c-0062-deny-resources-having-containers-with-sudo-in-entrypoint](/docs/policies-based-on-kubescape-controls/kubescape-c-0062-deny-resources-having-containers-with-sudo-in-entrypoint.md) | not configurable |
| [C-0073](https://kubescape.io/docs/controls/c-0073/) | Naked PODs | [kubescape-c-0073-deny-naked-pods](/docs/policies-based-on-kubescape-controls/kubescape-c-0073-deny-naked-pods.md) | not configurable |
| [C-0074](https://kubescape.io/docs/controls/c-0074/) | Containers mounting Docker socket | [kubescape-c-0074-resources-mounting-docker-socket-denied](/docs/policies-based-on-kubescape-controls/kubescape-c-0074-resources-mounting-docker-socket-denied.md) | not configurable |
| [C-0075](https://kubescape.io/docs/controls/c-0075/) | Image pull policy on latest tag | [kubescape-c-0075-deny-resources-with-image-pull-policy-not-set-to-always-for-latest-tag](/docs/policies-based-on-kubescape-controls/kubescape-c-0075-deny-resources-with-image-pull-policy-not-set-to-always-for-latest-tag.md) | not configurable |
| [C-0076](https://kubescape.io/docs/controls/c-0076/) | Label usage for resources | [kubescape-c-0076-deny-resources-without-configured-list-of-labels-not-set](/docs/policies-based-on-kubescape-controls/kubescape-c-0076-deny-resources-without-configured-list-of-labels-not-set.md) | [recommendedLabels](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#recommendedlabels) |
| [C-0077](https://kubescape.io/docs/controls/c-0077/) | K8s common labels usage | [kubescape-c-0077-deny-resources-without-configured-list-of-k8s-common-labels-not-set](/docs/policies-based-on-kubescape-controls/kubescape-c-0077-deny-resources-without-configured-list-of-k8s-common-labels-not-set.md) | [k8sRecommendedLabels](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#k8srecommendedlabels) |
| [C-0078](https://kubescape.io/docs/controls/c-0078/) | Images from allowed registry | [kubescape-c-0078-only-allow-images-from-allowed-registry](/docs/policies-based-on-kubescape-controls/kubescape-c-0078-only-allow-images-from-allowed-registry.md) | [imageRepositoryAllowList](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#imagerepositoryallowlist) |
| [C-0210](https://kubescape.io/docs/controls/c-0210/) | Deny seccomp profile Unconfined | [kubescape-c-0210-deny-seccomp-profile-unconfined](/docs/policies-based-on-kubescape-controls/kubescape-c-0210-deny-seccomp-profile-unconfined.md) | not configurable |
| [C-0280](https://kubescape.io/docs/controls/c-0280/) | Minimize access to CSR approval sub-resource | [kubescape-c-0280-deny-access-to-csr-approval-subresource](/docs/policies-based-on-kubescape-controls/kubescape-c-0280-deny-access-to-csr-approval-subresource.md) | not configurable |
| [C-0268](https://kubescape.io/docs/controls/c-0268/) | Ensure CPU requests are set | [kubescape-c-0268-deny-resources-with-cpu-request-not-set](/docs/policies-based-on-kubescape-controls/kubescape-c-0268-deny-resources-with-cpu-request-not-set.md) | [cpuRequestMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#cpu_request_min) |
| [C-0269](https://kubescape.io/docs/controls/c-0269/) | Ensure memory requests are set | [kubescape-c-0269-deny-resources-with-memory-request-not-set](/docs/policies-based-on-kubescape-controls/kubescape-c-0269-deny-resources-with-memory-request-not-set.md) | [memoryRequestMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_request_min) |
| [C-0270](https://kubescape.io/docs/controls/c-0270/) | Ensure CPU limits are set | [kubescape-c-0270-deny-resources-with-cpu-limit-not-set](/docs/policies-based-on-kubescape-controls/kubescape-c-0270-deny-resources-with-cpu-limit-not-set.md) | [cpuLimitMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#cpu_limit_min) |
| [C-0271](https://kubescape.io/docs/controls/c-0271/) | Ensure memory limits are set | [kubescape-c-0271-deny-resources-with-memory-limit-not-set](/docs/policies-based-on-kubescape-controls/kubescape-c-0271-deny-resources-with-memory-limit-not-set.md) | [memoryLimitMin](https://kubescape.io/docs/frameworks-and-controls/configuring-controls/#memory_limit_min) |
| [C-0275](https://kubescape.io/docs/controls/c-0275/) | Minimize the admission of containers wishing to share the host process ID namespace | [kubescape-c-0275-deny-resources-sharing-host-pid-namespace](/docs/policies-based-on-kubescape-controls/kubescape-c-0275-deny-resources-sharing-host-pid-namespace.md) | not configurable |
| [C-0276](https://kubescape.io/docs/controls/c-0276/) | Minimize the admission of containers wishing to share the host IPC namespace | [kubescape-c-0276-deny-resources-sharing-host-ipc-namespace](/docs/policies-based-on-kubescape-controls/kubescape-c-0276-deny-resources-sharing-host-ipc-namespace.md) | not configurable |
| [C-0081](https://kubescape.io/docs/controls/c-0081/) | CVE-2022-24348 Argo CD directory traversal | [kubescape-c-0081-deny-vulnerable-argocd-versions](/docs/policies-based-on-kubescape-controls/kubescape-c-0081-deny-vulnerable-argocd-versions.md) | not configurable |
| [C-0263](https://kubescape.io/docs/controls/c-0263/) | Ingress uses TLS | [kubescape-c-0263-deny-ingress-without-tls](/docs/policies-based-on-kubescape-controls/kubescape-c-0263-deny-ingress-without-tls.md) | not configurable |
| [C-0292](https://kubescape.io/docs/controls/c-0292/) | Nginx Ingress Controller End of Life | [kubescape-c-0292-deny-nginx-ingress-controller-eol](/docs/policies-based-on-kubescape-controls/kubescape-c-0292-deny-nginx-ingress-controller-eol.md) | not configurable |
| [C-0207](https://kubescape.io/docs/controls/c-0207/) | Prefer using secrets as files over secrets as environment variables | [kubescape-c-0207-deny-secrets-as-environment-variables](/docs/policies-based-on-kubescape-controls/kubescape-c-0207-deny-secrets-as-environment-variables.md) | not configurable |
| [C-0231](https://kubescape.io/docs/controls/c-0231/) | Encrypt traffic to HTTPS load balancers with TLS certificates | [kubescape-c-0231-deny-loadbalancers-without-tls-certificate](/docs/policies-based-on-kubescape-controls/kubescape-c-0231-deny-loadbalancers-without-tls-certificate.md) | not configurable |
| [C-0262](https://kubescape.io/docs/controls/c-0262/) | Anonymous user has RoleBinding | [kubescape-c-0262-deny-anonymous-access-in-role-bindings](/docs/policies-based-on-kubescape-controls/kubescape-c-0262-deny-anonymous-access-in-role-bindings.md) | not configurable |
| [C-0234](https://kubescape.io/docs/controls/c-0234/) | Consider external secret storage | [kubescape-c-0234-deny-workloads-without-external-secret-storage](/docs/policies-based-on-kubescape-controls/kubescape-c-0234-deny-workloads-without-external-secret-storage.md) | not configurable |
| [C-0295](https://kubescape.io/docs/controls/c-0295/) | Duplicate environment variable | [kubescape-c-0295-deny-duplicate-environment-variables](/docs/policies-based-on-kubescape-controls/kubescape-c-0295-deny-duplicate-environment-variables.md) | not configurable |
| [C-0212](https://kubescape.io/docs/controls/c-0212/) | The default namespace should not be used | [kubescape-c-0212-deny-resources-in-default-namespace](/docs/policies-based-on-kubescape-controls/kubescape-c-0212-deny-resources-in-default-namespace.md) | not configurable |
| [C-0225](https://kubescape.io/docs/controls/c-0225/) | Prefer using dedicated EKS Service Accounts | [kubescape-c-0225-deny-default-service-account-rbac-and-automount](/docs/policies-based-on-kubescape-controls/kubescape-c-0225-deny-default-service-account-rbac-and-automount.md) | not configurable |
| [C-0296](https://kubescape.io/docs/controls/c-0296/) | Mismatching selector | [kubescape-c-0296-deny-workloads-with-mismatching-selector](/docs/policies-based-on-kubescape-controls/kubescape-c-0296-deny-workloads-with-mismatching-selector.md) | not configurable |
| [C-0202](https://kubescape.io/docs/controls/c-0202/) | Minimize the admission of Windows HostProcess Containers | [kubescape-c-0202-deny-windows-hostprocess-containers](/docs/policies-based-on-kubescape-controls/kubescape-c-0202-deny-windows-hostprocess-containers.md) | not configurable |
| [C-0203](https://kubescape.io/docs/controls/c-0203/) | Minimize the admission of HostPath volumes | [kubescape-c-0203-deny-hostpath-volumes](/docs/policies-based-on-kubescape-controls/kubescape-c-0203-deny-hostpath-volumes.md) | not configurable |
| [C-0204](https://kubescape.io/docs/controls/c-0204/) | Minimize the admission of containers which use HostPorts | [kubescape-c-0204-deny-containers-using-host-ports](/docs/policies-based-on-kubescape-controls/kubescape-c-0204-deny-containers-using-host-ports.md) | not configurable |
| [C-0193](https://kubescape.io/docs/controls/c-0193/) | Minimize the admission of privileged containers | [kubescape-c-0193-deny-privileged-containers](/docs/policies-based-on-kubescape-controls/kubescape-c-0193-deny-privileged-containers.md) | not configurable |
| [C-0194](https://kubescape.io/docs/controls/c-0194/) | Minimize the admission of containers wishing to share the host process ID namespace | [kubescape-c-0194-deny-resources-sharing-host-pid-namespace](/docs/policies-based-on-kubescape-controls/kubescape-c-0194-deny-resources-sharing-host-pid-namespace.md) | not configurable |
| [C-0195](https://kubescape.io/docs/controls/c-0195/) | Minimize the admission of containers wishing to share the host IPC namespace | [kubescape-c-0195-deny-resources-sharing-host-ipc-namespace](/docs/policies-based-on-kubescape-controls/kubescape-c-0195-deny-resources-sharing-host-ipc-namespace.md) | not configurable |
| [C-0197](https://kubescape.io/docs/controls/c-0197/) | Minimize the admission of containers with allowPrivilegeEscalation | [kubescape-c-0197-deny-containers-with-allow-privilege-escalation](/docs/policies-based-on-kubescape-controls/kubescape-c-0197-deny-containers-with-allow-privilege-escalation.md) | not configurable |
| [C-0113](https://kubescape.io/docs/controls/c-0113/) | Ensure that the API Server --anonymous-auth argument is set to false | [kubescape-c-0113-deny-api-server-anonymous-auth-enabled](/docs/policies-based-on-kubescape-controls/kubescape-c-0113-deny-api-server-anonymous-auth-enabled.md) | not configurable |
| [C-0114](https://kubescape.io/docs/controls/c-0114/) | Ensure that the API Server --token-auth-file parameter is not set | [kubescape-c-0114-deny-api-server-token-auth-file-set](/docs/policies-based-on-kubescape-controls/kubescape-c-0114-deny-api-server-token-auth-file-set.md) | not configurable |
| [C-0116](https://kubescape.io/docs/controls/c-0116/) | Ensure that the API Server --kubelet-client-certificate and --kubelet-client-key arguments are set as appropriate | [kubescape-c-0116-deny-api-server-without-kubelet-client-certificate](/docs/policies-based-on-kubescape-controls/kubescape-c-0116-deny-api-server-without-kubelet-client-certificate.md) | not configurable |
| [C-0117](https://kubescape.io/docs/controls/c-0117/) | Ensure that the API Server --kubelet-certificate-authority argument is set as appropriate | [kubescape-c-0117-deny-api-server-without-kubelet-certificate-authority](/docs/policies-based-on-kubescape-controls/kubescape-c-0117-deny-api-server-without-kubelet-certificate-authority.md) | not configurable |
| [C-0118](https://kubescape.io/docs/controls/c-0118/) | Ensure that the API Server --authorization-mode argument is not set to AlwaysAllow | [kubescape-c-0118-deny-api-server-authorization-mode-always-allow](/docs/policies-based-on-kubescape-controls/kubescape-c-0118-deny-api-server-authorization-mode-always-allow.md) | not configurable |
| [C-0119](https://kubescape.io/docs/controls/c-0119/) | Ensure that the API Server --authorization-mode argument includes Node | [kubescape-c-0119-deny-api-server-authorization-mode-without-node](/docs/policies-based-on-kubescape-controls/kubescape-c-0119-deny-api-server-authorization-mode-without-node.md) | not configurable |
| [C-0120](https://kubescape.io/docs/controls/c-0120/) | Ensure that the API Server --authorization-mode argument includes RBAC | [kubescape-c-0120-deny-api-server-authorization-mode-without-rbac](/docs/policies-based-on-kubescape-controls/kubescape-c-0120-deny-api-server-authorization-mode-without-rbac.md) | not configurable |
| [C-0121](https://kubescape.io/docs/controls/c-0121/) | Ensure that the admission control plugin EventRateLimit is set | [kubescape-c-0121-deny-api-server-without-event-rate-limit-plugin](/docs/policies-based-on-kubescape-controls/kubescape-c-0121-deny-api-server-without-event-rate-limit-plugin.md) | not configurable |
| [C-0122](https://kubescape.io/docs/controls/c-0122/) | Ensure that the admission control plugin AlwaysAdmit is not set | [kubescape-c-0122-deny-api-server-always-admit-plugin](/docs/policies-based-on-kubescape-controls/kubescape-c-0122-deny-api-server-always-admit-plugin.md) | not configurable |
| [C-0123](https://kubescape.io/docs/controls/c-0123/) | Ensure that the admission control plugin AlwaysPullImages is set | [kubescape-c-0123-deny-api-server-without-always-pull-images-plugin](/docs/policies-based-on-kubescape-controls/kubescape-c-0123-deny-api-server-without-always-pull-images-plugin.md) | not configurable |
| [C-0124](https://kubescape.io/docs/controls/c-0124/) | Ensure that the admission control plugin SecurityContextDeny is set if PodSecurityPolicy is not used | [kubescape-c-0124-deny-api-server-without-security-context-deny-plugin](/docs/policies-based-on-kubescape-controls/kubescape-c-0124-deny-api-server-without-security-context-deny-plugin.md) | not configurable |
| [C-0125](https://kubescape.io/docs/controls/c-0125/) | Ensure that the admission control plugin ServiceAccount is set | [kubescape-c-0125-deny-api-server-service-account-plugin-disabled](/docs/policies-based-on-kubescape-controls/kubescape-c-0125-deny-api-server-service-account-plugin-disabled.md) | not configurable |
| [C-0126](https://kubescape.io/docs/controls/c-0126/) | Ensure that the admission control plugin NamespaceLifecycle is set | [kubescape-c-0126-deny-api-server-namespace-lifecycle-plugin-disabled](/docs/policies-based-on-kubescape-controls/kubescape-c-0126-deny-api-server-namespace-lifecycle-plugin-disabled.md) | not configurable |
| [C-0127](https://kubescape.io/docs/controls/c-0127/) | Ensure that the admission control plugin NodeRestriction is set | [kubescape-c-0127-deny-api-server-without-node-restriction-plugin](/docs/policies-based-on-kubescape-controls/kubescape-c-0127-deny-api-server-without-node-restriction-plugin.md) | not configurable |
| [C-0128](https://kubescape.io/docs/controls/c-0128/) | Ensure that the API Server --secure-port argument is not set to 0 | [kubescape-c-0128-deny-api-server-secure-port-disabled](/docs/policies-based-on-kubescape-controls/kubescape-c-0128-deny-api-server-secure-port-disabled.md) | not configurable |
| [C-0239](https://kubescape.io/docs/controls/c-0239/) | Prefer using dedicated AKS Service Accounts | [kubescape-c-0239-deny-default-service-account-rbac](/docs/policies-based-on-kubescape-controls/kubescape-c-0239-deny-default-service-account-rbac.md) | not configurable |
| [C-0090](https://kubescape.io/docs/controls/c-0090/) | CVE-2022-39328-grafana-auth-bypass | [kubescape-c-0090-deny-vulnerable-grafana-versions](/docs/policies-based-on-kubescape-controls/kubescape-c-0090-deny-vulnerable-grafana-versions.md) | not configurable |
| [C-0091](https://kubescape.io/docs/controls/c-0091/) | CVE-2022-47633-kyverno-signature-bypass | [kubescape-c-0091-deny-vulnerable-kyverno-versions](/docs/policies-based-on-kubescape-controls/kubescape-c-0091-deny-vulnerable-kyverno-versions.md) | not configurable |

## Testing Policies

### Cluster
You need a cluster that supports Validating Admission Policies. You can start a simple minikube with the script `scripts/setup-test-minikube-cluster.sh`

### Testing a single policy

You can run the tests associated with a single policy by following these steps.

```bash
cd controls/C-0016
python ../../scripts/run-control-tests.py
```

This script reads the `tests.json` file in the directory, builds the policy bindings and test objects and tests the policy with the binding against the test object.

The `tests.json` contains test cases where each case has a
* template object: a YAML in the [test-resources](/test-resources/) directory
* field changes: what changes to be done to the template object before applying it
* expected field: what should happen when applying the object after the field changes
* optional expected_message field: text that the denial (`fail`) or the warning (`warn`) has to contain, to tell apart the validations of one policy

### Learning about Validating Admission Policies

Check [this out](docs/validating-admission-policies/README.md)

## Contributors

<a href="https://github.com/kubescape/cel-admission-library/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=kubescape/cel-admission-library" alt="Contributors" />
</a>
