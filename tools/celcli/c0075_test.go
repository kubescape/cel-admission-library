package main

import (
	"os"
	"regexp"
	"testing"

	"github.com/google/cel-go/cel"
	"github.com/google/cel-go/common/types"
	"github.com/google/cel-go/common/types/ref"
	"gopkg.in/yaml.v3"
)

const c0075Digest = "sha256:4c0fdaa8b6341bfdeca5f18f7837462c80cff90527ee35ef185571e1c327beac"

// c0075Allowed runs the C-0075 policy's variables and validations on object
// and reports whether the admission request would be allowed.
func c0075Allowed(t *testing.T, object map[string]any) bool {
	t.Helper()
	data, err := os.ReadFile("../../controls/C-0075/policy.yaml")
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
		// The policy calls findAll from the Kubernetes CEL regex library,
		// which returns every match of a RE2 pattern in the string.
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

func c0075Container(image, pullPolicy string) map[string]any {
	return map[string]any{"name": "app", "image": image, "imagePullPolicy": pullPolicy}
}

func c0075Pod(spec map[string]any) map[string]any {
	return map[string]any{
		"apiVersion": "v1",
		"kind":       "Pod",
		"metadata":   map[string]any{"name": "c0075-test"},
		"spec":       spec,
	}
}

func TestC0075Images(t *testing.T) {
	cases := []struct {
		image       string
		pullPolicy  string
		wantAllowed bool
	}{
		// A digest fixes the image the runtime pulls and runs, so the tag
		// can't make a cached copy stale.
		{"nginx:latest@" + c0075Digest, "IfNotPresent", true},
		{"nginx:latest@" + c0075Digest, "Never", true},
		{"nginx:alpine@" + c0075Digest, "IfNotPresent", true},
		{"nginx@" + c0075Digest, "IfNotPresent", true},
		{"registry.example.com:5000/team/app:latest@" + c0075Digest, "IfNotPresent", true},

		{"nginx:latest", "IfNotPresent", false},
		{"nginx:latest", "Never", false},
		{"nginx:alpine", "IfNotPresent", false},
		{"nginx", "IfNotPresent", false},
		{"registry.example.com:5000/team/app:latest", "IfNotPresent", false},
		{"registry.example.com:5000/team/app", "IfNotPresent", false},

		{"nginx:latest", "Always", true},
		{"nginx", "Always", true},
		{"nginx:1.27", "IfNotPresent", true},
		{"registry.example.com:5000/team/app:v2", "Never", true},
	}
	for _, tc := range cases {
		t.Run(tc.image+" "+tc.pullPolicy, func(t *testing.T) {
			pod := c0075Pod(map[string]any{
				"containers": []any{c0075Container(tc.image, tc.pullPolicy)},
			})
			if got := c0075Allowed(t, pod); got != tc.wantAllowed {
				t.Errorf("C-0075 allowed = %t, want %t", got, tc.wantAllowed)
			}
		})
	}
}

func TestC0075ContainerPaths(t *testing.T) {
	podSpec := func(field, image string) map[string]any {
		spec := map[string]any{
			"containers": []any{c0075Container("busybox:1.36", "IfNotPresent")},
		}
		if field == "containers" {
			spec["containers"] = []any{c0075Container(image, "IfNotPresent")}
		} else {
			spec[field] = []any{c0075Container(image, "IfNotPresent")}
		}
		return spec
	}
	template := func(spec map[string]any) map[string]any {
		return map[string]any{"spec": spec}
	}
	objects := []struct {
		name string
		make func(field, image string) map[string]any
	}{
		{"Pod", func(field, image string) map[string]any {
			return c0075Pod(podSpec(field, image))
		}},
		{"Deployment", func(field, image string) map[string]any {
			return map[string]any{
				"apiVersion": "apps/v1",
				"kind":       "Deployment",
				"metadata":   map[string]any{"name": "c0075-test"},
				"spec":       map[string]any{"template": template(podSpec(field, image))},
			}
		}},
		{"CronJob", func(field, image string) map[string]any {
			return map[string]any{
				"apiVersion": "batch/v1",
				"kind":       "CronJob",
				"metadata":   map[string]any{"name": "c0075-test"},
				"spec": map[string]any{
					"jobTemplate": map[string]any{
						"spec": map[string]any{"template": template(podSpec(field, image))},
					},
				},
			}
		}},
	}
	for _, object := range objects {
		for _, field := range []string{"containers", "initContainers", "ephemeralContainers"} {
			// Only a Pod can have ephemeral containers, not a Pod template.
			if field == "ephemeralContainers" && object.name != "Pod" {
				continue
			}
			t.Run(object.name+" "+field, func(t *testing.T) {
				if !c0075Allowed(t, object.make(field, "nginx:latest@"+c0075Digest)) {
					t.Error("pinned nginx:latest with IfNotPresent was denied, want allowed")
				}
				if c0075Allowed(t, object.make(field, "nginx:latest")) {
					t.Error("unpinned nginx:latest with IfNotPresent was allowed, want denied")
				}
			})
		}
	}
}
