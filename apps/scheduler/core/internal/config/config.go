package config

import (
	"fmt"
	"math"
	"net/url"
	"strconv"
	"time"

	"gopkg.in/yaml.v3"
)

type Job struct {
	ID     string         `yaml:"id"`
	Params map[string]any `yaml:"params"`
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
	}

	return nil
}
