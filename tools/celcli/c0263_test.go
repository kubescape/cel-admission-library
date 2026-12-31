package main

import (
	"os"
	"regexp"
	"strings"
	"testing"

	"github.com/google/cel-go/cel"
	"github.com/google/cel-go/common/types"
	"github.com/google/cel-go/common/types/ref"
	"gopkg.in/yaml.v3"
)

// c0263Allowed runs the C-0263 policy's variables and validations on object
// and reports whether the admission request would be allowed.
func c0263Allowed(t *testing.T, object map[string]any) bool {
	t.Helper()
	data, err := os.ReadFile("../../controls/C-0263/policy.yaml")
	if err != nil {
		t.Fatal(err)
	}
	var policy struct {
		Spec struct {
			Variables   []struct{ Name, Expression string }
			Validations []struct{ Expression string }
		}
	}
	if err := yaml.Unmarshal(data, &policy); err != nil {
		t.Fatal(err)
	}

	env, err := cel.NewEnv(
		cel.Variable("object", cel.DynType),
		cel.Variable("variables", cel.MapType(cel.StringType, cel.DynType)),
		// The policy calls trim from the CEL strings library, which Kubernetes
		// has too.
		cel.Function("trim",
			cel.MemberOverload("string_trim", []*cel.Type{cel.StringType}, cel.StringType,
				cel.UnaryBinding(func(str ref.Val) ref.Val {
					return types.String(strings.TrimSpace(string(str.(types.String))))
				}))),
		// findAll is from the Kubernetes CEL regex library.
		cel.Function("findAll",
			cel.MemberOverload("string_find_all_string",
				[]*cel.Type{cel.StringType, cel.StringType}, cel.ListType(cel.StringType),
				cel.BinaryBinding(func(str, pattern ref.Val) ref.Val {
					re, err := regexp.Compile(string(pattern.(types.String)))
					if err != nil {
						return types.NewErr("%v", err)
					}
					return types.DefaultTypeAdapter.NativeToValue(
						re.FindAllString(string(str.(types.String)), -1))
				}))),
	)
	if err != nil {
		t.Fatal(err)
	}
	eval := func(expression string, activation map[string]any) ref.Val {
		t.Helper()
		ast, issues := env.Compile(expression)
		if err := issues.Err(); err != nil {
			t.Fatalf("compile %q: %v", expression, err)
		}
		program, err := env.Program(ast)
		if err != nil {
			t.Fatalf("build program for %q: %v", expression, err)
		}
		result, _, err := program.Eval(activation)
		if err != nil {
			t.Fatalf("evaluate %q: %v", expression, err)
		}
		return result
	}

	variables := map[string]ref.Val{}
	activation := map[string]any{"object": object, "variables": variables}
	for _, variable := range policy.Spec.Variables {
		variables[variable.Name] = eval(variable.Expression, activation)
	}
	allowed := true
	for _, validation := range policy.Spec.Validations {
		valid, ok := eval(validation.Expression, activation).(types.Bool)
		if !ok {
			t.Fatalf("validation %q did not return a boolean", validation.Expression)
		}
		allowed = allowed && bool(valid)
	}
	return allowed
}

