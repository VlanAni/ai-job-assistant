package worker

import (
	"maps"
	"slices"

	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/config"
	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/logger"
)

func ProcessConfig(c *config.Config, log *logger.SchedulerLogger) ([]WorkerConfig) {
	runners := slices.Sorted(maps.Keys(c.Runners))

	workerConfig := make([]WorkerConfig, 0, len(runners))

	for _, runner := range runners {
		url := c.Runners[runner]
		interval := c.IntervalMinutes[runner]
		jobs, ok := c.Jobs[runner]

		if ok {
			workerConfig = append(workerConfig, WorkerConfig{
				Url: url,
				Interval: interval,
				Tasks: jobs,
				Logger: log,
			})
		}
	}

	return workerConfig
}