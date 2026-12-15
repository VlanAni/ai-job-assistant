package worker

import (
	"context"
	"errors"
	"testing"
	"time"

	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/config"
)

type reportedRun struct {
	jobID   string
	added   int
	updated int
	ignored int
}

type reportedError struct {
	jobID string
	err   error
}

type reportedDevRun struct {
	jobID string
	runID string
}

type taskLogMock struct {
	reports    chan reportedRun
	devReports chan reportedDevRun
	errors     chan reportedError
}

func newTaskLogMock() *taskLogMock {
	return &taskLogMock{
		reports:    make(chan reportedRun, 1),
		devReports: make(chan reportedDevRun, 1),
		errors:     make(chan reportedError, 1),
	}
}

func (l *taskLogMock) LogResult(jobID string, added, updated, ignored int) {
	l.reports <- reportedRun{jobID: jobID, added: added, updated: updated, ignored: ignored}
}

func (l *taskLogMock) LogDevResult(jobID, runID string) {
	l.devReports <- reportedDevRun{jobID: jobID, runID: runID}
}

func (l *taskLogMock) LogError(jobID string, err error) {
	l.errors <- reportedError{jobID: jobID, err: err}
}

func receive[T any](t *testing.T, ch <-chan T) T {
	t.Helper()
	select {
	case value := <-ch:
		return value
	case <-time.After(3 * time.Second):
		t.Fatal("timed out waiting for worker event")
		var zero T
		return zero
	}
}

func TestRunReportsPartialCountsAndError(t *testing.T) {
	ctx, cancel := context.WithCancel(t.Context())
	defer cancel()

	log := newTaskLogMock()
	wc := WorkerConfig{
		Url:      "http://runner",
		Tasks:    []config.Job{{ID: "first"}, {ID: "second"}},
		Interval: 1,
		Logger:   log,
	}
	type invocation struct {
		jobID string
		url   string
	}
	calls := make(chan invocation, 2)
	release := make(chan struct{})
	wantErr := errors.New("partial run")
	doTask := func(ctx context.Context, job config.Job, url string) (TaskResult, error) {
		calls <- invocation{jobID: job.ID, url: url}
		select {
		case <-release:
			return TaskResult{Counts: &RunCounts{Inserted: 2, Ignored: 3}}, wantErr
		case <-ctx.Done():
			return TaskResult{}, ctx.Err()
		}
	}
	done := make(chan struct{})
	go func() {
		defer close(done)
		run(ctx, &wc, doTask)
	}()

	if call := receive(t, calls); call != (invocation{jobID: "first", url: wc.Url}) {
		t.Fatalf("unexpected task invocation: %+v", call)
	}
	close(release)
	if got := receive(t, log.reports); got != (reportedRun{jobID: "first", added: 2, ignored: 3}) {
		t.Fatalf("unexpected report: %+v", got)
	}
	if got := receive(t, log.errors); got.jobID != "first" || !errors.Is(got.err, wantErr) {
		t.Fatalf("unexpected error log: %+v", got)
	}

	cancel()
	receive(t, done)
	select {
	case call := <-calls:
		t.Fatalf("unexpected second invocation before the interval: %+v", call)
	default:
	}
}

func TestRunLogsDevResultsWithoutDeliveryCounts(t *testing.T) {
	ctx, cancel := context.WithCancel(t.Context())
	defer cancel()

	log := newTaskLogMock()
	wc := WorkerConfig{Tasks: []config.Job{{ID: "preview", Mode: config.ModeDev}}, Interval: 1, Logger: log}
	done := make(chan struct{})
	go func() {
		defer close(done)
		run(ctx, &wc, func(context.Context, config.Job, string) (TaskResult, error) {
			return TaskResult{RunID: "abc", Status: "succeeded", Counts: &RunCounts{Inserted: 1}}, nil
		})
	}()

	if got := receive(t, log.devReports); got != (reportedDevRun{jobID: "preview", runID: "abc"}) {
		t.Fatalf("unexpected dev run log: %+v", got)
	}
	cancel()
	receive(t, done)
	select {
	case got := <-log.reports:
		t.Fatalf("dev run logged as a delivery: %+v", got)
	default:
	}
}

func TestRunCancelsAndWaitsForInFlightTask(t *testing.T) {
	ctx, cancel := context.WithCancel(t.Context())
	defer cancel()

	log := newTaskLogMock()
	wc := WorkerConfig{Tasks: []config.Job{{ID: "active"}}, Interval: 1, Logger: log}
	started := make(chan struct{})
	stopped := make(chan struct{})
	doTask := func(ctx context.Context, _ config.Job, _ string) (TaskResult, error) {
		close(started)
		<-ctx.Done()
		close(stopped)
		return TaskResult{}, ctx.Err()
	}
	done := make(chan struct{})
	go func() {
		defer close(done)
		run(ctx, &wc, doTask)
	}()

	receive(t, started)
	cancel()
	receive(t, done)
	select {
	case <-stopped:
	default:
		t.Fatal("worker exited before the task stopped")
	}
	select {
	case got := <-log.errors:
		t.Fatalf("normal shutdown recorded as a task failure: %+v", got)
	default:
	}
}

func TestRunReturnsWithNoTasks(t *testing.T) {
	ctx, cancel := context.WithCancel(t.Context())
	defer cancel()
	done := make(chan struct{})
	go func() {
		defer close(done)
		run(ctx, &WorkerConfig{}, nil)
	}()
	receive(t, done)
}
