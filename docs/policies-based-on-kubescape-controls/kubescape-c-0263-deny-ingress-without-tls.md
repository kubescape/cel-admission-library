# Kubescape C-0263: Ingress uses TLS

## Why this policy is required:
An Ingress with no TLS configuration serves its traffic over plaintext HTTP. Anything on the network path can read or modify the requests and responses, including credentials and session tokens.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Ingress

## What does this policy do:
This Policy checks the Ingress:
* If `spec.tls` is missing, or present but empty, the Ingress is denied from being deployed in the cluster. An empty `tls` list configures no TLS at all, so it is treated the same as a missing one.
* An Ingress without `spec.tls` is allowed if the controller of its `kubernetes.io/ingress.class` annotation takes the certificate from another annotation:

| Class annotation | Allowed with |
| --- | --- |
| `gce` | `networking.gke.io/managed-certificates` or `ingress.gcp.kubernetes.io/pre-shared-cert` |
| `gce-internal`, `gce-regional-external`, `gce-multi-cluster` | `ingress.gcp.kubernetes.io/pre-shared-cert` |
| `azure/application-gateway` | `appgw.ingress.kubernetes.io/appgw-ssl-certificate` |
| `alb` | `alb.ingress.kubernetes.io/certificate-arn`, or an HTTPS entry in `alb.ingress.kubernetes.io/listen-ports`. If `listen-ports` is set, it needs the HTTPS entry |

An Ingress that uses `spec.ingressClassName` needs `spec.tls`. An IngressClass can have any name, and the policy can't read which controller it belongs to.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
