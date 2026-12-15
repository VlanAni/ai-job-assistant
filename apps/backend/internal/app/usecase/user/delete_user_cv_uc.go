package user

import (
	"context"
	"errors"

	"ai-job-assistant/backend/internal/app/dto"
	ucerrs "ai-job-assistant/backend/internal/app/errs"
	"ai-job-assistant/backend/internal/domain/port"
	pkgerrs "ai-job-assistant/backend/pkg/errs"

	"github.com/google/uuid"
)

type DeleteUserCVUC struct {
	user port.UserRepository
}

func NewDeleteUserCVUC(user port.UserRepository) *DeleteUserCVUC {
	return &DeleteUserCVUC{user: user}
}

func (uc *DeleteUserCVUC) Execute(ctx context.Context, in dto.DeleteUserCVInput) error {
	if err := uc.validateInput(&in); err != nil {
		return err
	}

	user, err := uc.user.GetByID(ctx, in.UserID)
	if err != nil {
		if errors.Is(err, pkgerrs.ErrObjectNotFound) {
			return ucerrs.ErrUserNotFound
		}
		return ucerrs.Wrap(ucerrs.ErrGetUserDB, err)
	}

	if err := user.RemoveCV(); err != nil {
		if errors.Is(err, pkgerrs.ErrObjectNotFound) {
			return ucerrs.ErrCVNotFound
		}
		return ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
	}

	if err := uc.user.Save(ctx, user); err != nil {
		return ucerrs.Wrap(ucerrs.ErrDeleteCVDB, err)
	}

	return nil
}

func (uc *DeleteUserCVUC) validateInput(in *dto.DeleteUserCVInput) error {
	if in.UserID == uuid.Nil {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueRequiredError("user_id"), pkgerrs.LocationPath),
		)
	}
	return nil
}
