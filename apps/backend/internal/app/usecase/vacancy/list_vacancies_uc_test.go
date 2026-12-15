package vacancy

import (
	"context"
	"errors"
	"testing"
	"time"

	"ai-job-assistant/backend/internal/app/dto"
	ucerrs "ai-job-assistant/backend/internal/app/errs"
	"ai-job-assistant/backend/internal/domain/model"
	"ai-job-assistant/backend/internal/domain/port"
	"ai-job-assistant/backend/internal/domain/port/mocks"
	pkgutils "ai-job-assistant/backend/pkg/utils"

	"github.com/brianvoe/gofakeit/v7"
	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/mock"
)

func TestListVacanciesUC_Execute(t *testing.T) {
	now := time.Now().UTC()
	pubAt := now.Add(-2 * time.Hour)
	parsedAt := now.Add(-1 * time.Hour)

	v1ID := uuid.New()
	v1ExtID := gofakeit.UUID()
	v1Title := fakeValidTitle()
	v1Desc := fakeValidDescription()
	v1URL := fakeValidURL()
	v1 := model.RestoreVacancy(
		v1ID,
		v1ExtID,
		model.SourceHH,
		v1Title,
		pkgutils.VPtr("Acme Corp"),
		nil,
		model.GradeMiddle,
		[]model.EmploymentType{model.EmploymentRemote},
		model.RestoreLocation(pkgutils.VPtr("Moscow"), pkgutils.VPtr("Russia"), pkgutils.VPtr("Moscow")),
		v1Desc,
		v1URL,
		pubAt,
		parsedAt,
	)

	dbErr := errors.New("db query failed")

	tests := []struct {
		name        string
		input       dto.ListVacanciesInput
		mockSetup   func(m *mocks.MockVacancyRepository)
		want        *dto.ListVacanciesOutput
		wantErr     bool
		expectedErr error
	}{
		{
			name:  "default limit and offset with no filters",
			input: dto.ListVacanciesInput{},
			mockSetup: func(m *mocks.MockVacancyRepository) {
				m.EXPECT().List(mock.Anything, port.ListVacanciesQuery{
					Limit:  20,
					Offset: 0,
				}).Return([]*model.Vacancy{v1}, nil).Once()
			},
			want: &dto.ListVacanciesOutput{
				Items: []dto.VacancyDTO{
					{
						ID:              v1ID,
						ExternalID:      v1ExtID,
						Source:          model.SourceHH.String(),
						Title:           v1Title,
						Company:         pkgutils.VPtr("Acme Corp"),
						Grade:           model.GradeMiddle.String(),
						EmploymentTypes: []string{model.EmploymentRemote.String()},
						Location: &dto.LocationDTO{
							Text:    pkgutils.VPtr("Moscow"),
							Country: pkgutils.VPtr("Russia"),
							City:    pkgutils.VPtr("Moscow"),
						},
						Description: v1Desc,
						URL:         v1URL,
						PublishedAt: pubAt,
						ParsedAt:    parsedAt,
					},
				},
				Limit:  20,
				Offset: 0,
			},
		},
		{
			name: "with filters and pagination normalizes source and trims strings",
			input: dto.ListVacanciesInput{
				Source:   pkgutils.VPtr("  HH "),
				Company:  pkgutils.VPtr(" Acme "),
				Location: pkgutils.VPtr(" Moscow "),
				Limit:    50,
				Offset:   10,
			},
			mockSetup: func(m *mocks.MockVacancyRepository) {
				m.EXPECT().List(mock.Anything, port.ListVacanciesQuery{
					Source:   pkgutils.VPtr("hh"),
					Company:  pkgutils.VPtr("Acme"),
					Location: pkgutils.VPtr("Moscow"),
					Limit:    50,
					Offset:   10,
				}).Return([]*model.Vacancy{}, nil).Once()
			},
			want: &dto.ListVacanciesOutput{
				Items:  []dto.VacancyDTO{},
				Limit:  50,
				Offset: 10,
			},
		},
		{
			name:        "negative limit returns ErrInvalidInput without calling repo",
			input:       dto.ListVacanciesInput{Limit: -1},
			mockSetup:   func(m *mocks.MockVacancyRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:        "limit above max returns ErrInvalidInput without calling repo",
			input:       dto.ListVacanciesInput{Limit: 101},
			mockSetup:   func(m *mocks.MockVacancyRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:        "negative offset returns ErrInvalidInput without calling repo",
			input:       dto.ListVacanciesInput{Offset: -5},
			mockSetup:   func(m *mocks.MockVacancyRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:        "invalid source returns ErrInvalidInput without calling repo",
			input:       dto.ListVacanciesInput{Source: pkgutils.VPtr("unknown")},
			mockSetup:   func(m *mocks.MockVacancyRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:        "blank company returns ErrInvalidInput without calling repo",
			input:       dto.ListVacanciesInput{Company: pkgutils.VPtr("   ")},
			mockSetup:   func(m *mocks.MockVacancyRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:        "blank location returns ErrInvalidInput without calling repo",
			input:       dto.ListVacanciesInput{Location: pkgutils.VPtr("   ")},
			mockSetup:   func(m *mocks.MockVacancyRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:  "db error returns ErrListVacanciesDB",
			input: dto.ListVacanciesInput{},
			mockSetup: func(m *mocks.MockVacancyRepository) {
				m.EXPECT().List(mock.Anything, mock.Anything).Return(nil, dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrListVacanciesDB,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			repo := mocks.NewMockVacancyRepository(t)
			tt.mockSetup(repo)

			uc := NewListVacanciesUC(repo)
			out, err := uc.Execute(context.Background(), tt.input)

			if tt.wantErr {
				assert.Error(t, err)
				assert.Nil(t, out)
				assert.True(t, errors.Is(err, tt.expectedErr))
			} else {
				assert.NoError(t, err)
				assert.Equal(t, tt.want, out)
			}
		})
	}
}
