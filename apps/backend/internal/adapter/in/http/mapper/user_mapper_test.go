package mapper

import (
	"errors"
	"net/http"
	"testing"
	"time"

	httpdto "ai-job-assistant/backend/internal/adapter/in/http/dto"
	appdto "ai-job-assistant/backend/internal/app/dto"
	ucerrs "ai-job-assistant/backend/internal/app/errs"
	pkgutils "ai-job-assistant/backend/pkg/utils"

	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
)

func TestListVacanciesMappers(t *testing.T) {
	now := time.Now().UTC()
	vacID := uuid.New()

	req := httpdto.ListVacanciesRequest{
		Source:   pkgutils.VPtr("hh.ru"),
		Company:  pkgutils.VPtr("Acme"),
		Location: pkgutils.VPtr("Remote"),
		Limit:    20,
		Offset:   10,
	}
	assert.Equal(t, appdto.ListVacanciesInput{
		Source:   pkgutils.VPtr("hh.ru"),
		Company:  pkgutils.VPtr("Acme"),
		Location: pkgutils.VPtr("Remote"),
		Limit:    20,
		Offset:   10,
	}, MapRequestToListVacancies(req))

	assert.Equal(t, httpdto.ListVacanciesResponse{}, MapOutputToListVacancies(nil))

	out := &appdto.ListVacanciesOutput{
		Items: []appdto.VacancyDTO{
			{
				ID:              vacID,
				ExternalID:      "ext-1",
				Source:          "hh.ru",
				Title:           "Go Developer",
				Grade:           "senior",
				EmploymentTypes: []string{"remote"},
				Description:     "Build services",
				URL:             "https://example.com/1",
				PublishedAt:     now,
				ParsedAt:        now,
			},
		},
		Limit:  20,
		Offset: 10,
	}
	res := MapOutputToListVacancies(out)
	assert.Equal(t, int32(20), res.Limit)
	assert.Equal(t, int32(10), res.Offset)
	assert.Len(t, res.Items, 1)
	assert.Equal(t, vacID.String(), res.Items[0].ID)
	assert.Equal(t, "Go Developer", res.Items[0].Title)
}

func TestUserMappers(t *testing.T) {
	now := time.Now().UTC()
	userID := uuid.New()
	userDTO := appdto.UserDTO{
		ID:         userID,
		TelegramID: 123456789,
		Username:   pkgutils.VPtr("johndoe"),
		FirstName:  pkgutils.VPtr("John"),
		LastName:   pkgutils.VPtr("Doe"),
		Language:   "en",
		CreatedAt:  now,
		UpdatedAt:  now,
	}
	expectedUserResp := httpdto.UserResponse{
		ID:         userID.String(),
		TelegramID: 123456789,
		Username:   pkgutils.VPtr("johndoe"),
		FirstName:  pkgutils.VPtr("John"),
		LastName:   pkgutils.VPtr("Doe"),
		Language:   "en",
		CreatedAt:  now,
		UpdatedAt:  now,
	}

	assert.Equal(t, appdto.UpsertUserInput{
		TelegramID: 123456789,
		Username:   pkgutils.VPtr("johndoe"),
		FirstName:  pkgutils.VPtr("John"),
		LastName:   pkgutils.VPtr("Doe"),
		Language:   pkgutils.VPtr("en"),
	}, MapRequestToUpsertUser(httpdto.UpsertUserRequest{
		TelegramID: 123456789,
		Username:   pkgutils.VPtr("johndoe"),
		FirstName:  pkgutils.VPtr("John"),
		LastName:   pkgutils.VPtr("Doe"),
		Language:   pkgutils.VPtr("en"),
	}))
	assert.Equal(t, httpdto.UpsertUserResponse{}, MapOutputToUpsertUser(nil))
	assert.Equal(t, httpdto.UpsertUserResponse(expectedUserResp), MapOutputToUpsertUser(&appdto.UpsertUserOutput{
		User:    userDTO,
		Created: true,
	}))

	assert.Equal(t, appdto.LookupUserInput{
		TelegramID: pkgutils.VPtr(int64(123)),
		Username:   pkgutils.VPtr("johndoe"),
	}, MapRequestToLookupUser(httpdto.LookupUserRequest{
		TelegramID: pkgutils.VPtr(int64(123)),
		Username:   pkgutils.VPtr("johndoe"),
	}))
	assert.Equal(t, httpdto.LookupUserResponse{}, MapOutputToLookupUser(nil))
	lookupOut := appdto.LookupUserOutput(userDTO)
	assert.Equal(t, httpdto.LookupUserResponse(expectedUserResp), MapOutputToLookupUser(&lookupOut))

	assert.Equal(t, appdto.GetUserInput{ID: userID}, MapRequestToGetUser(httpdto.GetUserRequest{ID: userID.String()}))
	assert.Equal(t, appdto.GetUserInput{ID: uuid.Nil}, MapRequestToGetUser(httpdto.GetUserRequest{ID: "bad-uuid"}))
	assert.Equal(t, httpdto.GetUserResponse{}, MapOutputToGetUser(nil))
	getOut := appdto.GetUserOutput(userDTO)
	assert.Equal(t, httpdto.GetUserResponse(expectedUserResp), MapOutputToGetUser(&getOut))

	assert.Equal(t, appdto.PatchUserInput{
		ID:        userID,
		Username:  pkgutils.VPtr("newname"),
		FirstName: pkgutils.VPtr("Jane"),
		LastName:  pkgutils.VPtr("Smith"),
		Language:  pkgutils.VPtr("ru"),
	}, MapRequestToPatchUser(httpdto.PatchUserRequest{
		ID:        userID.String(),
		Username:  pkgutils.VPtr("newname"),
		FirstName: pkgutils.VPtr("Jane"),
		LastName:  pkgutils.VPtr("Smith"),
		Language:  pkgutils.VPtr("ru"),
	}))
	assert.Equal(t, httpdto.PatchUserResponse{}, MapOutputToPatchUser(nil))
	patchOut := appdto.PatchUserOutput(userDTO)
	assert.Equal(t, httpdto.PatchUserResponse(expectedUserResp), MapOutputToPatchUser(&patchOut))
}

