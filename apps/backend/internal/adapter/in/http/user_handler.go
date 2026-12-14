package http

import (
	"log/slog"
	"net/http"

	httpdto "ai-job-assistant/backend/internal/adapter/in/http/dto"
	"ai-job-assistant/backend/internal/adapter/in/http/mapper"
	useruc "ai-job-assistant/backend/internal/app/usecase/user"
	pkgerrs "ai-job-assistant/backend/pkg/errs"

	"github.com/google/uuid"
	"github.com/labstack/echo/v4"
)

type UserHandler struct {
	log                  *slog.Logger
	upsertUserUC         *useruc.UpsertUserUC
	lookupUserUC         *useruc.LookupUserUC
	getUserUC            *useruc.GetUserUC
	patchUserUC          *useruc.PatchUserUC
	getUserCVUC          *useruc.GetUserCVUC
	upsertUserCVUC       *useruc.UpsertUserCVUC
	deleteUserCVUC       *useruc.DeleteUserCVUC
	getUserSettingsUC    *useruc.GetUserSettingsUC
	upsertUserSettingsUC *useruc.UpsertUserSettingsUC
}

func NewUserHandler(
	log *slog.Logger,
	upsertUserUC *useruc.UpsertUserUC,
	lookupUserUC *useruc.LookupUserUC,
	getUserUC *useruc.GetUserUC,
	patchUserUC *useruc.PatchUserUC,
	getUserCVUC *useruc.GetUserCVUC,
	upsertUserCVUC *useruc.UpsertUserCVUC,
	deleteUserCVUC *useruc.DeleteUserCVUC,
	getUserSettingsUC *useruc.GetUserSettingsUC,
	upsertUserSettingsUC *useruc.UpsertUserSettingsUC,
) *UserHandler {
	return &UserHandler{
		log:                  log,
		upsertUserUC:         upsertUserUC,
		lookupUserUC:         lookupUserUC,
		getUserUC:            getUserUC,
		patchUserUC:          patchUserUC,
		getUserCVUC:          getUserCVUC,
		upsertUserCVUC:       upsertUserCVUC,
		deleteUserCVUC:       deleteUserCVUC,
		getUserSettingsUC:    getUserSettingsUC,
		upsertUserSettingsUC: upsertUserSettingsUC,
	}
}

func (h *UserHandler) Upsert(c echo.Context) error {
	var req httpdto.UpsertUserRequest

	if err := c.Bind(&req); err != nil {
		return returnErr(c, h.log, "binding failed", pkgerrs.ErrInvalidJSON)
	}

	out, err := h.upsertUserUC.Execute(
		c.Request().Context(),
		mapper.MapRequestToUpsertUser(req),
	)
	if err != nil {
		return returnErr(c, h.log, "failed to upsert user", err)
	}

	status := http.StatusOK
	if out.Created {
		status = http.StatusCreated
	}

	h.log.InfoContext(
		c.Request().Context(), "user upserted",
		slog.String("id", out.User.ID.String()),
		slog.Int64("telegram_id", out.User.TelegramID),
		slog.Bool("created", out.Created),
	)

	return c.JSON(status, mapper.MapOutputToUpsertUser(out))
}

func (h *UserHandler) Lookup(c echo.Context) error {
	var req httpdto.LookupUserRequest

	if err := c.Bind(&req); err != nil {
		return returnErr(c, h.log, "binding failed", pkgerrs.ErrInvalidJSON)
	}

	out, err := h.lookupUserUC.Execute(
		c.Request().Context(),
		mapper.MapRequestToLookupUser(req),
	)
	if err != nil {
		return returnErr(c, h.log, "failed to lookup user", err)
	}

	return c.JSON(http.StatusOK, mapper.MapOutputToLookupUser(out))
}

func (h *UserHandler) Get(c echo.Context) error {
	var req httpdto.GetUserRequest

	if err := c.Bind(&req); err != nil {
		return returnErr(c, h.log, "binding failed", pkgerrs.ErrInvalidIdentifier)
	}

	if _, err := uuid.Parse(req.ID); err != nil {
		return returnErr(c, h.log, "failed to parse uuid", pkgerrs.ErrInvalidIdentifier)
	}

	out, err := h.getUserUC.Execute(
		c.Request().Context(),
		mapper.MapRequestToGetUser(req),
	)
	if err != nil {
		return returnErr(c, h.log, "failed to get user", err)
	}

	return c.JSON(http.StatusOK, mapper.MapOutputToGetUser(out))
}

