package main

import (
	"fmt"
	"os"

	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/config"
	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/logger"
	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/worker"
)



func main() {

	log := logger.New()

	configurationPath, exists := os.LookupEnv("SCHEDULER_CONFIGURATION_PATH")

	if (!exists) {
		log.Error("failed to find SCHEDULER_CONFIGURATION_PATH variable in the environment")

		return
	}

	yamlData, yamlReadingError := os.ReadFile(configurationPath)

	if yamlReadingError != nil {
		log.Error(
			fmt.Sprintf("failed to read configuration [%s] because of this error [%s]", 
			configurationPath, 
			yamlReadingError),
		)

		return
	}

	var schedConfig config.Config 

	parsingError := config.ParseConfig(yamlData, &schedConfig)

	if parsingError != nil {
		log.Error(
			fmt.Sprintf("failed to parse config from [%s] because of this error [%s]", 
			configurationPath, 
			parsingError),
		)

		return
	}

	validatingError := config.ValidateConfig(&schedConfig)

	if validatingError != nil {
		log.Error(
			fmt.Sprintf("validator dismissed config from [%s] because of [%s]", 
			configurationPath, 
			validatingError),
		)

		return
	}

	log.Info(
		fmt.Sprintf(
			"the config from [%s] was read, parsed and validated successfully", 
			configurationPath),
	)

	workerConfigs := worker.ProcessConfig(&schedConfig, log)
	
	for _, wc := range workerConfigs {
		go worker.Run(&wc)
		log.Info(fmt.Sprintf("worker for the URL [%s] has been started", wc.Url))
	}

	log.Info(fmt.Sprintf("[%d] workers have been started", len(workerConfigs)))

}