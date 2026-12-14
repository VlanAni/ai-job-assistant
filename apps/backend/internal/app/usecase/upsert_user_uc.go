package usecase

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

type UpsertUserUC struct {
	user port.UserRepository
}

func NewUpsertUserUC(user port.UserRepository) *UpsertUserUC {
	return &UpsertUserUC{user: user}
}

func (uc *UpsertUserUC) Execute(ctx context.Context, in dto.UpsertUserInput) (*dto.UpsertUserOutput, error) {
	if err := uc.validateInput(&in); err != nil {
		return nil, err
	}

	existing, err := uc.user.GetByTelegramID(ctx, in.TelegramID)
	if err != nil && !errors.Is(err, pkgerrs.ErrObjectNotFound) {
		return nil, ucerrs.Wrap(ucerrs.ErrGetUserDB, err)
	}

	if errors.Is(err, pkgerrs.ErrObjectNotFound) {
		return uc.create(ctx, in)
	}

	return uc.update(ctx, existing, in)
}

func (uc *UpsertUserUC) validateInput(in *dto.UpsertUserInput) error {
	if in.TelegramID <= 0 {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.NewValueInvalidError("telegram_id"),
		)
	}
	return nil
}

func (uc *UpsertUserUC) create(ctx context.Context, in dto.UpsertUserInput) (*dto.UpsertUserOutput, error) {
	user, err := model.NewUser(in.TelegramID, in.Username, in.FirstName, in.LastName, in.Language, nil)
	if err != nil {
		return nil, ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
	}

	if err := uc.user.Save(ctx, user); err != nil {
		if errors.Is(err, pkgerrs.ErrObjectAlreadyExists) {
			return nil, ucerrs.ErrUsernameAlreadyExists
		}
		return nil, ucerrs.Wrap(ucerrs.ErrUpsertUserDB, err)
	}

	return mapper.ToUpsertUserOutput(user, true), nil
}

func (uc *UpsertUserUC) update(ctx context.Context, user *model.User, in dto.UpsertUserInput) (*dto.UpsertUserOutput, error) {
	if err := user.UpdateProfile(in.Username, in.FirstName, in.LastName); err != nil {
		return nil, ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
	}
	if in.Language != nil {
		if err := user.SetLanguage(in.Language); err != nil {
			return nil, ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
		}
	}

	if err := uc.user.Update(ctx, user); err != nil {
		if errors.Is(err, pkgerrs.ErrObjectAlreadyExists) {
			return nil, ucerrs.ErrUsernameAlreadyExists
		}
		return nil, ucerrs.Wrap(ucerrs.ErrUpdateUserDB, err)
	}

	return mapper.ToUpsertUserOutput(user, false), nil
}
