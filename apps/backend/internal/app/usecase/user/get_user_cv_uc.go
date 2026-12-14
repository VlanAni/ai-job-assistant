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

type GetUserCVUC struct {
	user port.UserRepository
}

func NewGetUserCVUC(user port.UserRepository) *GetUserCVUC {
	return &GetUserCVUC{user: user}
}

func (uc *GetUserCVUC) Execute(ctx context.Context, in dto.GetUserCVInput) (*dto.GetUserCVOutput, error) {
	if err := uc.validateInput(&in); err != nil {
		return nil, err
	}

	cv, err := uc.user.GetCV(ctx, in.UserID)
	if err != nil {
		if errors.Is(err, pkgerrs.ErrObjectNotFound) {
			return nil, ucerrs.ErrCVNotFound
		}
		return nil, ucerrs.Wrap(ucerrs.ErrGetCVDB, err)
	}

	return mapper.ToGetUserCVOutput(cv), nil
}

func (uc *GetUserCVUC) validateInput(in *dto.GetUserCVInput) error {
	if in.UserID == uuid.Nil {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueRequiredError("user_id"), pkgerrs.LocationPath),
		)
	}
	return nil
}
