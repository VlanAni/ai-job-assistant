FROM --platform=$BUILDPLATFORM golang:1.26.1-alpine AS build

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd ./cmd
COPY internal ./internal

ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/kiko-scheduler ./cmd/core

FROM scratch
COPY --from=build /out/kiko-scheduler /usr/local/bin/kiko-scheduler
ENV SCHEDULER_CONFIGURATION_PATH=/etc/kiko/scheduler.yaml
USER 65532:65532
ENTRYPOINT ["/usr/local/bin/kiko-scheduler"]