func TestUserCVAndSettingsMappers(t *testing.T) {
	now := time.Now().UTC()
	userID := uuid.New()
	cvID := uuid.New()

	cvDTO := appdto.CVDTO{
		ID:        cvID,
		UserID:    userID,
		FileID:    "tg_file_1",
		Path:      "/storage/cvs/1.pdf",
		CreatedAt: now,
		UpdatedAt: now,
	}
	expectedCVResp := httpdto.CVResponse{
		ID:        cvID.String(),
		UserID:    userID.String(),
		FileID:    "tg_file_1",
		Path:      "/storage/cvs/1.pdf",
		CreatedAt: now,
		UpdatedAt: now,
	}

	assert.Equal(t, appdto.GetUserCVInput{UserID: userID}, MapRequestToGetUserCV(httpdto.GetUserCVRequest{ID: userID.String()}))
	assert.Equal(t, httpdto.GetUserCVResponse{}, MapOutputToGetUserCV(nil))
	getCVOut := appdto.GetUserCVOutput(cvDTO)
	assert.Equal(t, httpdto.GetUserCVResponse(expectedCVResp), MapOutputToGetUserCV(&getCVOut))

	assert.Equal(t, appdto.UpsertUserCVInput{
		UserID: userID,
		FileID: "tg_file_1",
		Path:   "/storage/cvs/1.pdf",
	}, MapRequestToUpsertUserCV(httpdto.UpsertUserCVRequest{
		ID:     userID.String(),
		FileID: "tg_file_1",
		Path:   "/storage/cvs/1.pdf",
	}))
	assert.Equal(t, httpdto.UpsertUserCVResponse{}, MapOutputToUpsertUserCV(nil))
	upsertCVOut := appdto.UpsertUserCVOutput(cvDTO)
	assert.Equal(t, httpdto.UpsertUserCVResponse(expectedCVResp), MapOutputToUpsertUserCV(&upsertCVOut))

	assert.Equal(t, appdto.DeleteUserCVInput{UserID: userID}, MapRequestToDeleteUserCV(httpdto.DeleteUserCVRequest{ID: userID.String()}))

	settingsDTO := appdto.UserSettingsDTO{
		ID:              7,
		UserID:          userID,
		Skills:          []string{"Go", "SQL"},
		Grade:           pkgutils.VPtr("senior"),
		EmploymentTypes: []string{"remote"},
		Location:        pkgutils.VPtr("Remote"),
		UpdatedAt:       now,
	}
	expectedSettingsResp := httpdto.UserSettingsResponse{
		ID:              7,
		UserID:          userID.String(),
		Skills:          []string{"Go", "SQL"},
		Grade:           pkgutils.VPtr("senior"),
		EmploymentTypes: []string{"remote"},
		Location:        pkgutils.VPtr("Remote"),
		UpdatedAt:       now,
	}

	assert.Equal(t, appdto.GetUserSettingsInput{UserID: userID}, MapRequestToGetUserSettings(httpdto.GetUserSettingsRequest{ID: userID.String()}))
	assert.Equal(t, httpdto.GetUserSettingsResponse{}, MapOutputToGetUserSettings(nil))
	getSettingsOut := appdto.GetUserSettingsOutput(settingsDTO)
	assert.Equal(t, httpdto.GetUserSettingsResponse(expectedSettingsResp), MapOutputToGetUserSettings(&getSettingsOut))

	assert.Equal(t, appdto.UpsertUserSettingsInput{
		UserID:          userID,
		Skills:          []string{"Go", "SQL"},
		Grade:           pkgutils.VPtr("senior"),
		EmploymentTypes: []string{"remote"},
		Location:        pkgutils.VPtr("Remote"),
	}, MapRequestToUpsertUserSettings(httpdto.UpsertUserSettingsRequest{
		ID:              userID.String(),
		Skills:          []string{"Go", "SQL"},
		Grade:           pkgutils.VPtr("senior"),
		EmploymentTypes: []string{"remote"},
		Location:        pkgutils.VPtr("Remote"),
	}))
	assert.Equal(t, httpdto.UpsertUserSettingsResponse{}, MapOutputToUpsertUserSettings(nil))
	upsertSettingsOut := appdto.UpsertUserSettingsOutput(settingsDTO)
	assert.Equal(t, httpdto.UpsertUserSettingsResponse(expectedSettingsResp), MapOutputToUpsertUserSettings(&upsertSettingsOut))
}

