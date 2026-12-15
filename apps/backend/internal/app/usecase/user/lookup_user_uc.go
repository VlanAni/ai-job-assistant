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
)

type LookupUserUC struct {
	user port.UserRepository
}

func NewLookupUserUC(user port.UserRepository) *LookupUserUC {
	return &LookupUserUC{user: user}
}

func (uc *LookupUserUC) Execute(ctx context.Context, in dto.LookupUserInput) (*dto.LookupUserOutput, error) {
	if err := uc.validateInput(&in); err != nil {
		return nil, err
	}

	var (
		user *model.User
		err  error
	)

	if in.TelegramID != nil {
		user, err = uc.user.GetByTelegramID(ctx, *in.TelegramID)
	} else {
		user, err = uc.user.GetByUsername(ctx, *in.Username)
	}

	if err != nil {
		if errors.Is(err, pkgerrs.ErrObjectNotFound) {
			return nil, ucerrs.ErrUserNotFound
		}
		return nil, ucerrs.Wrap(ucerrs.ErrGetUserDB, err)
	}

	return mapper.ToLookupUserOutput(user), nil
}

func (uc *LookupUserUC) validateInput(in *dto.LookupUserInput) error {
	hasTelegramID := in.TelegramID != nil
	hasUsername := in.Username != nil

	if hasTelegramID == hasUsername {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueInvalidError("telegram_id_or_username"), pkgerrs.LocationQuery),
		)
	}

	if hasTelegramID && *in.TelegramID <= 0 {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueInvalidError("telegram_id"), pkgerrs.LocationQuery),
		)
	}

	if hasUsername && *in.Username == "" {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueInvalidError("username"), pkgerrs.LocationQuery),
		)
	}

	return nil
}
