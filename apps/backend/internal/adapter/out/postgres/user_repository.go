package postgres

import (
	"context"

	"ai-job-assistant/backend/internal/adapter/out/postgres/mapper"
	"ai-job-assistant/backend/internal/domain/model"
	pkgpostgres "ai-job-assistant/backend/pkg/postgres"

	trmpgx "github.com/avito-tech/go-transaction-manager/drivers/pgxv5/v2"
	trm "github.com/avito-tech/go-transaction-manager/trm/v2"
)

type UserRepository struct {
	BaseRepository
}

func NewUserRepository(
	pgClient *pkgpostgres.Client,
	txManager trm.Manager,
	getter *trmpgx.CtxGetter,
) *UserRepository {
	return &UserRepository{
		BaseRepository: NewBaseRepository(pgClient, txManager, getter),
	}
}

func (r *UserRepository) Save(ctx context.Context, user *model.User) error {
	return r.txManager.Do(ctx, func(ctx context.Context) error {
		if _, err := r.q.UpsertUser(ctx, r.db(ctx), mapper.ToSQLCUpsertUser(user)); err != nil {
			return err
		}

		if cv := user.CV(); cv != nil {
			return r.q.UpsertCV(ctx, r.db(ctx), mapper.ToSQLCUpsertCV(cv))
		}

		return r.q.DeleteCVByUserID(ctx, r.db(ctx), user.ID())
	})
}
