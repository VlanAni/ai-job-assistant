package dto

import "time"

type ErrorCode string

const (
	ErrorCodeInvalidRequest       ErrorCode = "invalid_request"
	ErrorCodeUnauthenticated      ErrorCode = "unauthenticated"
	ErrorCodeTokenExpired         ErrorCode = "token_expired"
	ErrorCodePermissionDenied     ErrorCode = "permission_denied"
	ErrorCodeNotFound             ErrorCode = "not_found"
	ErrorCodeConflict             ErrorCode = "conflict"
	ErrorCodePayloadTooLarge      ErrorCode = "payload_too_large"
	ErrorCodeUnsupportedMediaType ErrorCode = "unsupported_media_type"
	ErrorCodeValidationFailed     ErrorCode = "validation_failed"
	ErrorCodeRateLimited          ErrorCode = "rate_limited"
	ErrorCodeInternalError        ErrorCode = "internal_error"
)

type ErrorDetail struct {
	Location string `json:"location,omitempty"`
	Field    string `json:"field,omitempty"`
	Reason   string `json:"reason,omitempty"`
	Message  string `json:"message"`
}

type ErrorBody struct {
	Code      ErrorCode     `json:"code"`
	Message   string        `json:"message"`
	Details   []ErrorDetail `json:"details,omitempty"`
	RequestID string        `json:"request_id"`
}

type ErrorResponse struct {
	Error ErrorBody `json:"error"`
}

type SalaryDTO struct {
	Text     *string `json:"text"`
	From     *int    `json:"from"`
	To       *int    `json:"to"`
	Currency *string `json:"currency"`
}

type LocationDTO struct {
	Text    *string `json:"text"`
	Country *string `json:"country"`
	City    *string `json:"city"`
}

type VacancyRequest struct {
	ExternalID      string       `json:"external_id"`
	Source          string       `json:"source"`
	Title           string       `json:"title"`
	Company         *string      `json:"company"`
	Salary          *SalaryDTO   `json:"salary"`
	Grade           string       `json:"grade"`
	EmploymentTypes []string     `json:"employment_types"`
	Location        *LocationDTO `json:"location"`
	Description     string       `json:"description"`
	URL             string       `json:"url"`
	PublishedAt     time.Time    `json:"published_at"`
	ParsedAt        time.Time    `json:"parsed_at"`
}

type VacancyResponse struct {
	ID              string       `json:"id"`
	ExternalID      string       `json:"external_id"`
	Source          string       `json:"source"`
	Title           string       `json:"title"`
	Company         *string      `json:"company"`
	Salary          *SalaryDTO   `json:"salary"`
	Grade           string       `json:"grade"`
	EmploymentTypes []string     `json:"employment_types"`
	Location        *LocationDTO `json:"location"`
	Description     string       `json:"description"`
	URL             string       `json:"url"`
	PublishedAt     time.Time    `json:"published_at"`
	ParsedAt        time.Time    `json:"parsed_at"`
}

type UserResponse struct {
	ID         string    `json:"id"`
	TelegramID int64     `json:"telegram_id"`
	Username   *string   `json:"username"`
	FirstName  *string   `json:"first_name"`
	LastName   *string   `json:"last_name"`
	Language   string    `json:"language"`
	CreatedAt  time.Time `json:"created_at"`
	UpdatedAt  time.Time `json:"updated_at"`
}

type CVResponse struct {
	ID        string    `json:"id"`
	UserID    string    `json:"user_id"`
	FileID    string    `json:"cv_file_id"`
	Path      string    `json:"cv_path"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`
}

type UserSettingsResponse struct {
	ID              int64     `json:"id"`
	UserID          string    `json:"user_id"`
	Skills          []string  `json:"skills"`
	Grade           *string   `json:"grade"`
	EmploymentTypes []string  `json:"employment_types"`
	Location        *string   `json:"location"`
	UpdatedAt       time.Time `json:"updated_at"`
}
