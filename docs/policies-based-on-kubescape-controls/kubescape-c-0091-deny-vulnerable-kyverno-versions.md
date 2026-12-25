# Kubescape C-0091: CVE-2022-47633 Kyverno signature bypass

## Why this policy is required:
CVE-2022-47633 is a high-severity vulnerability in Kyverno where an attacker using a malicious registry or MITM proxy can serve a different image manifest during verification than during execution, bypassing image signature verification policies. It affects Kyverno `v1.8.3` and `v1.8.4` and is fixed in `v1.8.5`.

## Severity Level: High

## Configuration Parameters:
* Not Configurable

## Resources this policy could be applied to:
* Deployment

## What does this policy do:
This policy checks every container image in the Deployment, including init containers:
* If the image names `kyverno` as its last repository segment and the tag is a `v`-prefixed three-part numeric version in the vulnerable range (`v1.8.3` or `v1.8.4`, including digest-pinned tags), the Deployment is denied.

`kyverno` has to be a whole final repository segment, so `ghcr.io/kyverno/kyverno:v1.8.3` and a bare `kyverno:v1.8.3` are matched, while unrelated images such as `mykyverno:v1.8.3` or `kyverno:5000/app:v1.8.3` are not.

A tag that is not a plain three-part version (for example `v1.8` or `v1.8.3-rc1`) is allowed so the policy does not guess or raise an evaluation error.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
