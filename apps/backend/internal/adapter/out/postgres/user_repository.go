package postgres

import (
	"context"
	"errors"
	"strconv"

	"ai-job-assistant/backend/internal/adapter/out/postgres/mapper"
	"ai-job-assistant/backend/internal/domain/model"
	pkgerrs "ai-job-assistant/backend/pkg/errs"
	pkgpostgres "ai-job-assistant/backend/pkg/postgres"

	trmpgx "github.com/avito-tech/go-transaction-manager/drivers/pgxv5/v2"
	trm "github.com/avito-tech/go-transaction-manager/trm/v2"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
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

func (r *UserRepository) Update(ctx context.Context, user *model.User) error {
	return r.q.UpdateUser(ctx, r.db(ctx), mapper.ToSQLCUpdateUser(user))
}

func (r *UserRepository) GetByID(ctx context.Context, id uuid.UUID) (*model.User, error) {
	row, err := r.q.GetUserByID(ctx, r.db(ctx), id)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, pkgerrs.NewObjectNotFoundError("user", id.String())
		}
		return nil, err
	}
	return mapper.ToDomainUserByIDRow(row), nil
}

func (r *UserRepository) GetByTelegramID(ctx context.Context, telegramID int64) (*model.User, error) {
	row, err := r.q.GetUserByTelegramID(ctx, r.db(ctx), telegramID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, pkgerrs.NewObjectNotFoundError("user", strconv.FormatInt(telegramID, 10))
		}
		return nil, err
	}
	return mapper.ToDomainUserByTelegramIDRow(row), nil
}

func (r *UserRepository) GetByUsername(ctx context.Context, username string) (*model.User, error) {
	row, err := r.q.GetUserByUsername(ctx, r.db(ctx), username)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, pkgerrs.NewObjectNotFoundError("user", username)
		}
		return nil, err
	}
	return mapper.ToDomainUserByUsernameRow(row), nil
}

func (r *UserRepository) GetCV(ctx context.Context, userID uuid.UUID) (*model.CV, error) {
	row, err := r.q.GetCVByUserID(ctx, r.db(ctx), userID)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, pkgerrs.NewObjectNotFoundError("cv", userID.String())
		}
		return nil, err
	}
	return mapper.ToDomainCV(row), nil
}
