package port

import (
	"context"

	"ai-job-assistant/backend/internal/domain/model"

	"github.com/google/uuid"
)

type UserRepository interface {
	Save(ctx context.Context, user *model.User) error
	Update(ctx context.Context, user *model.User) error
	GetByID(ctx context.Context, id uuid.UUID) (*model.User, error)
	GetByTelegramID(ctx context.Context, telegramID int64) (*model.User, error)
	GetByUsername(ctx context.Context, username string) (*model.User, error)
	GetCV(ctx context.Context, userID uuid.UUID) (*model.CV, error)
}
