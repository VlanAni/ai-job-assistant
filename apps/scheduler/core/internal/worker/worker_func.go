package worker

import (
	"context"
	"errors"
	"time"

	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/config"
)

type taskFunc func(context.Context, config.Job, string) (TaskResult, error)

type taskOutcome struct {
	result TaskResult
	err    error
}

func Run(ctx context.Context, wc *WorkerConfig) {
	run(ctx, wc, DoTask)
}

func run(ctx context.Context, wc *WorkerConfig, doTask taskFunc) {
	if len(wc.Tasks) == 0 {
		return
	}
	interval := time.Duration(wc.Interval) * time.Minute

	for {
		for _, job := range wc.Tasks {
			if ctx.Err() != nil {
				return
			}

			completed := make(chan taskOutcome)
			go func() {
				result, err := doTask(ctx, job, wc.Url)
				completed <- taskOutcome{result: result, err: err}
			}()
			outcome := <-completed

			if job.EffectiveMode() == config.ModeDev {
				if outcome.err == nil {
					wc.Logger.LogDevResult(job.ID, outcome.result.RunID)
				}
			} else if counts := outcome.result.Counts; counts != nil {
				const updatedVacancies = 0
				wc.Logger.LogResult(job.ID, counts.Inserted, updatedVacancies, counts.Ignored)
			}
			if outcome.err != nil && !errors.Is(outcome.err, ctx.Err()) {
				wc.Logger.LogError(job.ID, outcome.err)
			}

			select {
			case <-ctx.Done():
				return
			case <-time.After(interval):
			}
		}
	}
}
