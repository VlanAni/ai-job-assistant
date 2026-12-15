package mapper

import (
	"encoding/json"
	"errors"
	"net/http"
	"reflect"
	"testing"

	httpdto "ai-job-assistant/backend/internal/adapter/in/http/dto"
	ucerrs "ai-job-assistant/backend/internal/app/errs"
	pkgerrs "ai-job-assistant/backend/pkg/errs"

	"github.com/brianvoe/gofakeit/v7"
	"github.com/labstack/echo/v4"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

func TestHttpError(t *testing.T) {
	dbCause := errors.New("connection refused")
	secretErr := errors.New("pq: relation \"users\" does not exist")

	tests := []struct {
		name        string
		err         error
		wantStatus  int
		wantCode    httpdto.ErrorCode
		wantMessage string
		wantDetails []pkgerrs.FieldError
	}{
		{
			name:        "invalid json returns 400 invalid_request",
			err:         pkgerrs.ErrInvalidJSON,
			wantStatus:  http.StatusBadRequest,
			wantCode:    httpdto.ErrorCodeInvalidRequest,
			wantMessage: "The request body is not valid JSON.",
		},
		{
			name:        "json syntax error from echo bind returns 400 invalid_request",
			err:         echo.NewHTTPError(http.StatusBadRequest, "syntax error").SetInternal(&json.SyntaxError{}),
			wantStatus:  http.StatusBadRequest,
			wantCode:    httpdto.ErrorCodeInvalidRequest,
			wantMessage: "The request body is not valid JSON.",
		},
		{
			name:        "json type mismatch returns 400 invalid_request with field detail",
			err:         echo.NewHTTPError(http.StatusBadRequest, "type error").SetInternal(&json.UnmarshalTypeError{Field: "telegram_id", Type: reflect.TypeOf(int64(0))}),
			wantStatus:  http.StatusBadRequest,
			wantCode:    httpdto.ErrorCodeInvalidRequest,
			wantMessage: "One or more parameters are invalid.",
			wantDetails: []pkgerrs.FieldError{{
				Location: pkgerrs.LocationBody,
				Field:    "telegram_id",
				Reason:   pkgerrs.ReasonInvalidValue,
				Message:  "telegram_id must be of type int64",
			}},
		},
		{
			name:        "invalid identifier returns 400 invalid_request with path detail",
			err:         pkgerrs.ErrInvalidIdentifier,
			wantStatus:  http.StatusBadRequest,
			wantCode:    httpdto.ErrorCodeInvalidRequest,
			wantMessage: "One or more parameters are invalid.",
			wantDetails: []pkgerrs.FieldError{{
				Location: pkgerrs.LocationPath,
				Field:    "id",
				Reason:   pkgerrs.ReasonMalformed,
				Message:  "id must be a valid UUID",
			}},
		},
		{
			name:        "body required field returns 422 validation_failed",
			err:         ucerrs.Wrap(ucerrs.ErrInvalidInput, pkgerrs.NewValueRequiredError("title")),
			wantStatus:  http.StatusUnprocessableEntity,
			wantCode:    httpdto.ErrorCodeValidationFailed,
			wantMessage: "The request failed validation.",
			wantDetails: []pkgerrs.FieldError{{
				Location: pkgerrs.LocationBody,
				Field:    "title",
				Reason:   pkgerrs.ReasonRequired,
				Message:  "title is required",
			}},
		},
		{
			name:        "body invalid enum returns 422 validation_failed",
			err:         ucerrs.Wrap(ucerrs.ErrInvalidInput, pkgerrs.NewValueInvalidError("grade")),
			wantStatus:  http.StatusUnprocessableEntity,
			wantCode:    httpdto.ErrorCodeValidationFailed,
			wantMessage: "The request failed validation.",
			wantDetails: []pkgerrs.FieldError{{
				Location: pkgerrs.LocationBody,
				Field:    "grade",
				Reason:   pkgerrs.ReasonInvalidEnum,
				Message:  "grade is invalid",
			}},
		},
		{
			name:        "query parameter error returns 400 invalid_request",
			err:         ucerrs.Wrap(ucerrs.ErrInvalidInput, pkgerrs.WithLocation(pkgerrs.NewValueInvalidError("limit"), pkgerrs.LocationQuery)),
			wantStatus:  http.StatusBadRequest,
			wantCode:    httpdto.ErrorCodeInvalidRequest,
			wantMessage: "One or more parameters are invalid.",
			wantDetails: []pkgerrs.FieldError{{
				Location: pkgerrs.LocationQuery,
				Field:    "limit",
				Reason:   pkgerrs.ReasonOutOfRange,
				Message:  "limit must be between 1 and 100",
			}},
		},
		{
			name:        "path parameter validation error returns 400 invalid_request",
			err:         ucerrs.Wrap(ucerrs.ErrInvalidInput, pkgerrs.WithLocation(pkgerrs.NewValueRequiredError("id"), pkgerrs.LocationPath)),
			wantStatus:  http.StatusBadRequest,
			wantCode:    httpdto.ErrorCodeInvalidRequest,
			wantMessage: "One or more parameters are invalid.",
			wantDetails: []pkgerrs.FieldError{{
				Location: pkgerrs.LocationPath,
				Field:    "id",
				Reason:   pkgerrs.ReasonRequired,
				Message:  "id is required",
			}},
		},
		{
			name:        "vacancy not found returns 404 not_found",
			err:         ucerrs.ErrVacancyNotFound,
			wantStatus:  http.StatusNotFound,
			wantCode:    httpdto.ErrorCodeNotFound,
			wantMessage: "Vacancy not found.",
		},
		{
			name:        "user not found returns 404 not_found",
			err:         ucerrs.ErrUserNotFound,
			wantStatus:  http.StatusNotFound,
			wantCode:    httpdto.ErrorCodeNotFound,
			wantMessage: "User not found.",
		},
		{
			name:        "cv not found returns 404 not_found",
			err:         ucerrs.ErrCVNotFound,
			wantStatus:  http.StatusNotFound,
			wantCode:    httpdto.ErrorCodeNotFound,
			wantMessage: "The user has not uploaded a CV yet.",
		},
		{
			name:        "object not found returns 404 not_found",
			err:         pkgerrs.NewObjectNotFoundError("vacancy", "id-123"),
			wantStatus:  http.StatusNotFound,
			wantCode:    httpdto.ErrorCodeNotFound,
			wantMessage: "The requested resource does not exist.",
		},
		{
			name:        "username conflict returns 409 conflict",
			err:         ucerrs.ErrUsernameAlreadyExists,
			wantStatus:  http.StatusConflict,
			wantCode:    httpdto.ErrorCodeConflict,
			wantMessage: "This username is already taken.",
			wantDetails: []pkgerrs.FieldError{{
				Location: pkgerrs.LocationBody,
				Field:    "username",
				Reason:   pkgerrs.ReasonAlreadyExists,
				Message:  "username is already taken",
			}},
		},
		{
			name:        "vacancy conflict returns 409 conflict",
			err:         ucerrs.ErrVacancyAlreadyExists,
			wantStatus:  http.StatusConflict,
			wantCode:    httpdto.ErrorCodeConflict,
			wantMessage: "A vacancy with this source and external_id already exists.",
			wantDetails: []pkgerrs.FieldError{{
				Location: pkgerrs.LocationBody,
				Field:    "external_id",
				Reason:   pkgerrs.ReasonAlreadyExists,
				Message:  "vacancy with this source and external_id already exists",
			}},
		},
		{
			name:        "unauthenticated error returns 401 unauthenticated",
			err:         pkgerrs.NewNotAuthenticatedErrorWithReason(errors.New("bad token")),
			wantStatus:  http.StatusUnauthorized,
			wantCode:    httpdto.ErrorCodeUnauthenticated,
			wantMessage: "Authentication is required to access this resource.",
		},
		{
			name:        "token expired returns 401 token_expired",
			err:         pkgerrs.ErrTokenExpired,
			wantStatus:  http.StatusUnauthorized,
			wantCode:    httpdto.ErrorCodeTokenExpired,
			wantMessage: "The access token has expired. Log in again via POST /auth/telegram.",
		},
		{
			name:        "permission denied returns 403 permission_denied",
			err:         pkgerrs.ErrPermissionDenied,
			wantStatus:  http.StatusForbidden,
			wantCode:    httpdto.ErrorCodePermissionDenied,
			wantMessage: "The authenticated user cannot access another user's data.",
		},
		{
			name:        "unsupported media type returns 415 unsupported_media_type",
			err:         echo.ErrUnsupportedMediaType,
			wantStatus:  http.StatusUnsupportedMediaType,
			wantCode:    httpdto.ErrorCodeUnsupportedMediaType,
			wantMessage: "The request content type is not supported.",
		},
		{
			name:        "payload too large returns 413 payload_too_large",
			err:         echo.NewHTTPError(http.StatusRequestEntityTooLarge),
			wantStatus:  http.StatusRequestEntityTooLarge,
			wantCode:    httpdto.ErrorCodePayloadTooLarge,
			wantMessage: "The uploaded file is too large.",
		},
		{
			name:        "rate limited returns 429 rate_limited",
			err:         echo.ErrTooManyRequests,
			wantStatus:  http.StatusTooManyRequests,
			wantCode:    httpdto.ErrorCodeRateLimited,
			wantMessage: "Too many requests. Please retry later.",
		},
		{
			name:        "echo route not found returns 404 not_found",
			err:         echo.ErrNotFound,
			wantStatus:  http.StatusNotFound,
			wantCode:    httpdto.ErrorCodeNotFound,
			wantMessage: "The requested resource does not exist.",
		},
		{
			name:        "wrapped db error returns 500 internal_error without leaking cause",
			err:         ucerrs.Wrap(ucerrs.ErrGetUserDB, dbCause),
			wantStatus:  http.StatusInternalServerError,
			wantCode:    httpdto.ErrorCodeInternalError,
			wantMessage: "An unexpected error occurred. Please retry later.",
		},
		{
			name:        "unknown internal error returns 500 internal_error",
			err:         secretErr,
			wantStatus:  http.StatusInternalServerError,
			wantCode:    httpdto.ErrorCodeInternalError,
			wantMessage: "An unexpected error occurred. Please retry later.",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			out := HttpError(tt.err)

			require.NotNil(t, out)
			assert.Equal(t, tt.wantStatus, out.Status)
			assert.Equal(t, string(tt.wantCode), out.Code)
			assert.Equal(t, tt.wantMessage, out.Message)
			assert.Equal(t, tt.wantDetails, out.Details)
			assert.NotContains(t, out.Message, secretErr.Error())
		})
	}

	assert.Nil(t, HttpError(nil))
}

