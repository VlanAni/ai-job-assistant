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

type UpsertUserCVUC struct {
	user port.UserRepository
}

func NewUpsertUserCVUC(user port.UserRepository) *UpsertUserCVUC {
	return &UpsertUserCVUC{user: user}
}

func (uc *UpsertUserCVUC) Execute(ctx context.Context, in dto.UpsertUserCVInput) (*dto.UpsertUserCVOutput, error) {
	if err := uc.validateInput(&in); err != nil {
		return nil, err
	}

	user, err := uc.user.GetByID(ctx, in.UserID)
	if err != nil {
		if errors.Is(err, pkgerrs.ErrObjectNotFound) {
			return nil, ucerrs.ErrUserNotFound
		}
		return nil, ucerrs.Wrap(ucerrs.ErrGetUserDB, err)
	}

	if user.HasCV() {
		if err := user.UpdateCV(in.FileID, in.Path); err != nil {
			return nil, ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
		}
	} else {
		cv, err := model.NewCV(user.ID(), in.FileID, in.Path)
		if err != nil {
			return nil, ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
		}
		if err := user.AttachCV(cv); err != nil {
			return nil, ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
		}
	}

	if err := uc.user.Save(ctx, user); err != nil {
		return nil, ucerrs.Wrap(ucerrs.ErrUpsertCVDB, err)
	}

	return mapper.ToUpsertUserCVOutput(user.CV()), nil
}

func (uc *UpsertUserCVUC) validateInput(in *dto.UpsertUserCVInput) error {
	if in.UserID == uuid.Nil {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueRequiredError("user_id"), pkgerrs.LocationPath),
		)
	}
	if in.FileID == "" {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.NewValueRequiredError("file_id"),
		)
	}
	if in.Path == "" {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.NewValueRequiredError("path"),
		)
	}
	return nil
}
