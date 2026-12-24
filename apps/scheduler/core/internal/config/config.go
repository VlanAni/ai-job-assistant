package config

import (
	"fmt"
	"math"
	"net/url"
	"strconv"
	"time"

	"gopkg.in/yaml.v3"
)

const (
	ModeScheduler = "scheduler"
	ModeDev       = "dev"
)

type Job struct {
	ID     string         `yaml:"id"`
	Mode   string         `yaml:"mode"`
	Params map[string]any `yaml:"params"`
}

func (j *Job) UnmarshalYAML(value *yaml.Node) error {
	var fields struct {
		ID     string         `yaml:"id"`
		Mode   yaml.Node      `yaml:"mode"`
		Params map[string]any `yaml:"params"`
	}
	if err := value.Decode(&fields); err != nil {
		return err
	}

	mode := ModeScheduler
	if fields.Mode.Kind != 0 {
		if fields.Mode.ShortTag() != "!!str" {
			return fmt.Errorf("job [%s] mode must be scheduler or dev", fields.ID)
		}
		if err := fields.Mode.Decode(&mode); err != nil {
			return err
		}
		if mode == "" {
			return fmt.Errorf("job [%s] mode must be scheduler or dev", fields.ID)
		}
	}

	*j = Job{ID: fields.ID, Mode: mode, Params: fields.Params}
	return nil
}

func (j Job) EffectiveMode() string {
	if j.Mode == "" {
		return ModeScheduler
	}
	return j.Mode
}

type Config struct {
	Runners         map[string]string `yaml:"runners"`
	IntervalMinutes map[string]int    `yaml:"interval_minutes"`
	Jobs            map[string][]Job  `yaml:"jobs"`
}

func ParseConfig(configByteData []byte, dst *Config) error {
	err := yaml.Unmarshal(configByteData, &dst)

	if err != nil {
		dst = &Config{}
		return fmt.Errorf("failed to parse YAML-config for the scheduler: %s", err)
	}

	return nil
}

func ValidateConfig(c *Config) error {
	const maxIntervalMinutes = math.MaxInt64 / int64(time.Minute)

	for runnerID, runnerURL := range c.Runners {
		u, err := url.Parse(runnerURL)
		if err != nil {
			return fmt.Errorf("runner [%s] has invalid runner URL: %w", runnerID, err)
		}

		if u.Scheme != "http" {
			return fmt.Errorf("runner [%s] has unsupported URL scheme: %q", runnerID, u.Scheme)
		}

		if u.Hostname() == "" {
			return fmt.Errorf("runner [%s] hostname is missing", runnerID)
		}

		if u.Port() != "" {
			port, err := strconv.Atoi(u.Port())
			if err != nil || port < 1 || port > 65535 {
				return fmt.Errorf("runner [%s] has invalid runner port: %q", runnerID, u.Port())
			}
		}

		interval, ok := c.IntervalMinutes[runnerID]
		if !ok {
			return fmt.Errorf("runner [%s] doesn't have defined interval", runnerID)
		}
		if interval <= 0 || int64(interval) > maxIntervalMinutes {
			return fmt.Errorf("runner [%s] has incorrect interval: [%d]", runnerID, interval)
		}
	}

	if len(c.Jobs) == 0 {
		return fmt.Errorf("configuration has no scheduled jobs")
	}
	for runnerID, jobs := range c.Jobs {
		if _, ok := c.Runners[runnerID]; !ok {
			return fmt.Errorf("jobs reference unknown runner [%s]", runnerID)
		}
		if len(jobs) == 0 {
			return fmt.Errorf("runner [%s] has an empty job list", runnerID)
		}
		for _, job := range jobs {
			if err := validateParserLimits(runnerID, job); err != nil {
				return err
			}
			switch job.EffectiveMode() {
			case ModeScheduler, ModeDev:
			default:
				return fmt.Errorf("runner [%s] job [%s] has unsupported mode: %q", runnerID, job.ID, job.Mode)
			}
		}
	}

	return nil
}

func validateParserLimits(runnerID string, job Job) error {
	if runnerID != "vk" && runnerID != "habr" && runnerID != "yandex" {
		return nil
	}
	if _, exists := job.Params["max_pages"]; exists {
		return fmt.Errorf("runner [%s] job [%s] max_pages is no longer supported; use max_new", runnerID, job.ID)
	}
	for _, key := range []string{"max_new", "max_seconds"} {
		value, ok := job.Params[key]
		if !ok {
			continue
		}
		if n, valid := value.(int); !valid || n < 1 {
			return fmt.Errorf("runner [%s] job [%s] %s must be a positive integer", runnerID, job.ID, key)
		}
	}
	return nil
}
