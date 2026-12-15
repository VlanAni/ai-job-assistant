package worker

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/config"
)

func TestDoTaskPollsAcceptedRun(t *testing.T) {
	runIDs := make(chan string, 1)
	mux := http.NewServeMux()
	mux.HandleFunc("POST /v1/runs", func(w http.ResponseWriter, r *http.Request) {
		var request StartRunRequest
		if err := json.NewDecoder(r.Body).Decode(&request); err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		if request.RunID == "" || request.Mode != config.ModeScheduler || request.Params["query"] != "go" || r.Header.Get("Content-Type") != "application/json" {
			t.Errorf("unexpected start request: %+v", request)
			http.Error(w, "invalid start request", http.StatusBadRequest)
			return
		}
		select {
		case runIDs <- request.RunID:
		default:
			http.Error(w, "unexpected second POST", http.StatusConflict)
			return
		}
		writeRunnerJSON(t, w, http.StatusAccepted, RunResponse{RunID: request.RunID, Status: "accepted"})
	})
	mux.HandleFunc("GET /v1/runs/{id}", func(w http.ResponseWriter, r *http.Request) {
		select {
		case runID := <-runIDs:
			if r.PathValue("id") != runID {
				t.Errorf("poll ID = %q, want %q", r.PathValue("id"), runID)
				http.Error(w, "incorrect run ID", http.StatusNotFound)
				return
			}
			writeRunnerJSON(t, w, http.StatusOK, TaskResult{
				RunID:  runID,
				Status: "succeeded",
				Counts: &RunCounts{Inserted: 3, Ignored: 2},
			})
		default:
			http.Error(w, "unexpected GET", http.StatusNotFound)
		}
	})
	server := httptest.NewServer(mux)
	t.Cleanup(server.Close)

	ctx, cancel := context.WithTimeout(t.Context(), 10*time.Second)
	defer cancel()
	job := config.Job{ID: "vk", Params: map[string]any{"query": "go"}}
	result, err := DoTask(ctx, job, server.URL)
	if err != nil {
		t.Fatalf("DoTask: %v", err)
	}
	if result.Status != "succeeded" || result.Counts == nil || *result.Counts != (RunCounts{Inserted: 3, Ignored: 2}) {
		t.Fatalf("unexpected result: %+v", result)
	}
}

func TestDoTaskAcceptsDevRunWithoutDeliveryCounts(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var request StartRunRequest
		if err := json.NewDecoder(r.Body).Decode(&request); err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		if request.Mode != config.ModeDev || request.Params["city"] != "Moscow" {
			t.Errorf("unexpected preview start request: %+v", request)
			http.Error(w, "invalid preview start request", http.StatusBadRequest)
			return
		}
		writeRunnerJSON(t, w, http.StatusOK, RunResponse{RunID: request.RunID, Status: "succeeded"})
	}))
	t.Cleanup(server.Close)

	job := config.Job{ID: "vk-preview", Mode: config.ModeDev, Params: map[string]any{"city": "Moscow"}}
	result, err := DoTask(t.Context(), job, server.URL)
	if err != nil {
		t.Fatal(err)
	}
	if result.RunID == "" || result.Status != "succeeded" || result.Counts != nil {
		t.Fatalf("unexpected dev run result: %+v", result)
	}
}

func TestDoTaskTerminalResponseErrors(t *testing.T) {
	tests := []struct {
		name     string
		response map[string]any
		wantErr  string
		counts   *RunCounts
	}{
		{
			name:     "missing counts",
			response: map[string]any{"status": "succeeded"},
			wantErr:  "succeeded without counts",
		},
		{
			name:     "null counts",
			response: map[string]any{"status": "succeeded", "counts": nil},
			wantErr:  "succeeded without counts",
		},
		{
			name:     "partial result",
			response: map[string]any{"status": "partial", "reason": "backend timeout", "counts": RunCounts{Inserted: 1, Ignored: 2}},
			wantErr:  "partial: backend timeout",
			counts:   &RunCounts{Inserted: 1, Ignored: 2},
		},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				var request StartRunRequest
				if err := json.NewDecoder(r.Body).Decode(&request); err != nil {
					http.Error(w, err.Error(), http.StatusBadRequest)
					return
				}
				response := make(map[string]any, len(test.response)+1)
				for key, value := range test.response {
					response[key] = value
				}
				response["run_id"] = request.RunID
				writeRunnerJSON(t, w, http.StatusOK, response)
			}))
			t.Cleanup(server.Close)

			result, err := DoTask(t.Context(), config.Job{ID: "vk"}, server.URL)
			if err == nil || !strings.Contains(err.Error(), test.wantErr) {
				t.Fatalf("error = %v, want %q", err, test.wantErr)
			}
			if result.RunID == "" || result.Status != test.response["status"] {
				t.Fatalf("unexpected result: %+v", result)
			}
			if test.counts == nil {
				if result.Counts != nil {
					t.Fatalf("counts = %+v, want nil", *result.Counts)
				}
			} else if result.Counts == nil || *result.Counts != *test.counts {
				t.Fatalf("counts = %+v, want %+v", result.Counts, test.counts)
			}
		})
	}
}

func TestDoTaskCancelsRunnerRequest(t *testing.T) {
	started := make(chan struct{})
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if _, err := io.Copy(io.Discard, r.Body); err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		close(started)
		<-r.Context().Done()
	}))
	t.Cleanup(server.Close)

	ctx, cancel := context.WithCancel(t.Context())
	defer cancel()
	result := make(chan error, 1)
	go func() {
		_, err := DoTask(ctx, config.Job{ID: "vk"}, server.URL)
		result <- err
	}()

	select {
	case <-started:
		cancel()
	case <-time.After(3 * time.Second):
		t.Fatal("request did not reach the runner")
	}
	select {
	case err := <-result:
		if !errors.Is(err, context.Canceled) {
			t.Fatalf("error = %v, want context.Canceled", err)
		}
	case <-time.After(3 * time.Second):
		t.Fatal("DoTask did not return after cancellation")
	}
}

func writeRunnerJSON(t *testing.T, w http.ResponseWriter, status int, response any) {
	t.Helper()
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	if err := json.NewEncoder(w).Encode(response); err != nil {
		t.Errorf("write runner response: %v", err)
	}
}
