package main

import (
	"context"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/logger"
)

func TestRunRequiresConfigurationPath(t *testing.T) {
	t.Setenv("SCHEDULER_CONFIGURATION_PATH", "")
	err := run(t.Context(), logger.New())
	if err == nil || !strings.Contains(err.Error(), "SCHEDULER_CONFIGURATION_PATH") {
		t.Fatalf("expected missing configuration path error, got %v", err)
	}
}

func TestRunKeepsWorkersAliveAndCancelsRequests(t *testing.T) {
	started := make(chan struct{}, 1)
	requestCanceled := make(chan struct{}, 1)
	releaseServer := make(chan struct{})
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost || r.URL.Path != "/v1/runs" {
			http.NotFound(w, r)
			return
		}
		if _, err := io.Copy(io.Discard, r.Body); err != nil {
			return
		}
		started <- struct{}{}
		select {
		case <-r.Context().Done():
			requestCanceled <- struct{}{}
		case <-releaseServer:
		}
	}))
	defer server.Close()
	defer close(releaseServer)

	path := filepath.Join(t.TempDir(), "scheduler.yaml")
	cfg := fmt.Sprintf("runners:\n  vk: %q\ninterval_minutes:\n  vk: 1\njobs:\n  vk:\n    - id: vk\n", server.URL)
	if err := os.WriteFile(path, []byte(cfg), 0o600); err != nil {
		t.Fatal(err)
	}
	t.Setenv("SCHEDULER_CONFIGURATION_PATH", path)

	ctx, cancel := context.WithTimeout(t.Context(), 4*time.Second)
	defer cancel()
	done := make(chan error, 1)
	go func() {
		done <- run(ctx, logger.New())
	}()

	select {
	case <-started:
	case err := <-done:
		t.Fatalf("scheduler exited before its worker made a request: %v", err)
	case <-ctx.Done():
		t.Fatal("worker did not make a request")
	}
	select {
	case err := <-done:
		t.Fatalf("scheduler exited with an active request: %v", err)
	default:
	}

	cancel()
	select {
	case <-requestCanceled:
	case <-time.After(3 * time.Second):
		t.Fatal("shutdown did not cancel the runner request")
	}
	select {
	case err := <-done:
		if err != nil {
			t.Fatal(err)
		}
	case <-time.After(3 * time.Second):
		t.Fatal("scheduler did not stop")
	}
}
