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

type PatchUserUC struct {
	user port.UserRepository
}

func NewPatchUserUC(user port.UserRepository) *PatchUserUC {
	return &PatchUserUC{user: user}
}

func (uc *PatchUserUC) Execute(ctx context.Context, in dto.PatchUserInput) (*dto.PatchUserOutput, error) {
	if err := uc.validateInput(&in); err != nil {
		return nil, err
	}

	user, err := uc.user.GetByID(ctx, in.ID)
	if err != nil {
		if errors.Is(err, pkgerrs.ErrObjectNotFound) {
			return nil, ucerrs.ErrUserNotFound
		}
		return nil, ucerrs.Wrap(ucerrs.ErrGetUserDB, err)
	}

	profileChanged := in.Username != nil || in.FirstName != nil || in.LastName != nil
	if profileChanged {
		username := user.Username()
		if in.Username != nil {
			username = in.Username
		}
		firstName := user.FirstName()
		if in.FirstName != nil {
			firstName = in.FirstName
		}
		lastName := user.LastName()
		if in.LastName != nil {
			lastName = in.LastName
		}

		if err := user.UpdateProfile(username, firstName, lastName); err != nil {
			return nil, ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
		}
	}

	if in.Language != nil {
		if err := user.SetLanguage(in.Language); err != nil {
			return nil, ucerrs.Wrap(ucerrs.ErrInvalidInput, err)
		}
	}

	if profileChanged || in.Language != nil {
		if err := uc.user.Update(ctx, user); err != nil {
			if errors.Is(err, pkgerrs.ErrObjectAlreadyExists) {
				return nil, ucerrs.ErrUsernameAlreadyExists
			}
			return nil, ucerrs.Wrap(ucerrs.ErrUpdateUserDB, err)
		}
	}

	return mapper.ToPatchUserOutput(user), nil
}

func (uc *PatchUserUC) validateInput(in *dto.PatchUserInput) error {
	if in.ID == uuid.Nil {
		return ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueRequiredError("id"), pkgerrs.LocationPath),
		)
	}
	return nil
}
