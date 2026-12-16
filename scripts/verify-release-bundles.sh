#!/usr/bin/env bash
# Verify that every rendered release bundle uses the API version it is named for.
set -euo pipefail

cd "$(dirname "$0")/.."

verify_bundle() {
    local overlay="$1"
    local expected="$2"
    local rendered
    rendered=$(kubectl kustomize "$overlay")

    local count
    count=$(printf '%s\n' "$rendered" | grep -c '^kind: ValidatingAdmissionPolicy$' || true)
    if [ "$count" -eq 0 ]; then
        echo "ERROR: $overlay rendered no ValidatingAdmissionPolicy resources" >&2
        return 1
    fi

    local actual
    actual=$(printf '%s\n' "$rendered" | grep '^apiVersion: admissionregistration' | sed 's/^apiVersion: //' | sort -u)
    if [ "$actual" != "$expected" ]; then
        echo "ERROR: $overlay rendered admission API version(s): ${actual:-none}; expected: $expected" >&2
        return 1
    fi

    echo "OK: $overlay -> $expected ($count policies)"
}

verify_bundle apis/k8s-v1 admissionregistration.k8s.io/v1
verify_bundle apis/k8s-v1beta1 admissionregistration.k8s.io/v1beta1
verify_bundle apis/k8s-v1alpha1 admissionregistration.k8s.io/v1alpha1
verify_bundle apis/x-k8s-v1alpha1 admissionregistration.x-k8s.io/v1alpha1
