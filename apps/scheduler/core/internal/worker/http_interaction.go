package worker

type StartRunRequest struct {
    RunID  string         `json:"run_id"`
    Params map[string]any `json:"params"`
}

type RunResponse struct {
    RunID  string `json:"run_id"`
    Status string `json:"status"`
}

