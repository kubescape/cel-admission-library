# Kubescape C-0090: CVE-2022-39328 Grafana authentication bypass

## Why this policy is required:
CVE-2022-39328 is a critical race condition in Grafana's HTTP context creation that can allow an unauthenticated user to query protected endpoints under heavy load. It affects Grafana `9.2.0` through `9.2.3` and is fixed in `9.2.4`.

## Severity Level: Critical

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Deployment

## What does this policy do:
This policy checks every container image in the Deployment, including init containers:
* If the image names `grafana` as its last repository segment and the tag is a three-part numeric version in the vulnerable range (`9.2.0` through `9.2.3`, including `-ubuntu` variants and digest-pinned tags), the Deployment is denied.

`grafana` has to be a whole final repository segment, so `grafana/grafana:9.2.3`, `grafana/grafana:9.2.3-ubuntu`, and a bare `grafana:9.2.3` are matched, while unrelated images such as `mygrafana:9.2.3` or `grafana:5000/app:1.0` are not.

A tag that is not a plain three-part version (for example `9.2` or `9.2.3-rc1`) is allowed so the policy does not guess or raise an evaluation error.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
