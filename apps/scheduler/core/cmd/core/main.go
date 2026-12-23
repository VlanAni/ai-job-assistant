package main

import (
	"context"
	"flag"
	"fmt"
	"maps"
	"net/url"
	"os"
	"os/signal"
	"slices"
	"sync"
	"syscall"

	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/config"
	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/logger"
	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/worker"
)

func main() {
	listRunnerHosts := flag.Bool("list-runner-hosts", false, "print the hosts of runners with scheduled jobs and exit")
	flag.Parse()
	if flag.NArg() != 0 {
		flag.Usage()
		os.Exit(2)
	}

	log := logger.New()
	if *listRunnerHosts {
		if err := printRunnerHosts(); err != nil {
			log.Error(err.Error())
			os.Exit(1)
		}
		return
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	err := run(ctx, log)
	stop()
	if err != nil {
		log.Error(err.Error())
		os.Exit(1)
	}
}

func loadConfig() (*config.Config, error) {
	configurationPath := os.Getenv("SCHEDULER_CONFIGURATION_PATH")
	if configurationPath == "" {
		return nil, fmt.Errorf("SCHEDULER_CONFIGURATION_PATH is required")
	}

	yamlData, err := os.ReadFile(configurationPath)
	if err != nil {
		return nil, fmt.Errorf("read scheduler configuration %q: %w", configurationPath, err)
	}

	var schedConfig config.Config
	if err := config.ParseConfig(yamlData, &schedConfig); err != nil {
		return nil, fmt.Errorf("parse scheduler configuration %q: %w", configurationPath, err)
	}
	if err := config.ValidateConfig(&schedConfig); err != nil {
		return nil, fmt.Errorf("validate scheduler configuration %q: %w", configurationPath, err)
	}
	return &schedConfig, nil
}

func printRunnerHosts() error {
	schedConfig, err := loadConfig()
	if err != nil {
		return err
	}

	hosts := make(map[string]struct{}, len(schedConfig.Jobs))
	for runner := range schedConfig.Jobs {
		endpoint, err := url.Parse(schedConfig.Runners[runner])
		if err != nil {
			return fmt.Errorf("parse URL for runner %q: %w", runner, err)
		}
		hosts[endpoint.Hostname()] = struct{}{}
	}
	for _, host := range slices.Sorted(maps.Keys(hosts)) {
		if _, err := fmt.Fprintln(os.Stdout, host); err != nil {
			return err
		}
	}
	return nil
}

func run(ctx context.Context, log *logger.SchedulerLogger) error {
	schedConfig, err := loadConfig()
	if err != nil {
		return err
	}
	log.Info("scheduler configuration loaded")

	workerConfigs := worker.ProcessConfig(schedConfig, log)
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
