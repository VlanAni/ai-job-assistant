package worker

import (
	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/config"
	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/logger"
)

type WorkerConfig struct {
	Url			string
	Tasks		[]config.Job
	Interval	int
	Logger		*logger.SchedulerLogger
}