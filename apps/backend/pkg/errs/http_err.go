package errs

import (
	"errors"
	"log/slog"
	"net/http"
)

var (
	ErrInvalidJSON       = errors.New("invalid json")
	ErrInvalidIdentifier = errors.New("invalid identifier format")
	ErrTokenExpired      = errors.New("token expired")
	ErrPermissionDenied  = errors.New("permission denied")
)

type OutErr struct {
	Status     int
	Code       string
	Message    string
	Details    []FieldError
	RetryAfter int
	Reason     error
	Level      slog.Level
}

func NewOutError(status int, code, msg string, details []FieldError, reason error) *OutErr {
	return &OutErr{
		Status:  status,
		Code:    code,
		Message: msg,
		Details: details,
		Reason:  reason,
		Level:   levelForCode(status),
	}
}

func levelForCode(code int) slog.Level {
	switch code {
	case http.StatusBadRequest,
		http.StatusNotFound,
		http.StatusUnprocessableEntity,
		http.StatusConflict:
		return slog.LevelWarn
	default:
		return slog.LevelError
	}
}
