package main

import (
	"os"
	"testing"

	"github.com/google/cel-go/cel"
	"github.com/google/cel-go/common/types"
	"github.com/google/cel-go/common/types/ref"
	"gopkg.in/yaml.v3"
)

func c0239Allowed(t *testing.T, object, request map[string]any) bool {
	t.Helper()
	data, err := os.ReadFile("../../controls/C-0239/policy.yaml")
	if err != nil {
		t.Fatal(err)
	}
	var policy struct {
		Spec struct {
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
		cel.Variable("request", cel.DynType),
	)
	if err != nil {
		t.Fatal(err)
	}
	eval := func(expression string) ref.Val {
		t.Helper()
		ast, issues := env.Compile(expression)
		if err := issues.Err(); err != nil {
			t.Fatalf("compile %q: %v", expression, err)
		}
		program, err := env.Program(ast)
		if err != nil {
			t.Fatalf("build program for %q: %v", expression, err)
		}
		result, _, err := program.Eval(map[string]any{"object": object, "request": request})
		if err != nil {
			t.Fatalf("evaluate %q: %v", expression, err)
		}
		return result
	}

	allowed := true
	for _, validation := range policy.Spec.Validations {
		valid, ok := eval(validation.Expression).(types.Bool)
		if !ok {
			t.Fatalf("validation %q did not return a boolean", validation.Expression)
		}
		if !bool(valid) && validation.MessageExpression != "" {
			if _, ok := eval(validation.MessageExpression).(types.String); !ok {
				t.Fatalf("messageExpression %q did not return a string", validation.MessageExpression)
			}
		}
		allowed = allowed && bool(valid)
	}
	return allowed
}

func TestC0239Bindings(t *testing.T) {
	regularRequest := map[string]any{
		"userInfo": map[string]any{
			"username": "alice",
			"groups":   []any{"system:authenticated"},
		},
	}
	apiserverRequest := map[string]any{
		"userInfo": map[string]any{
			"username": "system:apiserver",
			"groups":   []any{"system:masters"},
		},
	}

	cases := []struct {
		name        string
		object      map[string]any
		request     map[string]any
		wantAllowed bool
	}{
		{
			name: "RoleBinding with dedicated ServiceAccount is allowed",
			object: map[string]any{
				"kind":     "RoleBinding",
				"metadata": map[string]any{"name": "dedicated-sa"},
				"subjects": []any{map[string]any{"kind": "ServiceAccount", "name": "app-sa", "namespace": "default"}},
			},
			request:     regularRequest,
			wantAllowed: true,
		},
		{
			name: "RoleBinding without subjects is allowed",
			object: map[string]any{
				"kind":     "RoleBinding",
				"metadata": map[string]any{"name": "empty"},
			},
			request:     regularRequest,
			wantAllowed: true,
		},
		{
			name: "RoleBinding with default ServiceAccount is denied",
			object: map[string]any{
				"kind":     "RoleBinding",
				"metadata": map[string]any{"name": "default-sa"},
				"subjects": []any{map[string]any{"kind": "ServiceAccount", "name": "default", "namespace": "default"}},
			},
			request:     regularRequest,
			wantAllowed: false,
		},
		{
			name: "ClusterRoleBinding with default ServiceAccount User form is denied",
			object: map[string]any{
				"kind":     "ClusterRoleBinding",
				"metadata": map[string]any{"name": "default-user"},
				"subjects": []any{map[string]any{"kind": "User", "name": "system:serviceaccount:prod:default"}},
			},
			request:     regularRequest,
			wantAllowed: false,
		},
		{
			name: "RoleBinding with User literally named default is allowed",
			object: map[string]any{
				"kind":     "RoleBinding",
				"metadata": map[string]any{"name": "user-default"},
				"subjects": []any{map[string]any{"kind": "User", "name": "default"}},
			},
			request:     regularRequest,
			wantAllowed: true,
		},
		{
			name: "ClusterRoleBinding with system:serviceaccounts group is denied",
			object: map[string]any{
				"kind":     "ClusterRoleBinding",
				"metadata": map[string]any{"name": "all-sa"},
				"subjects": []any{map[string]any{"kind": "Group", "name": "system:serviceaccounts"}},
			},
			request:     regularRequest,
			wantAllowed: false,
		},
		{
			name: "RoleBinding with namespace serviceaccounts group is denied",
			object: map[string]any{
				"kind":     "RoleBinding",
				"metadata": map[string]any{"name": "ns-sa"},
				"subjects": []any{map[string]any{"kind": "Group", "name": "system:serviceaccounts:default"}},
			},
			request:     regularRequest,
			wantAllowed: false,
		},
		{
			name: "Regular user cannot bypass with bootstrap label",
			object: map[string]any{
				"kind": "ClusterRoleBinding",
				"metadata": map[string]any{
					"name":   "spoofed-bootstrap",
					"labels": map[string]any{"kubernetes.io/bootstrapping": "rbac-defaults"},
				},
				"subjects": []any{map[string]any{"kind": "ServiceAccount", "name": "default", "namespace": "default"}},
			},
			request:     regularRequest,
			wantAllowed: false,
		},
		{
			name: "Authenticated API server reconciling bootstrap binding is allowed",
			object: map[string]any{
				"kind": "ClusterRoleBinding",
				"metadata": map[string]any{
					"name":   "system:discovery",
					"labels": map[string]any{"kubernetes.io/bootstrapping": "rbac-defaults"},
				},
				"subjects": []any{map[string]any{"kind": "Group", "name": "system:serviceaccounts"}},
			},
			request:     apiserverRequest,
			wantAllowed: true,
		},
		{
			name: "Authenticated API server without bootstrap label is still denied",
			object: map[string]any{
				"kind":     "ClusterRoleBinding",
				"metadata": map[string]any{"name": "no-label"},
				"subjects": []any{map[string]any{"kind": "ServiceAccount", "name": "default", "namespace": "default"}},
			},
			request:     apiserverRequest,
			wantAllowed: false,
		},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if got := c0239Allowed(t, tc.object, tc.request); got != tc.wantAllowed {
				t.Errorf("C-0239 allowed = %t, want %t", got, tc.wantAllowed)
			}
		})
	}
}
