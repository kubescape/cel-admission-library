# Kubescape C-0304: Agent Sandbox image provenance

## Why this policy is required:
A SandboxTemplate runs code that is often untrusted, and the image decides what that code is. An image from an unapproved registry, or one that is untagged or tagged `latest`, can change under the template without anyone reviewing it, so the same template can start different code from one day to the next. Limiting images to approved registries and pinning them to a digest or an explicit version tag keeps the code that runs reviewable.

## Severity Level: High

## Configuration Parameters:
* `imageRepositoryAllowList`: a list of registries. With the parameter missing or empty, the registry check is off, as in C-0313. The shipped configuration allows `gcr.io`.
* `floatingImageTags`: a list of tags, for example `dev` or `nightly`, that count as mutable in addition to `latest`. The shipped configuration sets it to an empty list.

## Resources this policy could be applied to:
* SandboxTemplate (`extensions.agents.x-k8s.io/v1beta1`)

## What does this policy do:
This Policy checks every container and init container of a SandboxTemplate, and denies the template when:
* the image does not come from a registry in `imageRepositoryAllowList`. An image without a registry host, such as `python:3.11`, counts as `docker.io`. As in Docker's reference parser, the first segment is a registry host when it contains a `.` or a `:`, is `localhost`, or contains an uppercase letter, so `REGISTRY/agent:1.0` comes from the registry `REGISTRY` and not from `docker.io`. An entry that ends in `/` is a prefix. Any other entry matches the registry followed by `/`, and when it contains a path it also matches the entry followed by `:` or `@`, or the entry on its own.
* the image is untagged, has an empty tag (`agent:`), uses the `latest` tag, or uses a tag in `floatingImageTags`. An image that has a digest (`@sha256:...`) is always accepted by this check, whatever its tag.

A registry port is part of the registry host, so `registry.example.com:5000/agent` is untagged. See also C-0313, which checks registries for Agent Sandbox and Agent Substrate resources and does not check tags.

## Implementing this policy in the Cluster:
[Refer here for using the policy in the cluster](https://github.com/kubescape/cel-admission-library#using-the-library)
