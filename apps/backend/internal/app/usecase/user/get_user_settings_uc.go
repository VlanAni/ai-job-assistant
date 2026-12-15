package user

import (
	"context"
	"errors"

	"ai-job-assistant/backend/internal/app/dto"
	ucerrs "ai-job-assistant/backend/internal/app/errs"
	"ai-job-assistant/backend/internal/app/mapper"
	"ai-job-assistant/backend/internal/domain/port"
	pkgerrs "ai-job-assistant/backend/pkg/errs"

	"github.com/google/uuid"
)

type GetUserSettingsUC struct {
	settings port.UserSettingsRepository
}

func NewGetUserSettingsUC(settings port.UserSettingsRepository) *GetUserSettingsUC {
	return &GetUserSettingsUC{settings: settings}
}

func (uc *GetUserSettingsUC) Execute(
	ctx context.Context,
	in dto.GetUserSettingsInput,
) (*dto.GetUserSettingsOutput, error) {
	if err := uc.validateInput(&in); err != nil {
		return nil, err
	}

	settings, err := uc.settings.GetByUserID(ctx, in.UserID)
	if err != nil {
		if errors.Is(err, pkgerrs.ErrObjectNotFound) {
			return nil, ucerrs.ErrUserSettingsNotFound
		}
		return nil, ucerrs.Wrap(ucerrs.ErrGetUserSettingsDB, err)
	}

	return mapper.ToGetUserSettingsOutput(settings), nil
}

func (uc *GetUserSettingsUC) validateInput(in *dto.GetUserSettingsInput) error {
	if in.UserID == uuid.Nil {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueRequiredError("user_id"), pkgerrs.LocationPath),
		)
	}
	return nil
}
