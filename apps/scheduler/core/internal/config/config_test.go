package config

import (
	"math"
	"strings"
	"testing"
	"time"
)

const runnersYAML = `runners:
  vk: http://vk-runner:8080
  habr: http://habr-runner:8080
interval_minutes:
  vk: 5
  habr: 10
`

func TestParseConfig(t *testing.T) {
	data := []byte(runnersYAML + `jobs:
  vk:
    - id: vk-backend
      params:
        query: backend
`)
	var cfg Config
	if err := ParseConfig(data, &cfg); err != nil {
		t.Fatal(err)
	}
	if err := ValidateConfig(&cfg); err != nil {
		t.Fatal(err)
	}
	if cfg.Runners["vk"] != "http://vk-runner:8080" || cfg.IntervalMinutes["vk"] != 5 {
		t.Fatalf("unexpected runner configuration: %#v", cfg)
	}
	jobs := cfg.Jobs["vk"]
	if len(jobs) != 1 || jobs[0].ID != "vk-backend" || jobs[0].Params["query"] != "backend" {
		t.Fatalf("unexpected jobs: %#v", jobs)
	}
}

func TestParseConfigRejectsInvalidYAML(t *testing.T) {
	var cfg Config
	if err := ParseConfig([]byte("runners: ["), &cfg); err == nil {
		t.Fatal("expected a YAML parse error")
	}
}

func TestConfigJobMode(t *testing.T) {
	cases := []struct {
		name string
		yaml string
		want string
	}{
		{name: "omitted", want: ModeScheduler},
		{name: "scheduler", yaml: ", mode: scheduler", want: ModeScheduler},
		{name: "dev", yaml: ", mode: dev", want: ModeDev},
		{name: "unknown", yaml: ", mode: periodic"},
		{name: "uppercase", yaml: ", mode: DEV"},
		{name: "surrounding spaces", yaml: `, mode: " dev "`},
		{name: "empty", yaml: `, mode: ""`},
		{name: "null", yaml: ", mode: null"},
		{name: "non-string", yaml: ", mode: 123"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var cfg Config
			err := ParseConfig([]byte(runnersYAML+"jobs: {vk: [{id: vk-job"+tc.yaml+"}]}\n"), &cfg)
			if err == nil {
				err = ValidateConfig(&cfg)
			}
			if tc.want == "" {
				if err == nil || !strings.Contains(err.Error(), "mode") {
					t.Fatalf("expected invalid mode error, got %v", err)
				}
				return
			}
			if err != nil {
				t.Fatal(err)
			}
			if got := cfg.Jobs["vk"][0].Mode; got != tc.want {
				t.Fatalf("mode = %q, want %q", got, tc.want)
			}
		})
	}
}

func TestValidateConfigRejectsInvalidJobs(t *testing.T) {
	cases := []struct {
		name string
		jobs string
		want string
	}{
		{name: "missing jobs", want: "no scheduled jobs"},
		{name: "empty jobs map", jobs: "jobs: {}\n", want: "no scheduled jobs"},
		{name: "empty list", jobs: "jobs: {vk: []}\n", want: "empty job list"},
		{name: "null list", jobs: "jobs: {vk: null}\n", want: "empty job list"},
		{name: "unknown runner", jobs: "jobs: {typo: [{id: typo-job}]}\n", want: "unknown runner [typo]"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			var cfg Config
			if err := ParseConfig([]byte(runnersYAML+tc.jobs), &cfg); err != nil {
				t.Fatal(err)
			}
			if err := ValidateConfig(&cfg); err == nil || !strings.Contains(err.Error(), tc.want) {
				t.Fatalf("want error containing %q, got %v", tc.want, err)
			}
		})
	}
}

func TestValidateConfigRejectsInvalidRunner(t *testing.T) {
	cases := []struct {
		name      string
		url       string
		intervals map[string]int
		want      string
	}{
		{name: "unsupported scheme", url: "https://runner", want: "unsupported URL scheme"},
		{name: "missing hostname", url: "http:///runs", want: "hostname is missing"},
		{name: "invalid port", url: "http://runner:65536", want: "invalid runner port"},
		{name: "missing interval", url: "http://runner", want: "doesn't have defined interval"},
		{name: "nonpositive interval", url: "http://runner", intervals: map[string]int{"vk": 0}, want: "incorrect interval"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			cfg := Config{
				Runners:         map[string]string{"vk": tc.url},
				IntervalMinutes: tc.intervals,
				Jobs:            map[string][]Job{"vk": {{ID: "vk-job"}}},
			}
			if err := ValidateConfig(&cfg); err == nil || !strings.Contains(err.Error(), tc.want) {
				t.Fatalf("want error containing %q, got %v", tc.want, err)
			}
		})
	}
}

func TestValidateConfigRejectsIntervalOverflow(t *testing.T) {
	maxMinutes := math.MaxInt64 / int64(time.Minute)
	cfg := Config{
		Runners:         map[string]string{"vk": "http://runner"},
		IntervalMinutes: map[string]int{"vk": int(maxMinutes)},
		Jobs:            map[string][]Job{"vk": {{ID: "vk-job"}}},
	}
	if err := ValidateConfig(&cfg); err != nil {
		t.Fatalf("largest representable minute interval should be valid: %v", err)
	}
	cfg.IntervalMinutes["vk"]++
	if err := ValidateConfig(&cfg); err == nil || !strings.Contains(err.Error(), "incorrect interval") {
		t.Fatalf("want interval overflow error, got %v", err)
	}
}

func TestParserLimits(t *testing.T) {
	for _, key := range []string{"max_seconds", "max_new"} {
		for _, value := range []string{"0", "-1", "true", "null", "1.5", "'2'", "2"} {
			var cfg Config
			input := runnersYAML + "jobs: {vk: [{id: demo, params: {" + key + ": " + value + "}}]}\n"
			if err := ParseConfig([]byte(input), &cfg); err != nil {
				t.Fatal(err)
			}
			err := ValidateConfig(&cfg)
			if value == "2" {
				if err != nil {
					t.Fatal(err)
				}
			} else if err == nil || !strings.Contains(err.Error(), key) {
				t.Errorf("%s=%s: expected a validation error, got %v", key, value, err)
			}
		}
	}
}

func TestRemovedPageLimit(t *testing.T) {
	for _, runner := range []string{"vk", "habr", "yandex"} {
		if err := validateParserLimits(runner, Job{ID: "demo", Params: map[string]any{"max_pages": 1}}); err == nil {
			t.Errorf("%s must reject max_pages", runner)
		}
	}
	for _, runner := range []string{"hirify", "web3career"} {
		if err := validateParserLimits(runner, Job{ID: "demo", Params: map[string]any{"max_pages": 1}}); err != nil {
			t.Errorf("%s must retain max_pages: %v", runner, err)
		}
	}
}
