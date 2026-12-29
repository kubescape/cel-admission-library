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

## Rolling back to a version without `tokenExchange` support:
Earlier versions of this policy do not recognize `spec.tokenExchange`. If you roll back to one with a `Deny` binding in place, a server that authenticates only with `tokenExchange` stays in the cluster, but later updates to it are denied, even a label change, until it uses another accepted method. Deleting it still works.

List the affected servers before you roll back:
```bash
kubectl get remotemcpservers.api.kagent.dev -A -o json | jq -r '.items[]
  | select(.spec.tokenExchange)
  | select(any(.spec.headersFrom[]?;
      (.name | test("^authorization$|api-?key|token$"; "i"))
      and ((.value // "") != "" or .valueFrom != null)) | not)
  | "\(.metadata.namespace)/\(.metadata.name)"'
```

The list is a snapshot. Pause other changes to RemoteMCPServers until you finish, and run the command again right before you roll back.

Then do one of the following:
* Keep, or restore, the version of this policy that supports `tokenExchange`. The servers need no changes.
* Move each server to a method the earlier version accepts, if the MCP server supports it. This works before or after the rollback. If the servers are managed from Git, make the change there instead.

To move a server, first check its current authentication and note its `resourceVersion`:
```bash
kubectl -n <namespace> get remotemcpservers.api.kagent.dev <name> -o yaml
```

Kagent allows only one of `actorJwt`, `tokenExchange` and `tokenPassthrough`, so remove `tokenExchange` in the same update. For example, to switch to `actorJwt`:
```bash
kubectl -n <namespace> patch remotemcpservers.api.kagent.dev <name> --type=merge \
  -p '{"metadata":{"resourceVersion":"<resourceVersion>"},"spec":{"tokenExchange":null,"actorJwt":{"audiences":["<audience>"]}}}'
```

With `resourceVersion` set, the patch fails with a conflict if the server was changed or recreated after you checked it. In that case, check it again before you retry.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
