package logger

import (
	"bytes"
	"encoding/json"
	"errors"
	"testing"

	"go.uber.org/zap/zapcore"
)

func TestLoggerStreams(t *testing.T) {
	var stdout, stderr bytes.Buffer
	log := newLogger(zapcore.AddSync(&stdout), zapcore.AddSync(&stderr))
	log.Info("configuration loaded")
	log.Error("configuration failed")
	log.LogResult("vk", 2, 0, 3)
	log.LogError("vk", errors.New("runner unavailable"))
	log.LogError("vk", nil)

	type logEntry struct {
		Level   string `json:"level"`
		Message string `json:"msg"`
		JobID   string `json:"job_id"`
		Added   int    `json:"new_vacancies"`
		Updated int    `json:"updated_vacancies"`
		Ignored int    `json:"ignored"`
		Error   string `json:"error"`
	}
	for _, stream := range []struct {
		name string
		log  *bytes.Buffer
		want []logEntry
	}{
		{
			name: "stdout",
			log:  &stdout,
			want: []logEntry{
				{Level: "info", Message: "configuration loaded"},
				{Level: "info", Message: "parser run result", JobID: "vk", Added: 2, Ignored: 3},
			},
		},
		{
			name: "stderr",
			log:  &stderr,
			want: []logEntry{
				{Level: "error", Message: "configuration failed"},
				{Level: "error", Message: "parser run error", JobID: "vk", Error: "runner unavailable"},
			},
		},
	} {
		t.Run(stream.name, func(t *testing.T) {
			decoder := json.NewDecoder(stream.log)
			for _, want := range stream.want {
				var got logEntry
				if err := decoder.Decode(&got); err != nil {
					t.Fatal(err)
				}
				if got != want {
					t.Errorf("got %+v, want %+v", got, want)
				}
			}
			if decoder.More() {
				t.Error("unexpected extra log entry")
			}
		})
	}
}

func TestLoggerDevRunOmitsDeliveryCounts(t *testing.T) {
	var stdout, stderr bytes.Buffer
	log := newLogger(zapcore.AddSync(&stdout), zapcore.AddSync(&stderr))
	log.LogDevResult("vk-preview", "run-id")

	var entry map[string]any
	if err := json.Unmarshal(stdout.Bytes(), &entry); err != nil {
		t.Fatal(err)
	}
	if entry["level"] != "info" || entry["msg"] != "parser dev run completed" || entry["job_id"] != "vk-preview" || entry["run_id"] != "run-id" {
		t.Fatalf("unexpected dev run log: %+v", entry)
	}
	for _, field := range []string{"new_vacancies", "updated_vacancies", "ignored"} {
		if _, exists := entry[field]; exists {
			t.Errorf("dev run log contains delivery field %q", field)
		}
	}
	if stderr.Len() != 0 {
		t.Errorf("unexpected stderr: %s", stderr.String())
	}
}
