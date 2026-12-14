package logger

import (
	"os"

	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
)

type SchedulerLogger struct {
	log *zap.Logger
}

func New() *SchedulerLogger {
	return newLogger(zapcore.Lock(os.Stdout), zapcore.Lock(os.Stderr))
}

func newLogger(stdout, stderr zapcore.WriteSyncer) *SchedulerLogger {
	encoderConfig := zap.NewProductionEncoderConfig()
	encoderConfig.EncodeTime = zapcore.RFC3339NanoTimeEncoder

	infoOnly := zap.LevelEnablerFunc(func(level zapcore.Level) bool {
		return level == zapcore.InfoLevel
	})
	core := zapcore.NewTee(
		zapcore.NewCore(zapcore.NewJSONEncoder(encoderConfig), stdout, infoOnly),
		zapcore.NewCore(zapcore.NewJSONEncoder(encoderConfig), stderr, zapcore.ErrorLevel),
	)
	return &SchedulerLogger{log: zap.New(core, zap.ErrorOutput(stderr))}
}

func (l *SchedulerLogger) Info(message string) {
	l.log.Info(message)
}

func (l *SchedulerLogger) Error(message string) {
	l.log.Error(message)
}

func (l *SchedulerLogger) LogResult(jobID string, newVacancies, updatedVacancies, ignoredVacancies int) {
	l.log.Info("parser run result",
		zap.String("job_id", jobID),
		zap.Int("new_vacancies", newVacancies),
		zap.Int("updated_vacancies", updatedVacancies),
		zap.Int("ignored", ignoredVacancies),
	)
}

func (l *SchedulerLogger) LogDevResult(jobID, runID string) {
	l.log.Info("parser dev run completed",
		zap.String("job_id", jobID),
		zap.String("run_id", runID),
	)
}

func (l *SchedulerLogger) LogError(jobID string, err error) {
	if err == nil {
		return
	}
	l.log.Error("parser run error",
		zap.String("job_id", jobID),
		zap.Error(err),
	)
}
