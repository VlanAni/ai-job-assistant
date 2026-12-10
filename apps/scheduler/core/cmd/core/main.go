package main

import (
	"context"
	"fmt"
	"os"
	"os/signal"
	"sync"
	"syscall"

	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/config"
	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/logger"
	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/worker"
)

func main() {
	log := logger.New()
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	err := run(ctx, log)
	stop()
	if err != nil {
		log.Error(err.Error())
		os.Exit(1)
	}
}

func run(ctx context.Context, log *logger.SchedulerLogger) error {
	configurationPath := os.Getenv("SCHEDULER_CONFIGURATION_PATH")
	if configurationPath == "" {
		return fmt.Errorf("SCHEDULER_CONFIGURATION_PATH is required")
	}

	yamlData, err := os.ReadFile(configurationPath)
	if err != nil {
		return fmt.Errorf("read scheduler configuration %q: %w", configurationPath, err)
	}

	var schedConfig config.Config
	if err := config.ParseConfig(yamlData, &schedConfig); err != nil {
		return fmt.Errorf("parse scheduler configuration %q: %w", configurationPath, err)
	}
	if err := config.ValidateConfig(&schedConfig); err != nil {
		return fmt.Errorf("validate scheduler configuration %q: %w", configurationPath, err)
	}
	log.Info("scheduler configuration loaded")

	workerConfigs := worker.ProcessConfig(&schedConfig, log)
	var workers sync.WaitGroup
	for i := range workerConfigs {
		workers.Go(func() {
			worker.Run(ctx, &workerConfigs[i])
		})
	}
	log.Info(fmt.Sprintf("started %d scheduler worker(s)", len(workerConfigs)))
	workers.Wait()
	return nil
}