func (h *UserHandler) Patch(c echo.Context) error {
	var req httpdto.PatchUserRequest

	if err := c.Bind(&req); err != nil {
		return returnErr(c, h.log, "binding failed", pkgerrs.ErrInvalidJSON)
	}

	if _, err := uuid.Parse(req.ID); err != nil {
		return returnErr(c, h.log, "failed to parse uuid", pkgerrs.ErrInvalidIdentifier)
	}

	out, err := h.patchUserUC.Execute(
		c.Request().Context(),
		mapper.MapRequestToPatchUser(req),
	)
	if err != nil {
		return returnErr(c, h.log, "failed to patch user", err)
	}

	return c.JSON(http.StatusOK, mapper.MapOutputToPatchUser(out))
}

func (h *UserHandler) GetCV(c echo.Context) error {
	var req httpdto.GetUserCVRequest

	if err := c.Bind(&req); err != nil {
		return returnErr(c, h.log, "binding failed", pkgerrs.ErrInvalidIdentifier)
	}

	if _, err := uuid.Parse(req.ID); err != nil {
		return returnErr(c, h.log, "failed to parse uuid", pkgerrs.ErrInvalidIdentifier)
	}

	out, err := h.getUserCVUC.Execute(
		c.Request().Context(),
		mapper.MapRequestToGetUserCV(req),
	)
	if err != nil {
		return returnErr(c, h.log, "failed to get user cv", err)
	}

	return c.JSON(http.StatusOK, mapper.MapOutputToGetUserCV(out))
}

func (h *UserHandler) UpsertCV(c echo.Context) error {
	var req httpdto.UpsertUserCVRequest

	if err := c.Bind(&req); err != nil {
		return returnErr(c, h.log, "binding failed", pkgerrs.ErrInvalidJSON)
	}

	if _, err := uuid.Parse(req.ID); err != nil {
		return returnErr(c, h.log, "failed to parse uuid", pkgerrs.ErrInvalidIdentifier)
	}

	out, err := h.upsertUserCVUC.Execute(
		c.Request().Context(),
		mapper.MapRequestToUpsertUserCV(req),
	)
	if err != nil {
		return returnErr(c, h.log, "failed to upsert user cv", err)
	}

	return c.JSON(http.StatusOK, mapper.MapOutputToUpsertUserCV(out))
}

func (h *UserHandler) DeleteCV(c echo.Context) error {
	var req httpdto.DeleteUserCVRequest

	if err := c.Bind(&req); err != nil {
		return returnErr(c, h.log, "binding failed", pkgerrs.ErrInvalidIdentifier)
	}

	if _, err := uuid.Parse(req.ID); err != nil {
		return returnErr(c, h.log, "failed to parse uuid", pkgerrs.ErrInvalidIdentifier)
	}

	if err := h.deleteUserCVUC.Execute(
		c.Request().Context(),
		mapper.MapRequestToDeleteUserCV(req),
	); err != nil {
		return returnErr(c, h.log, "failed to delete user cv", err)
	}

	return c.NoContent(http.StatusNoContent)
}

func (h *UserHandler) GetSettings(c echo.Context) error {
	var req httpdto.GetUserSettingsRequest

	if err := c.Bind(&req); err != nil {
		return returnErr(c, h.log, "binding failed", pkgerrs.ErrInvalidIdentifier)
	}

	if _, err := uuid.Parse(req.ID); err != nil {
		return returnErr(c, h.log, "failed to parse uuid", pkgerrs.ErrInvalidIdentifier)
	}

	out, err := h.getUserSettingsUC.Execute(
		c.Request().Context(),
		mapper.MapRequestToGetUserSettings(req),
	)
	if err != nil {
		return returnErr(c, h.log, "failed to get user settings", err)
	}

	return c.JSON(http.StatusOK, mapper.MapOutputToGetUserSettings(out))
}

func (h *UserHandler) UpsertSettings(c echo.Context) error {
	var req httpdto.UpsertUserSettingsRequest

	if err := c.Bind(&req); err != nil {
		return returnErr(c, h.log, "binding failed", pkgerrs.ErrInvalidJSON)
	}

	if _, err := uuid.Parse(req.ID); err != nil {
		return returnErr(c, h.log, "failed to parse uuid", pkgerrs.ErrInvalidIdentifier)
	}

	out, err := h.upsertUserSettingsUC.Execute(
		c.Request().Context(),
		mapper.MapRequestToUpsertUserSettings(req),
	)
	if err != nil {
		return returnErr(c, h.log, "failed to upsert user settings", err)
	}

	return c.JSON(http.StatusOK, mapper.MapOutputToUpsertUserSettings(out))
}
