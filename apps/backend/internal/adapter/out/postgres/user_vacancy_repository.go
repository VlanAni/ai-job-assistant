package postgres

import (
	"context"
	"errors"

	"ai-job-assistant/backend/internal/adapter/out/postgres/mapper"
	"ai-job-assistant/backend/internal/adapter/out/postgres/sqlc"
	"ai-job-assistant/backend/internal/domain/model"
	"ai-job-assistant/backend/internal/domain/port"
	pkgerrs "ai-job-assistant/backend/pkg/errs"
	pkgpostgres "ai-job-assistant/backend/pkg/postgres"

	trmpgx "github.com/avito-tech/go-transaction-manager/drivers/pgxv5/v2"
	trm "github.com/avito-tech/go-transaction-manager/trm/v2"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"
)

const (
	defaultRecommendationsLimit int32 = 20
	defaultPendingTasksLimit    int32 = 100
)

type UserVacancyRepository struct {
	BaseRepository
}

func NewUserVacancyRepository(
	pgClient *pkgpostgres.Client,
	txManager trm.Manager,
	getter *trmpgx.CtxGetter,
) *UserVacancyRepository {
	return &UserVacancyRepository{
		BaseRepository: NewBaseRepository(pgClient, txManager, getter),
	}
}

func (r *UserVacancyRepository) SaveMatchResults(ctx context.Context, results []*model.UserVacancy) (int, error) {
	if len(results) == 0 {
		return 0, nil
	}

	params := mapper.ToSQLCSaveMatchResults(results)

	saved := 0
	err := r.txManager.Do(ctx, func(ctx context.Context) error {
		batch := r.q.SaveMatchResults(ctx, r.db(ctx), params)

		var firstErr error
		batch.QueryRow(func(i int, id uuid.UUID, err error) {
			if firstErr != nil {
				return
			}
			if err != nil {
				firstErr = err
				return
			}
			saved++
		})

		return firstErr
	})
	if err != nil {
		return 0, err
	}

	return saved, nil
}

func (r *UserVacancyRepository) ListPendingTasks(ctx context.Context, limit int32) ([]*port.MatchingTask, error) {
	if limit <= 0 {
		limit = defaultPendingTasksLimit
	}

	rows, err := r.q.ListPendingMatchingTasks(ctx, r.db(ctx), limit)
	if err != nil {
		return nil, err
	}

	tasks := make([]*port.MatchingTask, 0, len(rows))
	for _, row := range rows {
		task, err := mapper.ToDomainMatchingTask(row)
		if err != nil {
			return nil, err
		}
		tasks = append(tasks, task)
	}

	return tasks, nil
}

func (r *UserVacancyRepository) ListRecommendations(ctx context.Context, query port.ListRecommendationsQuery) (*port.RecommendationPage, error) {
	params := sqlc.ListUserRecommendationsParams{
		UserID:    query.UserID,
		RowLimit:  query.Limit,
		RowOffset: query.Offset,
	}
	if params.RowLimit <= 0 {
		params.RowLimit = defaultRecommendationsLimit
	}
	if query.MinScore != nil {
		params.MinScore = pgtype.Int4{Int32: int32(*query.MinScore), Valid: true}
	}
	if query.IsSeen != nil {
		params.IsSeen = pgtype.Bool{Bool: *query.IsSeen, Valid: true}
	}
	if query.IsFavorite != nil {
		params.IsFavorite = pgtype.Bool{Bool: *query.IsFavorite, Valid: true}
	}

	rows, err := r.q.ListUserRecommendations(ctx, r.db(ctx), params)
	if err != nil {
		return nil, err
	}

	page := &port.RecommendationPage{
		Items: make([]*port.Recommendation, 0, len(rows)),
	}
	for _, row := range rows {
		page.Items = append(page.Items, mapper.ToDomainRecommendationFromListRow(row))
	}
	if len(rows) > 0 {
		page.Total = rows[0].TotalCount
	}

	return page, nil
}

func (r *UserVacancyRepository) GetRecommendation(ctx context.Context, userID, vacancyID uuid.UUID) (*port.Recommendation, error) {
	row, err := r.q.GetUserRecommendation(ctx, r.db(ctx), sqlc.GetUserRecommendationParams{
		UserID:    userID,
		VacancyID: vacancyID,
	})
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, pkgerrs.NewObjectNotFoundError("user_vacancy", vacancyID.String())
		}
		return nil, err
	}
	return mapper.ToDomainRecommendationFromGetRow(row), nil
}

func (r *UserVacancyRepository) UpdateFlags(ctx context.Context, userID, vacancyID uuid.UUID, isSeen, isFavorite *bool) (*model.UserVacancy, error) {
	params := sqlc.UpdateUserVacancyFlagsParams{
		UserID:    userID,
		VacancyID: vacancyID,
	}
	if isSeen != nil {
		params.IsSeen = pgtype.Bool{Bool: *isSeen, Valid: true}
	}
	if isFavorite != nil {
		params.IsFavorite = pgtype.Bool{Bool: *isFavorite, Valid: true}
	}

	row, err := r.q.UpdateUserVacancyFlags(ctx, r.db(ctx), params)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, pkgerrs.NewObjectNotFoundError("user_vacancy", vacancyID.String())
		}
		return nil, err
	}
	return mapper.ToDomainUserVacancy(row), nil
}

func (r *UserVacancyRepository) UpdateCoverLetter(ctx context.Context, userID, vacancyID uuid.UUID, coverLetter string) (*model.UserVacancy, error) {
	row, err := r.q.UpdateUserVacancyCoverLetter(ctx, r.db(ctx), sqlc.UpdateUserVacancyCoverLetterParams{
		UserID:      userID,
		VacancyID:   vacancyID,
		CoverLetter: pgtype.Text{String: coverLetter, Valid: true},
	})
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, pkgerrs.NewObjectNotFoundError("user_vacancy", vacancyID.String())
		}
		return nil, err
	}
	return mapper.ToDomainUserVacancy(row), nil
}
