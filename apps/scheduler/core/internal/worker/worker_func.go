package worker

import (
	"time"
)

func Run(wc *WorkerConfig) {
	
	url := wc.Url
	interval := wc.Interval
	tasks := wc.Tasks

	for ;; {
		for _, task := range tasks {
			taskRes, err := DoTask(task, url)

			if err != nil {
				wc.Logger.LogError(task.ID, err)
			} else {
				wc.Logger.LogResult(task.ID, taskRes.Counts.Inserted, taskRes.Counts.Ignored)
			}

			time.Sleep(time.Minute * time.Duration(interval))
		}
	}

}