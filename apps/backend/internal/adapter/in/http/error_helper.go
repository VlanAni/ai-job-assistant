package http

import (
	"log/slog"
	"net/http"

	"ai-job-assistant/backend/internal/adapter/in/http/mapper"

	"github.com/labstack/echo/v4"
)

func returnErr(c echo.Context, log *slog.Logger, msg string, err error) error {
	if err == nil {
		return c.NoContent(http.StatusBadRequest)
	}

	outErr := mapper.HttpError(err)

	log.ErrorContext(c.Request().Context(), msg,
		slog.Int("code", outErr.Code),
		slog.String("public_msg", outErr.Message),
		slog.Any("cause", outErr.Reason),
	)

	return c.JSON(outErr.Code, mapper.MapErrorToResponse(outErr.Message))
}
