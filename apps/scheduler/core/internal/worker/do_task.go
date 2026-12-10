package worker

import (
	"bytes"
	"context"
	"crypto/rand"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"time"

	"github.com/kiko-ai-assistant/ai-job-assistant/apps/scheduler/core/internal/config"
)

var runnerHTTPClient = &http.Client{
	Timeout: 5 * time.Second,
	CheckRedirect: func(*http.Request, []*http.Request) error {
		return http.ErrUseLastResponse
	},
}

type TaskResult struct {
	RunID  string     `json:"run_id"`
	Status string     `json:"status"`
	Reason string     `json:"reason"`
	Counts *RunCounts `json:"counts"`
}

type RunCounts struct {
	Inserted int `json:"inserted"`
	Ignored  int `json:"ignored"`
}

type RunnerHTTPError struct {
	StatusCode int
	Body       string
}

func (e *RunnerHTTPError) Error() string {
	return fmt.Sprintf("runner returned HTTP %d: %q", e.StatusCode, e.Body)
}

func DoTask(ctx context.Context, job config.Job, baseURL string) (TaskResult, error) {
	var id [16]byte
	if _, err := rand.Read(id[:]); err != nil {
		return TaskResult{}, fmt.Errorf("generate run ID: %w", err)
	}
	id[6] = (id[6] & 0x0f) | 0x40
	id[8] = (id[8] & 0x3f) | 0x80
	runID := fmt.Sprintf("%x-%x-%x-%x-%x", id[:4], id[4:6], id[6:8], id[8:10], id[10:])

	base, err := url.Parse(baseURL)
	if err != nil {
		return TaskResult{}, fmt.Errorf("parse runner URL: %w", err)
	}
	runsURL := base.JoinPath("v1", "runs")
	runURL := runsURL.JoinPath(runID).String()

	params := job.Params
	if params == nil {
		params = map[string]any{}
	}
	body, err := json.Marshal(struct {
		RunID  string         `json:"run_id"`
		Params map[string]any `json:"params"`
	}{RunID: runID, Params: params})
	if err != nil {
		return TaskResult{}, fmt.Errorf("encode job %q: %w", job.ID, err)
	}

	ctx, cancel := context.WithTimeout(ctx, 35*time.Minute)
	defer cancel()

	run, err := requestRun(ctx, http.MethodPost, runsURL.String(), body)
	for {
		if err != nil {
			return TaskResult{RunID: runID}, fmt.Errorf("job %q, run %s: %w", job.ID, runID, err)
		}
		if run.RunID != runID {
			return TaskResult{RunID: runID}, fmt.Errorf("job %q: runner returned unexpected run ID %q", job.ID, run.RunID)
		}
		switch run.Status {
		case "succeeded":
			if run.Counts == nil {
				return run, fmt.Errorf("job %q, run %s: runner reported succeeded without counts", job.ID, runID)
			}
			return run, nil
		case "partial", "failed", "interrupted":
			return run, fmt.Errorf("job %q, run %s ended with status %s: %s", job.ID, runID, run.Status, run.Reason)
		case "accepted", "queued", "running":
		default:
			return run, fmt.Errorf("job %q: unknown run status %q", job.ID, run.Status)
		}

		select {
		case <-ctx.Done():
			return run, fmt.Errorf("wait for run %s: %w", runID, ctx.Err())
		case <-time.After(2 * time.Second):
		}
		run, err = requestRun(ctx, http.MethodGet, runURL, nil)
	}
}

func requestRun(ctx context.Context, method, endpoint string, body []byte) (TaskResult, error) {
	for attempt := 1; ; attempt++ {
		req, err := http.NewRequestWithContext(ctx, method, endpoint, bytes.NewReader(body))
		if err != nil {
			return TaskResult{}, err
		}
		if body != nil {
			req.Header.Set("Content-Type", "application/json")
		}
		resp, err := runnerHTTPClient.Do(req)
		if err == nil {
			return decodeRunResponse(method, resp)
		}
		if attempt == 3 || ctx.Err() != nil {
			return TaskResult{}, err
		}
		select {
		case <-ctx.Done():
			return TaskResult{}, ctx.Err()
		case <-time.After(250 * time.Millisecond):
		}
	}
}

func decodeRunResponse(method string, resp *http.Response) (TaskResult, error) {
	defer resp.Body.Close()

	const maxBodySize = 64 << 10
	data, err := io.ReadAll(io.LimitReader(resp.Body, maxBodySize+1))
	if err != nil {
		return TaskResult{}, fmt.Errorf("read runner response: %w", err)
	}
	if resp.StatusCode != http.StatusOK &&
		!(method == http.MethodPost && resp.StatusCode == http.StatusAccepted) {
		if len(data) > 1024 {
			data = data[:1024]
		}
		return TaskResult{}, &RunnerHTTPError{StatusCode: resp.StatusCode, Body: string(data)}
	}
	if len(data) > maxBodySize {
		return TaskResult{}, fmt.Errorf("runner response exceeds %d bytes", maxBodySize)
	}

	var run TaskResult
	if err := json.Unmarshal(data, &run); err != nil {
		return TaskResult{}, fmt.Errorf("decode runner response: %w", err)
	}
	return run, nil
}
