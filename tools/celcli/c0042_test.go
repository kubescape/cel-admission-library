package main

import (
	"os"
	"testing"

	"github.com/google/cel-go/cel"
	"github.com/google/cel-go/common/types"
	"github.com/google/cel-go/common/types/ref"
	"gopkg.in/yaml.v3"
)

// c0042Allowed runs the C-0042 policy's variables and validations on object
// and reports whether the admission request would be allowed.
func c0042Allowed(t *testing.T, object map[string]any) bool {
	t.Helper()
	data, err := os.ReadFile("../../controls/C-0042/policy.yaml")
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

func TestC0042(t *testing.T) {
	app := map[string]any{"name": "app", "image": "nginx", "ports": []any{map[string]any{"containerPort": 80}}}
	ssh := map[string]any{"name": "ssh", "image": "sshd", "ports": []any{map[string]any{"containerPort": 22}}}
	sidecar := map[string]any{"name": "ssh", "image": "sshd", "restartPolicy": "Always", "ports": []any{map[string]any{"hostPort": 2222}}}

	objects := []struct {
		kind string
		wrap func(spec map[string]any) map[string]any
	}{
		{"Pod", func(spec map[string]any) map[string]any {
			return map[string]any{"kind": "Pod", "metadata": map[string]any{"name": "test"}, "spec": spec}
		}},
		{"Deployment", func(spec map[string]any) map[string]any {
			return map[string]any{"kind": "Deployment", "metadata": map[string]any{"name": "test"},
				"spec": map[string]any{"template": map[string]any{"spec": spec}}}
		}},
		{"CronJob", func(spec map[string]any) map[string]any {
			return map[string]any{"kind": "CronJob", "metadata": map[string]any{"name": "test"},
				"spec": map[string]any{"jobTemplate": map[string]any{"spec": map[string]any{"template": map[string]any{"spec": spec}}}}}
		}},
	}
	cases := []struct {
		name        string
		spec        map[string]any
		wantAllowed bool
	}{
		{"no ssh port", map[string]any{"containers": []any{app}}, true},
		{"ssh port in a container", map[string]any{"containers": []any{app, ssh}}, false},
		{"ssh port in a sidecar", map[string]any{"containers": []any{app}, "initContainers": []any{sidecar}}, false},
		// An init container stops before the containers start.
		{"ssh port in an init container", map[string]any{"containers": []any{app}, "initContainers": []any{ssh}}, true},
	}
	for _, object := range objects {
		for _, tc := range cases {
			t.Run(object.kind+" "+tc.name, func(t *testing.T) {
				if got := c0042Allowed(t, object.wrap(tc.spec)); got != tc.wantAllowed {
					t.Errorf("C-0042 allowed = %t, want %t", got, tc.wantAllowed)
				}
			})
		}
	}
}
