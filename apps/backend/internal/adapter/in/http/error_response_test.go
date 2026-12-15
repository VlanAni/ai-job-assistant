package http

import (
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	httpdto "ai-job-assistant/backend/internal/adapter/in/http/dto"
	useruc "ai-job-assistant/backend/internal/app/usecase/user"
	vacancyuc "ai-job-assistant/backend/internal/app/usecase/vacancy"
	"ai-job-assistant/backend/internal/domain/port/mocks"
	pkgerrs "ai-job-assistant/backend/pkg/errs"

	"github.com/google/uuid"
	"github.com/labstack/echo/v4"
	"github.com/labstack/echo/v4/middleware"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/mock"
	"github.com/stretchr/testify/require"
)

func setupErrorTestRouter() (*echo.Echo, *mocks.MockVacancyRepository, *mocks.MockUserRepository) {
	logger := slog.New(slog.NewTextHandler(io.Discard, nil))
	vacancyRepo := &mocks.MockVacancyRepository{}
	userRepo := &mocks.MockUserRepository{}
	settingsRepo := &mocks.MockUserSettingsRepository{}

	vacancyHandler := NewVacancyHandler(
		logger,
		vacancyuc.NewCreateVacancyUC(vacancyRepo),
		vacancyuc.NewInsertVacanciesUC(vacancyRepo),
		vacancyuc.NewGetVacancyUC(vacancyRepo),
		vacancyuc.NewListVacanciesUC(vacancyRepo),
	)
	userHandler := NewUserHandler(
		logger,
		useruc.NewUpsertUserUC(userRepo),
		useruc.NewLookupUserUC(userRepo),
		useruc.NewGetUserUC(userRepo),
		useruc.NewPatchUserUC(userRepo),
		useruc.NewGetUserCVUC(userRepo),
		useruc.NewUpsertUserCVUC(userRepo),
		useruc.NewDeleteUserCVUC(userRepo),
		useruc.NewGetUserSettingsUC(settingsRepo),
		useruc.NewUpsertUserSettingsUC(userRepo, settingsRepo),
	)

	return NewRouter(vacancyHandler, userHandler, logger).InitRoutes(), vacancyRepo, userRepo
}