func TestC0263(t *testing.T) {
	const (
		class       = "kubernetes.io/ingress.class"
		managed     = "networking.gke.io/managed-certificates"
		preShared   = "ingress.gcp.kubernetes.io/pre-shared-cert"
		appgw       = "appgw.ingress.kubernetes.io/appgw-ssl-certificate"
		arn         = "alb.ingress.kubernetes.io/certificate-arn"
		listenPorts = "alb.ingress.kubernetes.io/listen-ports"
	)
	type m = map[string]any
	cases := []struct {
		name        string
		annotations m
		spec        m
		wantAllowed bool
	}{
		{"tls", nil, m{"tls": []any{m{"secretName": "cert"}}}, true},
		{"empty tls", nil, m{"tls": []any{}}, false},
		{"no tls", nil, m{}, false},
		{"other annotations", m{"example.com/team": "shop"}, m{}, false},

		{"gce managed certificate", m{class: "gce", managed: "cert"}, m{}, true},
		{"gce pre-shared certificate", m{class: "gce", preShared: "cert"}, m{}, true},
		{"gce-internal pre-shared certificate", m{class: "gce-internal", preShared: "cert"}, m{}, true},
		{"gce-regional-external pre-shared certificate", m{class: "gce-regional-external", preShared: "cert"}, m{}, true},
		{"gce-multi-cluster pre-shared certificate", m{class: "gce-multi-cluster", preShared: "cert"}, m{}, true},
		{"gce-internal managed certificate", m{class: "gce-internal", managed: "cert"}, m{}, false},
		{"gce without a certificate", m{class: "gce"}, m{}, false},
		{"gce empty certificate", m{class: "gce", managed: "  "}, m{}, false},
		{"gce certificate of another controller", m{class: "gce", arn: "arn"}, m{}, false},

		{"azure certificate", m{class: "azure/application-gateway", appgw: "cert"}, m{}, true},
		{"azure without a certificate", m{class: "azure/application-gateway"}, m{}, false},

		{"alb certificate", m{class: "alb", arn: "arn"}, m{}, true},
		{"alb empty certificate", m{class: "alb", arn: ""}, m{}, false},
		{"alb certificate-arn with only commas", m{class: "alb", arn: " , "}, m{}, false},
		{"alb without a certificate", m{class: "alb"}, m{}, false},
		{"alb https listener", m{class: "alb", listenPorts: `[{"HTTPS":443}]`}, m{}, true},
		{"alb both listeners", m{class: "alb", listenPorts: ` [ {"HTTP": 80}, {"HTTPS": 443} ] `}, m{}, true},
		{"alb both listeners in one entry", m{class: "alb", listenPorts: `[{"HTTP": 80, "HTTPS": 443}]`}, m{}, true},
		{"alb https port next to a longer http port", m{class: "alb", listenPorts: `[{"HTTP": 8080}, {"HTTPS": 80}]`}, m{}, true},
		{"alb https port also given as http", m{class: "alb", listenPorts: `[{"HTTPS": 80}, {"HTTP": 80}]`}, m{}, false},
		{"alb http listener", m{class: "alb", arn: "arn", listenPorts: `[{"HTTP": 80}]`}, m{}, false},
		{"alb no listener", m{class: "alb", arn: "arn", listenPorts: `[]`}, m{}, false},
		{"alb empty listen-ports", m{class: "alb", arn: "arn", listenPorts: ""}, m{}, false},
		{"alb listen-ports that is no list", m{class: "alb", arn: "arn", listenPorts: `{"HTTPS": 443}`}, m{}, false},
		{"alb listen-ports that is not JSON", m{class: "alb", arn: "arn", listenPorts: `[{"HTTPS": 443}`}, m{}, false},
		{"alb listen-ports with a form feed", m{class: "alb", listenPorts: "[{\"HTTPS\":\f443}]"}, m{}, false},
		{"alb port with a leading zero", m{class: "alb", listenPorts: `[{"HTTPS": 0443}]`}, m{}, false},

		{"nginx with a certificate", m{class: "nginx", arn: "arn", managed: "cert", preShared: "cert", appgw: "cert"}, m{}, false},
		{"certificate without a class", m{arn: "arn", managed: "cert", preShared: "cert", appgw: "cert"}, m{}, false},
		{"certificate with ingressClassName", m{arn: "arn"}, m{"ingressClassName": "alb"}, false},
		{"alb class annotation with ingressClassName", m{class: "alb", arn: "arn"}, m{"ingressClassName": "nginx"}, false},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			metadata := m{"name": "c0263-test"}
			if tc.annotations != nil {
				metadata["annotations"] = tc.annotations
			}
			ingress := m{
				"apiVersion": "networking.k8s.io/v1",
				"kind":       "Ingress",
				"metadata":   metadata,
				"spec":       tc.spec,
			}
			if got := c0263Allowed(t, ingress); got != tc.wantAllowed {
				t.Errorf("C-0263 allowed = %t, want %t", got, tc.wantAllowed)
			}
		})
	}
}
