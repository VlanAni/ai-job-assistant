package vacancy

import (
	"context"
	"strings"

	"ai-job-assistant/backend/internal/app/dto"
	ucerrs "ai-job-assistant/backend/internal/app/errs"
	"ai-job-assistant/backend/internal/app/mapper"
	"ai-job-assistant/backend/internal/domain/model"
	"ai-job-assistant/backend/internal/domain/port"
	pkgerrs "ai-job-assistant/backend/pkg/errs"
)

const (
	defaultListLimit int32 = 20
	maxListLimit     int32 = 100
)

type ListVacanciesUC struct {
	vacancy port.VacancyRepository
}

func NewListVacanciesUC(vacancy port.VacancyRepository) *ListVacanciesUC {
	return &ListVacanciesUC{vacancy: vacancy}
}

func (uc *ListVacanciesUC) Execute(ctx context.Context, in dto.ListVacanciesInput) (*dto.ListVacanciesOutput, error) {
	query, err := uc.buildQuery(&in)
	if err != nil {
		return nil, err
	}

	vacancies, err := uc.vacancy.List(ctx, query)
	if err != nil {
		return nil, ucerrs.Wrap(ucerrs.ErrListVacanciesDB, err)
	}

	return mapper.ToListVacanciesOutput(vacancies, query.Limit, query.Offset), nil
}

func (uc *ListVacanciesUC) buildQuery(in *dto.ListVacanciesInput) (port.ListVacanciesQuery, error) {
	if in.Limit < 0 || in.Limit > maxListLimit {
		return port.ListVacanciesQuery{}, ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueInvalidError("limit"), pkgerrs.LocationQuery),
		)
	}
	if in.Offset < 0 {
		return port.ListVacanciesQuery{}, ucerrs.Wrap(
			ucerrs.ErrInvalidInput,
			pkgerrs.WithLocation(pkgerrs.NewValueInvalidError("offset"), pkgerrs.LocationQuery),
		)
	}

	limit := in.Limit
	if limit == 0 {
		limit = defaultListLimit
	}

	var sourcePtr *string
	if in.Source != nil {
		src, err := model.NewVacancySource(*in.Source)
		if err != nil {
			return port.ListVacanciesQuery{}, ucerrs.Wrap(ucerrs.ErrInvalidInput, pkgerrs.WithLocation(err, pkgerrs.LocationQuery))
		}
		s := src.String()
		sourcePtr = &s
	}

	var companyPtr *string
	if in.Company != nil {
		trimmed := strings.TrimSpace(*in.Company)
		if trimmed == "" {
			return port.ListVacanciesQuery{}, ucerrs.Wrap(
				ucerrs.ErrInvalidInput,
				pkgerrs.WithLocation(pkgerrs.NewValueInvalidError("company"), pkgerrs.LocationQuery),
			)
		}
		companyPtr = &trimmed
	}

	var locationPtr *string
	if in.Location != nil {
		trimmed := strings.TrimSpace(*in.Location)
		if trimmed == "" {
			return port.ListVacanciesQuery{}, ucerrs.Wrap(
				ucerrs.ErrInvalidInput,
				pkgerrs.WithLocation(pkgerrs.NewValueInvalidError("location"), pkgerrs.LocationQuery),
			)
		}
		locationPtr = &trimmed
	}

	return port.ListVacanciesQuery{
		Source:   sourcePtr,
		Company:  companyPtr,
		Location: locationPtr,
		Limit:    limit,
		Offset:   in.Offset,
	}, nil
}
