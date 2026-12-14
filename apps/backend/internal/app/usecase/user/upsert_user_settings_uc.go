package user

import (
	"context"
	"errors"

	"ai-job-assistant/backend/internal/app/dto"
	ucerrs "ai-job-assistant/backend/internal/app/errs"
	"ai-job-assistant/backend/internal/app/mapper"
	"ai-job-assistant/backend/internal/domain/model"
	"ai-job-assistant/backend/internal/domain/port"
	pkgerrs "ai-job-assistant/backend/pkg/errs"

	"github.com/google/uuid"
)

type UpsertUserSettingsUC struct {
	user     port.UserRepository
	settings port.UserSettingsRepository
}

func NewUpsertUserSettingsUC(
	user port.UserRepository,
	settings port.UserSettingsRepository,
) *UpsertUserSettingsUC {
	return &UpsertUserSettingsUC{
		user:     user,
		settings: settings,
	}
}

func (uc *UpsertUserSettingsUC) Execute(
	ctx context.Context,
	in dto.UpsertUserSettingsInput,
) (*dto.UpsertUserSettingsOutput, error) {
	settings, err := uc.buildSettings(&in)
	if err != nil {
		return nil, err
	}

	if _, err := uc.user.GetByID(ctx, in.UserID); err != nil {
		if errors.Is(err, pkgerrs.ErrObjectNotFound) {
			return nil, ucerrs.ErrUserNotFound
		}
		return nil, ucerrs.Wrap(ucerrs.ErrGetUserDB, err)
	}

	saved, err := uc.settings.Save(ctx, settings)
	if err != nil {
		return nil, ucerrs.Wrap(ucerrs.ErrUpsertUserSettingsDB, err)
	}

	return mapper.ToUpsertUserSettingsOutput(saved), nil
}

func (uc *UpsertUserSettingsUC) buildSettings(in *dto.UpsertUserSettingsInput) (*model.UserSettings, error) {
	if in.UserID == uuid.Nil {
		return nil, ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueRequiredError("user_id"), pkgerrs.LocationPath),
		)
	}

	var grade *model.Grade
	if in.Grade != nil {
		g, err := model.NewGrade(*in.Grade)
		if err != nil {
			return nil, ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
		}
		grade = &g
	}

	var employmentTypes []model.EmploymentType
	if in.EmploymentTypes != nil {
		employmentTypes = make([]model.EmploymentType, len(in.EmploymentTypes))
		for i, raw := range in.EmploymentTypes {
			et, err := model.NewEmploymentType(raw)
			if err != nil {
				return nil, ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
			}
			employmentTypes[i] = et
		}
	}

	settings, err := model.NewUserSettings(
		in.UserID,
		in.Skills,
		grade,
		employmentTypes,
		in.Location,
	)
	if err != nil {
		return nil, ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
	}

	return settings, nil
}