func TestHttpError_UserAndSettingsErrors(t *testing.T) {
	dbCause := errors.New("connection refused")

	tests := []struct {
		name         string
		err          error
		expectedCode int
	}{
		{name: "user not found", err: ucerrs.ErrUserNotFound, expectedCode: http.StatusNotFound},
		{name: "cv not found", err: ucerrs.ErrCVNotFound, expectedCode: http.StatusNotFound},
		{name: "user settings not found", err: ucerrs.ErrUserSettingsNotFound, expectedCode: http.StatusNotFound},
		{name: "username conflict", err: ucerrs.ErrUsernameAlreadyExists, expectedCode: http.StatusConflict},
		{name: "get user db", err: ucerrs.Wrap(ucerrs.ErrGetUserDB, dbCause), expectedCode: http.StatusInternalServerError},
		{name: "update user db", err: ucerrs.Wrap(ucerrs.ErrUpdateUserDB, dbCause), expectedCode: http.StatusInternalServerError},
		{name: "upsert user db", err: ucerrs.Wrap(ucerrs.ErrUpsertUserDB, dbCause), expectedCode: http.StatusInternalServerError},
		{name: "get cv db", err: ucerrs.Wrap(ucerrs.ErrGetCVDB, dbCause), expectedCode: http.StatusInternalServerError},
		{name: "upsert cv db", err: ucerrs.Wrap(ucerrs.ErrUpsertCVDB, dbCause), expectedCode: http.StatusInternalServerError},
		{name: "delete cv db", err: ucerrs.Wrap(ucerrs.ErrDeleteCVDB, dbCause), expectedCode: http.StatusInternalServerError},
		{name: "get user settings db", err: ucerrs.Wrap(ucerrs.ErrGetUserSettingsDB, dbCause), expectedCode: http.StatusInternalServerError},
		{name: "upsert user settings db", err: ucerrs.Wrap(ucerrs.ErrUpsertUserSettingsDB, dbCause), expectedCode: http.StatusInternalServerError},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			out := HttpError(tt.err)
			assert.NotNil(t, out)
			assert.Equal(t, tt.expectedCode, out.Status)
		})
	}
}