func TestErrorResponsesFollowOpenAPIEnvelope(t *testing.T) {
	userID := uuid.New()

	tests := []struct {
		name          string
		method        string
		path          string
		body          string
		contentType   string
		setup         func(vacRepo *mocks.MockVacancyRepository, userRepo *mocks.MockUserRepository)
		wantStatus    int
		wantCode      httpdto.ErrorCode
		wantField     string
		wantLocation  string
		wantReason    string
		wantNoDetails bool
	}{
		{
			name:          "malformed json returns 400 invalid_request",
			method:        http.MethodPost,
			path:          "/api/v1/users",
			body:          `{"telegram_id":`,
			contentType:   echo.MIMEApplicationJSON,
			wantStatus:    http.StatusBadRequest,
			wantCode:      httpdto.ErrorCodeInvalidRequest,
			wantNoDetails: true,
		},
		{
			name:         "wrong json field type returns 400 invalid_request",
			method:       http.MethodPost,
			path:         "/api/v1/users",
			body:         `{"telegram_id": "abc"}`,
			contentType:  echo.MIMEApplicationJSON,
			wantStatus:   http.StatusBadRequest,
			wantCode:     httpdto.ErrorCodeInvalidRequest,
			wantField:    "telegram_id",
			wantLocation: "body",
		},
		{
			name:         "body business rule violation returns 422 validation_failed",
			method:       http.MethodPost,
			path:         "/api/v1/users",
			body:         `{"telegram_id": -1}`,
			contentType:  echo.MIMEApplicationJSON,
			wantStatus:   http.StatusUnprocessableEntity,
			wantCode:     httpdto.ErrorCodeValidationFailed,
			wantField:    "telegram_id",
			wantLocation: "body",
			wantReason:   "out_of_range",
		},
		{
			name:         "invalid vacancy enum returns 422 validation_failed",
			method:       http.MethodPost,
			path:         "/api/v1/vacancies",
			body:         `{"external_id": "1", "source": "hh", "title": "Backend Engineer", "grade": "UNKNOWN"}`,
			contentType:  echo.MIMEApplicationJSON,
			wantStatus:   http.StatusUnprocessableEntity,
			wantCode:     httpdto.ErrorCodeValidationFailed,
			wantField:    "grade",
			wantLocation: "body",
			wantReason:   "invalid_enum",
		},
		{
			name:         "invalid path uuid returns 400 invalid_request",
			method:       http.MethodGet,
			path:         "/api/v1/users/not-a-uuid",
			wantStatus:   http.StatusBadRequest,
			wantCode:     httpdto.ErrorCodeInvalidRequest,
			wantField:    "id",
			wantLocation: "path",
			wantReason:   "malformed",
		},
		{
			name:         "query parameter out of range returns 400 invalid_request",
			method:       http.MethodGet,
			path:         "/api/v1/vacancies?limit=500",
			wantStatus:   http.StatusBadRequest,
			wantCode:     httpdto.ErrorCodeInvalidRequest,
			wantField:    "limit",
			wantLocation: "query",
			wantReason:   "out_of_range",
		},
		{
			name:         "lookup with both parameters returns 400 invalid_request",
			method:       http.MethodGet,
			path:         "/api/v1/users/lookup?telegram_id=123&username=johndoe",
			wantStatus:   http.StatusBadRequest,
			wantCode:     httpdto.ErrorCodeInvalidRequest,
			wantField:    "telegram_id_or_username",
			wantLocation: "query",
		},
		{
			name:   "user not found returns 404 not_found",
			method: http.MethodGet,
			path:   "/api/v1/users/" + userID.String(),
			setup: func(_ *mocks.MockVacancyRepository, userRepo *mocks.MockUserRepository) {
				userRepo.EXPECT().GetByID(mock.Anything, userID).Return(nil, pkgerrs.ErrObjectNotFound).Once()
			},
			wantStatus:    http.StatusNotFound,
			wantCode:      httpdto.ErrorCodeNotFound,
			wantNoDetails: true,
		},
		{
			name:        "username conflict returns 409 conflict",
			method:      http.MethodPost,
			path:        "/api/v1/users",
			body:        `{"telegram_id": 42, "username": "johndoe"}`,
			contentType: echo.MIMEApplicationJSON,
			setup: func(_ *mocks.MockVacancyRepository, userRepo *mocks.MockUserRepository) {
				userRepo.EXPECT().GetByTelegramID(mock.Anything, int64(42)).Return(nil, pkgerrs.ErrObjectNotFound).Once()
				userRepo.EXPECT().Save(mock.Anything, mock.Anything).Return(pkgerrs.ErrObjectAlreadyExists).Once()
			},
			wantStatus:   http.StatusConflict,
			wantCode:     httpdto.ErrorCodeConflict,
			wantField:    "username",
			wantLocation: "body",
			wantReason:   "already_exists",
		},
		{
			name:   "vacancy conflict returns 409 conflict",
			method: http.MethodPost,
			path:   "/api/v1/vacancies",
			body: `{"external_id": "ext-1", "source": "hh", "title": "Backend Engineer", "grade": "junior", ` +
				`"employment_types": ["remote"], "description": "` + strings.Repeat("a", 320) + `", ` +
				`"url": "https://example.com/jobs/1", "published_at": "` + time.Now().UTC().Add(-time.Hour).Format(time.RFC3339) +
				`", "parsed_at": "` + time.Now().UTC().Format(time.RFC3339) + `"}`,
			contentType: echo.MIMEApplicationJSON,
			setup: func(vacRepo *mocks.MockVacancyRepository, _ *mocks.MockUserRepository) {
				vacRepo.EXPECT().Create(mock.Anything, mock.Anything).Return(pkgerrs.ErrObjectAlreadyExists).Once()
			},
			wantStatus:   http.StatusConflict,
			wantCode:     httpdto.ErrorCodeConflict,
			wantField:    "external_id",
			wantLocation: "body",
			wantReason:   "already_exists",
		},
		{
			name:          "unsupported content type returns 415 unsupported_media_type",
			method:        http.MethodPost,
			path:          "/api/v1/users",
			body:          `telegram_id=42`,
			contentType:   "text/plain",
			wantStatus:    http.StatusUnsupportedMediaType,
			wantCode:      httpdto.ErrorCodeUnsupportedMediaType,
			wantNoDetails: true,
		},
		{
			name:          "unknown route returns 404 not_found",
			method:        http.MethodGet,
			path:          "/api/v1/does-not-exist",
			wantStatus:    http.StatusNotFound,
			wantCode:      httpdto.ErrorCodeNotFound,
			wantNoDetails: true,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			router, vacRepo, userRepo := setupErrorTestRouter()
			if tt.setup != nil {
				tt.setup(vacRepo, userRepo)
			}

			req := httptest.NewRequest(tt.method, tt.path, strings.NewReader(tt.body))
			if tt.contentType != "" {
				req.Header.Set(echo.HeaderContentType, tt.contentType)
			}
			rec := httptest.NewRecorder()

			router.ServeHTTP(rec, req)

			assert.Equal(t, tt.wantStatus, rec.Code)
			assert.Equal(t, echo.MIMEApplicationJSON, rec.Header().Get(echo.HeaderContentType))

			requestID := rec.Header().Get(echo.HeaderXRequestID)
			require.NotEmpty(t, requestID)

			var resp httpdto.ErrorResponse
			require.NoError(t, json.Unmarshal(rec.Body.Bytes(), &resp))
			assert.Equal(t, tt.wantCode, resp.Error.Code)
			assert.NotEmpty(t, resp.Error.Message)
			assert.Equal(t, requestID, resp.Error.RequestID)

			if tt.wantNoDetails {
				assert.Empty(t, resp.Error.Details)
			} else {
				require.Len(t, resp.Error.Details, 1)
				detail := resp.Error.Details[0]
				assert.Equal(t, tt.wantField, detail.Field)
				assert.Equal(t, tt.wantLocation, detail.Location)
				if tt.wantReason != "" {
					assert.Equal(t, tt.wantReason, detail.Reason)
				}
				assert.NotEmpty(t, detail.Message)
			}
		})
	}
}

