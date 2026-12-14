package model

import (
	"testing"

	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
)

func TestCV_New(t *testing.T) {
	userID := uuid.New()

	tests := []struct {
		name    string
		userID  uuid.UUID
		fileID  string
		path    string
		wantErr bool
	}{
		{
			name:   "valid cv",
			userID: userID,
			fileID: "file_1",
			path:   "/storage/cvs/1.pdf",
		},
		{
			name:    "missing user id",
			userID:  uuid.Nil,
			fileID:  "file_1",
			path:    "/storage/cvs/1.pdf",
			wantErr: true,
		},
		{
			name:    "missing file id",
			userID:  userID,
			fileID:  "",
			path:    "/storage/cvs/1.pdf",
			wantErr: true,
		},
		{
			name:    "missing path",
			userID:  userID,
			fileID:  "file_1",
			path:    "",
			wantErr: true,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			cv, err := NewCV(tt.userID, tt.fileID, tt.path)
			if tt.wantErr {
				assert.Error(t, err)
				assert.Nil(t, cv)
				return
			}

			assert.NoError(t, err)
			assert.NotEqual(t, uuid.Nil, cv.ID())
			assert.Equal(t, tt.userID, cv.UserID())
			assert.Equal(t, tt.fileID, cv.FileID())
			assert.Equal(t, tt.path, cv.Path())
			assert.False(t, cv.CreatedAt().IsZero())
			assert.False(t, cv.UpdatedAt().IsZero())
		})
	}
}

func TestCV_Update(t *testing.T) {
	cv, err := NewCV(uuid.New(), "file_1", "/storage/cvs/1.pdf")
	assert.NoError(t, err)

	err = cv.Update("", "/storage/cvs/2.pdf")
	assert.Error(t, err)
	assert.Equal(t, "file_1", cv.FileID())

	err = cv.Update("file_2", "")
	assert.Error(t, err)
	assert.Equal(t, "/storage/cvs/1.pdf", cv.Path())

	before := cv.UpdatedAt()

	err = cv.Update("file_2", "/storage/cvs/2.pdf")
	assert.NoError(t, err)
	assert.Equal(t, "file_2", cv.FileID())
	assert.Equal(t, "/storage/cvs/2.pdf", cv.Path())
	assert.False(t, cv.UpdatedAt().Before(before))
}
