package config

import (
	"fmt"
	"net/url"
	"strconv"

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

func ParseConfig(configByteData []byte, dst *Config) (error) {
	err := yaml.Unmarshal(configByteData, &dst)

	if err != nil {
		dst = &Config{}
		return fmt.Errorf("failed to parse YAML-config for the scheduler: %s", err)
	}

	return nil
}

func ValidateConfig(c *Config) error {
	definedRunners := make([]string, 0, len(c.Runners))

	for runnerId, runnerUrl := range c.Runners {
		u, err := url.Parse(runnerUrl)
		if err != nil {
			return fmt.Errorf("runner [%s] has invalid runner URL: %w", runnerId, err)
		}

		if u.Scheme != "http" {
			return fmt.Errorf("runner [%s] has supported URL scheme: %q", runnerId, u.Scheme)
		}

		if u.Hostname() == "" {
			return fmt.Errorf("runner [%s] hostname is missing", runnerId)
		}

		if u.Port() != "" {
			port, err := strconv.Atoi(u.Port())
			if err != nil || port < 1 || port > 65535 {
				return fmt.Errorf("runner [%s] has invalid runner port: %q", runnerId, u.Port())
			}
		}

		definedRunners = append(definedRunners, runnerId)
	}

	for _, runnerId := range definedRunners {
		interval, ok := c.IntervalMinutes[runnerId]

		if !ok {
			return fmt.Errorf("runner [%s] doesn't have defined interval", runnerId)
		} else {
			if !(interval > 0) {
				return fmt.Errorf("runner [%s] has incorrect interval: [%d]", runnerId, interval)
			}
		}
	}

	return nil
}