func TestRecoveredPanicReturnsOpenAPIInternalError(t *testing.T) {
	logger := slog.New(slog.NewTextHandler(io.Discard, nil))
	router := echo.New()
	router.HTTPErrorHandler = HTTPErrorHandler(logger)
	router.Use(middleware.Recover())
	router.GET("/panic", func(c echo.Context) error {
		panic("boom")
	})

	rec := httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodGet, "/panic", nil)
	router.ServeHTTP(rec, req)

	assert.Equal(t, http.StatusInternalServerError, rec.Code)
	assert.NotEmpty(t, rec.Header().Get(echo.HeaderXRequestID))

	var resp httpdto.ErrorResponse
	require.NoError(t, json.Unmarshal(rec.Body.Bytes(), &resp))
	assert.Equal(t, httpdto.ErrorCodeInternalError, resp.Error.Code)
	assert.NotEqual(t, "boom", resp.Error.Message)
	assert.Equal(t, rec.Header().Get(echo.HeaderXRequestID), resp.Error.RequestID)
}

func TestInternalErrorDoesNotLeakDetailsAndPropagatesRequestID(t *testing.T) {
	router, _, userRepo := setupErrorTestRouter()
	secret := errors.New("secret postgres password leaked")
	userRepo.EXPECT().GetByTelegramID(mock.Anything, int64(42)).Return(nil, secret).Once()

	req := httptest.NewRequest(http.MethodPost, "/api/v1/users", strings.NewReader(`{"telegram_id": 42}`))
	req.Header.Set(echo.HeaderContentType, echo.MIMEApplicationJSON)
	req.Header.Set(echo.HeaderXRequestID, "req_custom123")
	rec := httptest.NewRecorder()

	router.ServeHTTP(rec, req)

	assert.Equal(t, http.StatusInternalServerError, rec.Code)
	assert.Equal(t, "req_custom123", rec.Header().Get(echo.HeaderXRequestID))
	assert.NotContains(t, rec.Body.String(), "secret")

	var resp httpdto.ErrorResponse
	require.NoError(t, json.Unmarshal(rec.Body.Bytes(), &resp))
	assert.Equal(t, httpdto.ErrorCodeInternalError, resp.Error.Code)
	assert.Equal(t, "req_custom123", resp.Error.RequestID)
	assert.Empty(t, resp.Error.Details)
}
