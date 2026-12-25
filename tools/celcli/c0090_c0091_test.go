package main

import (
	"os"
	"strings"
	"testing"

	"github.com/google/cel-go/cel"
	"github.com/google/cel-go/common/types"
	"github.com/google/cel-go/common/types/ref"
	"gopkg.in/yaml.v3"
)

func deploymentPolicyAllowed(t *testing.T, policyPath string, object map[string]any) bool {
	t.Helper()
	data, err := os.ReadFile(policyPath)
	if err != nil {
		t.Fatal(err)
	}
	var policy struct {
		Spec struct {
			Variables   []struct{ Name, Expression string }
			Validations []struct {
				Expression        string
				MessageExpression string `yaml:"messageExpression"`
			}
		}
	}
	if err := yaml.Unmarshal(data, &policy); err != nil {
		t.Fatal(err)
	}

	env, err := cel.NewEnv(
		cel.Variable("object", cel.DynType),
		cel.Variable("variables", cel.MapType(cel.StringType, cel.DynType)),
		cel.Function("split",
			cel.MemberOverload("string_split_string",
				[]*cel.Type{cel.StringType, cel.StringType}, cel.ListType(cel.StringType),
				cel.BinaryBinding(func(str, sep ref.Val) ref.Val {
					return types.DefaultTypeAdapter.NativeToValue(
						strings.Split(string(str.(types.String)), string(sep.(types.String))))
				}))),
		cel.Function("substring",
			cel.MemberOverload("string_substring_int_int",
				[]*cel.Type{cel.StringType, cel.IntType, cel.IntType}, cel.StringType,
				cel.FunctionBinding(func(args ...ref.Val) ref.Val {
					s := string(args[0].(types.String))
					start := int(args[1].(types.Int))
					end := int(args[2].(types.Int))
					if start < 0 || end < start || end > len(s) {
						return types.NewErr("substring range [%d, %d) out of bounds for length %d", start, end, len(s))
					}
					return types.String(s[start:end])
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
		if !bool(valid) && validation.MessageExpression != "" {
			if _, ok := eval(validation.MessageExpression, activation).(types.String); !ok {
				t.Fatalf("messageExpression %q did not return a string", validation.MessageExpression)
			}
		}
		allowed = allowed && bool(valid)
	}
	return allowed
}

func testDeploymentWithImages(containers, initContainers []string) map[string]any {
	toContainers := func(images []string) []any {
		out := make([]any, 0, len(images))
		for _, img := range images {
			out = append(out, map[string]any{"name": "c", "image": img})
		}
		return out
	}
	podSpec := map[string]any{
		"containers": toContainers(containers),
	}
	if len(initContainers) > 0 {
		podSpec["initContainers"] = toContainers(initContainers)
	}
	return map[string]any{
		"apiVersion": "apps/v1",
		"kind":       "Deployment",
		"metadata":   map[string]any{"name": "cve-test"},
		"spec": map[string]any{
			"template": map[string]any{"spec": podSpec},
		},
	}
}

func TestC0090GrafanaImages(t *testing.T) {
	cases := []struct {
		image       string
		wantAllowed bool
	}{
		{"grafana/grafana:9.2.0", false},
		{"grafana/grafana:9.2.3", false},
		{"grafana/grafana:9.2.3-ubuntu", false},
		{"grafana:9.2.1", false},
		{"localhost:5000/grafana/grafana:9.2.2@sha256:4c0fdaa8b6341bfdeca5f18f7837462c80cff90527ee35ef185571e1c327beac", false},
		{"grafana/grafana:9.2.4", true},
		{"grafana/grafana:9.2.4-ubuntu", true},
		{"grafana/grafana:9.1.8", true},
		{"grafana/grafana:9.3.0", true},
		{"grafana/grafana:9.2.3-rc1", true},
		{"grafana/grafana:9.2.99999999999999999999", true},
		{"grafana/grafana:9.2", true},
		{"grafana/grafana:latest", true},
		{"registry.example.com/team/mygrafana:9.2.3", true},
		{"grafana:5000/team/app:9.2.3", true},
		{"nginx:1.27", true},
	}
	for _, tc := range cases {
		t.Run(tc.image, func(t *testing.T) {
			dep := testDeploymentWithImages([]string{tc.image}, nil)
			if got := deploymentPolicyAllowed(t, "../../controls/C-0090/policy.yaml", dep); got != tc.wantAllowed {
				t.Errorf("C-0090 allowed(%s) = %t, want %t", tc.image, got, tc.wantAllowed)
			}
		})
	}
	t.Run("vulnerable initContainer", func(t *testing.T) {
		dep := testDeploymentWithImages([]string{"nginx:1.27"}, []string{"grafana/grafana:9.2.3"})
		if deploymentPolicyAllowed(t, "../../controls/C-0090/policy.yaml", dep) {
			t.Error("expected vulnerable initContainer to be denied")
		}
	})
}

func TestC0091KyvernoImages(t *testing.T) {
	cases := []struct {
		image       string
		wantAllowed bool
	}{
		{"ghcr.io/kyverno/kyverno:v1.8.3", false},
		{"ghcr.io/kyverno/kyverno:v1.8.4", false},
		{"kyverno:v1.8.3", false},
		{"ghcr.io/kyverno/kyverno:v1.8.4@sha256:4c0fdaa8b6341bfdeca5f18f7837462c80cff90527ee35ef185571e1c327beac", false},
		{"ghcr.io/kyverno/kyverno:v1.8.2", true},
		{"ghcr.io/kyverno/kyverno:v1.8.5", true},
		{"ghcr.io/kyverno/kyverno:v1.9.0", true},
		{"ghcr.io/kyverno/kyverno:v1.8.3-rc1", true},
		{"ghcr.io/kyverno/kyverno:v1.8.99999999999999999999", true},
		{"ghcr.io/kyverno/kyverno:v1.8", true},
		{"registry.example.com/team/mykyverno:v1.8.3", true},
		{"kyverno:5000/team/app:v1.8.3", true},
		{"nginx:1.27", true},
	}
	for _, tc := range cases {
		t.Run(tc.image, func(t *testing.T) {
			dep := testDeploymentWithImages([]string{tc.image}, nil)
			if got := deploymentPolicyAllowed(t, "../../controls/C-0091/policy.yaml", dep); got != tc.wantAllowed {
				t.Errorf("C-0091 allowed(%s) = %t, want %t", tc.image, got, tc.wantAllowed)
			}
		})
	}
	t.Run("vulnerable initContainer", func(t *testing.T) {
		dep := testDeploymentWithImages([]string{"nginx:1.27"}, []string{"ghcr.io/kyverno/kyverno:v1.8.3"})
		if deploymentPolicyAllowed(t, "../../controls/C-0091/policy.yaml", dep) {
			t.Error("expected vulnerable initContainer to be denied")
		}
	})
}
