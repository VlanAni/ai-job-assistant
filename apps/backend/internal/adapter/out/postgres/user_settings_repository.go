package postgres

import (
	"context"
	"errors"

	"ai-job-assistant/backend/internal/adapter/out/postgres/mapper"
	"ai-job-assistant/backend/internal/domain/model"
	pkgerrs "ai-job-assistant/backend/pkg/errs"
	pkgpostgres "ai-job-assistant/backend/pkg/postgres"

	trmpgx "github.com/avito-tech/go-transaction-manager/drivers/pgxv5/v2"
	trm "github.com/avito-tech/go-transaction-manager/trm/v2"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
)

type UserSettingsRepository struct {
	BaseRepository
}

func NewUserSettingsRepository(
	pgClient *pkgpostgres.Client,
	txManager trm.Manager,
	getter *trmpgx.CtxGetter,
) *UserSettingsRepository {
	return &UserSettingsRepository{
		BaseRepository: NewBaseRepository(pgClient, txManager, getter),
	}
}

func (r *UserSettingsRepository) Save(ctx context.Context, settings *model.UserSettings) (*model.UserSettings, error) {
	params, err := mapper.ToSQLCUpsertUserSettings(settings)
	if err != nil {
		return nil, err
	}

	row, err := r.q.UpsertUserSettings(ctx, r.db(ctx), params)
	if err != nil {
		return nil, err
	}

	return mapper.ToDomainUserSettings(row)
}

func (r *UserSettingsRepository) GetByUserID(ctx context.Context, userID uuid.UUID) (*model.UserSettings, error) {
	row, err := r.q.GetUserSettingsByUserID(ctx, r.db(ctx), userID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, pkgerrs.NewObjectNotFoundError("user_settings", userID.String())
		}
		return nil, err
	}
	return mapper.ToDomainUserSettings(row)
}
