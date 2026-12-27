# Kubescape C-0327: Kagent MCP server unauthenticated

## Why this policy is required:
When Kagent reaches an MCP server without credentials, that server is accepting unauthenticated calls, so anything that can reach it can call its tools. This policy checks what the resource declares. Whether the server itself enforces authentication has to be verified on the server.

## Severity Level: High

## Configuration Parameters:
This policy is not configurable.

## Resources this policy could be applied to:
* RemoteMCPServer (`api.kagent.dev/v1alpha3`)

## What does this policy do:
This Policy denies a RemoteMCPServer unless at least one of these holds:
* `spec.tokenPassthrough` is `true`.
* `spec.actorJwt` is set to an object.
* `spec.tokenExchange` (Kagent v1.1.1 and later) has a `tokenUrl` and at least one `subjectActorJwt` audience.
* `spec.headersFrom` has a credential header with a value. A credential header is named `Authorization`, contains `api-key` or `apikey`, or ends with `token`, in any letter case. It has a value when `value` is a non-empty string or `valueFrom` is set.

If the server is only reachable through a service mesh that enforces mTLS, record a risk acceptance instead.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
