package port

import (
	"context"

	"ai-job-assistant/backend/internal/domain/model"

	"github.com/google/uuid"
)

type UserSettingsRepository interface {
	Save(ctx context.Context, settings *model.UserSettings) (*model.UserSettings, error)
	GetByUserID(ctx context.Context, userID uuid.UUID) (*model.UserSettings, error)
}
