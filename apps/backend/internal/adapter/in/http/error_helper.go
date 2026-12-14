package http

import (
	"fmt"
	"log/slog"
	"net/http"
	"strconv"

	httpdto "ai-job-assistant/backend/internal/adapter/in/http/dto"
	"ai-job-assistant/backend/internal/adapter/in/http/mapper"
	pkgerrs "ai-job-assistant/backend/pkg/errs"

	"github.com/google/uuid"
	"github.com/labstack/echo/v4"
)

func returnErr(c echo.Context, log *slog.Logger, msg string, err error) error {
	outErr := mapper.HttpError(err)
	if outErr == nil {
		outErr = mapper.HttpError(pkgerrs.ErrInvalidJSON)
	}

	requestID := ensureRequestID(c)
	ctx := c.Request().Context()

	log.Log(ctx, outErr.Level, msg,
		slog.Int("status", outErr.Status),
		slog.String("error_code", outErr.Code),
		slog.String("request_id", requestID),
		slog.Any("cause", outErr.Reason),
	)

	c.Response().Header().Set(echo.HeaderXRequestID, requestID)

	switch outErr.Status {
	case http.StatusUnauthorized:
		challenge := `Bearer realm="kiko", error="invalid_token"`
		if outErr.Code == string(httpdto.ErrorCodeTokenExpired) {
			challenge = `Bearer realm="kiko", error="expired_token"`
		}
		c.Response().Header().Set(echo.HeaderWWWAuthenticate, challenge)
	case http.StatusTooManyRequests:
		if outErr.RetryAfter > 0 {
			c.Response().Header().Set(echo.HeaderRetryAfter, strconv.Itoa(outErr.RetryAfter))
		}
	}

	return c.JSON(outErr.Status, mapper.MapErrorToResponse(outErr, requestID))
}

func HTTPErrorHandler(log *slog.Logger) echo.HTTPErrorHandler {
	return func(err error, c echo.Context) {
		if c.Response().Committed {
			return
		}
		if writeErr := returnErr(c, log, "request failed", err); writeErr != nil {
			log.ErrorContext(c.Request().Context(), "failed to write error response",
				slog.Any("cause", writeErr),
				slog.Any("original_error", err),
			)
		}
	}
}

func ensureRequestID(c echo.Context) string {
	resHeader := c.Response().Header()
	if id := resHeader.Get(echo.HeaderXRequestID); id != "" {
		return id
	}
	if id := c.Request().Header.Get(echo.HeaderXRequestID); id != "" {
		return id
	}
	id := fmt.Sprintf("req_%s", uuid.NewString())
	resHeader.Set(echo.HeaderXRequestID, id)
	return id
}
