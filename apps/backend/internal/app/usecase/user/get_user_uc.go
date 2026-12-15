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

type GetUserUC struct {
	user port.UserRepository
}

func NewGetUserUC(user port.UserRepository) *GetUserUC {
	return &GetUserUC{user: user}
}

func (uc *GetUserUC) Execute(ctx context.Context, in dto.GetUserInput) (*dto.GetUserOutput, error) {
	// Premier validation
	if err := uc.validateInput(&in); err != nil {
		return nil, err
	}

	// Get the user
	user, err := uc.user.GetByID(ctx, in.ID)
	if err != nil {
		if errors.Is(err, pkgerrs.ErrObjectNotFound) {
			return nil, ucerrs.ErrUserNotFound
		}
		return nil, ucerrs.Wrap(ucerrs.ErrGetUserDB, err)
	}

	// Output
	return mapper.ToGetUserOutput(user), nil
}

func (uc *GetUserUC) validateInput(in *dto.GetUserInput) error {
	if in.ID == uuid.Nil {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueRequiredError("id"), pkgerrs.LocationPath),
		)
	}
	return nil
}
