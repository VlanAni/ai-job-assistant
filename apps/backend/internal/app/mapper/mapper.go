package mapper

import (
	"ai-job-assistant/backend/internal/app/dto"
	"ai-job-assistant/backend/internal/domain/model"
	"ai-job-assistant/backend/internal/domain/port"
)

func toSalaryDomain(d *dto.SalaryDTO) (*model.Salary, error) {
	if d == nil {
		return nil, nil
	}
	return model.NewSalary(d.Text, d.From, d.To, d.Currency)
}

func toSalaryDTO(s *model.Salary) *dto.SalaryDTO {
	if s == nil {
		return nil
	}
	return &dto.SalaryDTO{
		Text:     s.Text(),
		From:     s.From(),
		To:       s.To(),
		Currency: s.Currency(),
	}
}

func toLocationDomain(d *dto.LocationDTO) (*model.Location, error) {
	if d == nil {
		return nil, nil
	}
	return model.NewLocation(d.Text, d.Country, d.City)
}

func toLocationDTO(l *model.Location) *dto.LocationDTO {
	if l == nil {
		return nil
	}
	return &dto.LocationDTO{
		Text:    l.Text(),
		Country: l.Country(),
		City:    l.City(),
	}
}

func toEmploymentTypesStrings(types []model.EmploymentType) []string {
	if types == nil {
		return nil
	}
	res := make([]string, len(types))
	for i, t := range types {
		res[i] = t.String()
	}
	return res
}

func ToVacancyDomain(in dto.CreateVacancyInput) (*model.Vacancy, error) {
	salary, err := toSalaryDomain(in.Salary)
	if err != nil {
		return nil, err
	}

	location, err := toLocationDomain(in.Location)
	if err != nil {
		return nil, err
	}

	return model.NewVacancy(
		in.ExternalID,
		in.Source,
		in.Title,
		in.Company,
		salary,
		in.Grade,
		in.EmploymentTypes,
		location,
		in.Description,
		in.URL,
		in.PublishedAt,
		in.ParsedAt,
	)
}

func VacancyDTOToDomain(d dto.VacancyDTO) (*model.Vacancy, error) {
	salary, err := toSalaryDomain(d.Salary)
	if err != nil {
		return nil, err
	}

	location, err := toLocationDomain(d.Location)
	if err != nil {
		return nil, err
	}

	return model.NewVacancy(
		d.ExternalID,
		d.Source,
		d.Title,
		d.Company,
		salary,
		d.Grade,
		d.EmploymentTypes,
		location,
		d.Description,
		d.URL,
		d.PublishedAt,
		d.ParsedAt,
	)
}

func ToVacanciesDomain(items []dto.VacancyDTO) ([]*model.Vacancy, error) {
	if items == nil {
		return nil, nil
	}
	vacancies := make([]*model.Vacancy, len(items))
	for i, item := range items {
		v, err := VacancyDTOToDomain(item)
		if err != nil {
			return nil, err
		}
		vacancies[i] = v
	}
	return vacancies, nil
}

func ToVacancyDTO(v *model.Vacancy) *dto.VacancyDTO {
	if v == nil {
		return nil
	}
	return &dto.VacancyDTO{
		ID:              v.ID(),
		ExternalID:      v.ExternalID(),
		Source:          v.Source().String(),
		Title:           v.Title(),
		Company:         v.Company(),
		Salary:          toSalaryDTO(v.Salary()),
		Grade:           v.Grade().String(),
		EmploymentTypes: toEmploymentTypesStrings(v.EmploymentTypes()),
		Location:        toLocationDTO(v.Location()),
		Description:     v.Description(),
		URL:             v.URL(),
		PublishedAt:     v.PublishedAt(),
		ParsedAt:        v.ParsedAt(),
	}
}

func ToCreateVacancyOutput(v *model.Vacancy) *dto.CreateVacancyOutput {
	if v == nil {
		return nil
	}
	res := dto.CreateVacancyOutput(*ToVacancyDTO(v))
	return &res
}