func TestMapErrorToResponse(t *testing.T) {
	out := HttpError(ucerrs.Wrap(ucerrs.ErrInvalidInput, pkgerrs.NewValueInvalidError("grade")))
	res := MapErrorToResponse(out, "req_7f3a9c1e2b")

	assert.Equal(t, httpdto.ErrorResponse{
		Error: httpdto.ErrorBody{
			Code:      httpdto.ErrorCodeValidationFailed,
			Message:   "The request failed validation.",
			RequestID: "req_7f3a9c1e2b",
			Details: []httpdto.ErrorDetail{{
				Location: "body",
				Field:    "grade",
				Reason:   "invalid_enum",
				Message:  "grade is invalid",
			}},
		},
	}, res)

	raw, err := json.Marshal(res)
	require.NoError(t, err)

	var decoded map[string]any
	require.NoError(t, json.Unmarshal(raw, &decoded))

	errObj, ok := decoded["error"].(map[string]any)
	require.True(t, ok)
	assert.Equal(t, "validation_failed", errObj["code"])
	assert.Equal(t, "req_7f3a9c1e2b", errObj["request_id"])
	assert.NotContains(t, errObj, "requestId")

	internalRes := MapErrorToResponse(HttpError(errors.New(gofakeit.ProductDescription())), "req_123")
	rawInternal, err := json.Marshal(internalRes)
	require.NoError(t, err)
	assert.NotContains(t, string(rawInternal), "details")
}
