package worker

import "github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/config"

type taskLogger interface {
	LogResult(jobID string, newVacancies, updatedVacancies, ignoredVacancies int)
	LogDevResult(jobID, runID string)
	LogError(jobID string, err error)
}

type WorkerConfig struct {
	Url      string
	Tasks    []config.Job
	Interval int
	Logger   taskLogger
}