func ToInsertVacanciesOutput(res port.CreateManyResult) *dto.InsertVacanciesOutput {
	return &dto.InsertVacanciesOutput{
		Inserted: res.Inserted,
		Ignored:  res.Ignored,
	}
}

func ToGetVacancyOutput(v *model.Vacancy) *dto.GetVacancyOutput {
	if v == nil {
		return nil
	}
	res := dto.GetVacancyOutput(*ToVacancyDTO(v))
	return &res
}

func ToListVacanciesOutput(vacancies []*model.Vacancy, limit, offset int32) *dto.ListVacanciesOutput {
	items := make([]dto.VacancyDTO, len(vacancies))
	for i, v := range vacancies {
		items[i] = *ToVacancyDTO(v)
	}
	return &dto.ListVacanciesOutput{
		Items:  items,
		Limit:  limit,
		Offset: offset,
	}
}

func ToUserDTO(u *model.User) *dto.UserDTO {
	if u == nil {
		return nil
	}
	return &dto.UserDTO{
		ID:         u.ID(),
		TelegramID: u.TelegramID(),
		Username:   u.Username(),
		FirstName:  u.FirstName(),
		LastName:   u.LastName(),
		Language:   u.Language().String(),
		CreatedAt:  u.CreatedAt(),
		UpdatedAt:  u.UpdatedAt(),
	}
}

func ToUpsertUserOutput(u *model.User, created bool) *dto.UpsertUserOutput {
	if u == nil {
		return nil
	}
	return &dto.UpsertUserOutput{
		User:    *ToUserDTO(u),
		Created: created,
	}
}

func ToGetUserOutput(u *model.User) *dto.GetUserOutput {
	if u == nil {
		return nil
	}
	res := dto.GetUserOutput(*ToUserDTO(u))
	return &res
}

func ToLookupUserOutput(u *model.User) *dto.LookupUserOutput {
	if u == nil {
		return nil
	}
	res := dto.LookupUserOutput(*ToUserDTO(u))
	return &res
}

func ToPatchUserOutput(u *model.User) *dto.PatchUserOutput {
	if u == nil {
		return nil
	}
	res := dto.PatchUserOutput(*ToUserDTO(u))
	return &res
}

func ToCVDTO(cv *model.CV) *dto.CVDTO {
	if cv == nil {
		return nil
	}
	return &dto.CVDTO{
		ID:        cv.ID(),
		UserID:    cv.UserID(),
		FileID:    cv.FileID(),
		Path:      cv.Path(),
		CreatedAt: cv.CreatedAt(),
		UpdatedAt: cv.UpdatedAt(),
	}
}

func ToGetUserCVOutput(cv *model.CV) *dto.GetUserCVOutput {
	if cv == nil {
		return nil
	}
	res := dto.GetUserCVOutput(*ToCVDTO(cv))
	return &res
}

func ToUpsertUserCVOutput(cv *model.CV) *dto.UpsertUserCVOutput {
	if cv == nil {
		return nil
	}
	res := dto.UpsertUserCVOutput(*ToCVDTO(cv))
	return &res
}

func ToUserSettingsDTO(s *model.UserSettings) *dto.UserSettingsDTO {
	if s == nil {
		return nil
	}

	var grade *string
	if s.Grade() != nil {
		g := s.Grade().String()
		grade = &g
	}

	return &dto.UserSettingsDTO{
		ID:              s.ID(),
		UserID:          s.UserID(),
		Skills:          s.Skills(),
		Grade:           grade,
		EmploymentTypes: toEmploymentTypesStrings(s.EmploymentTypes()),
		Location:        s.Location(),
		UpdatedAt:       s.UpdatedAt(),
	}
}

func ToGetUserSettingsOutput(s *model.UserSettings) *dto.GetUserSettingsOutput {
	if s == nil {
		return nil
	}
	res := dto.GetUserSettingsOutput(*ToUserSettingsDTO(s))
	return &res
}

func ToUpsertUserSettingsOutput(s *model.UserSettings) *dto.UpsertUserSettingsOutput {
	if s == nil {
		return nil
	}
	res := dto.UpsertUserSettingsOutput(*ToUserSettingsDTO(s))
	return &res
}
