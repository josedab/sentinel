{{/*
Expand the name of the chart.
*/}}
{{- define "sentinel.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this.
*/}}
{{- define "sentinel.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "sentinel.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "sentinel.labels" -}}
helm.sh/chart: {{ include "sentinel.chart" . }}
{{ include "sentinel.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- with .Values.commonLabels }}
{{ toYaml . }}
{{- end }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "sentinel.selectorLabels" -}}
app.kubernetes.io/name: {{ include "sentinel.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
API selector labels
*/}}
{{- define "sentinel.api.selectorLabels" -}}
{{ include "sentinel.selectorLabels" . }}
app.kubernetes.io/component: api
{{- end }}

{{/*
Worker selector labels
*/}}
{{- define "sentinel.worker.selectorLabels" -}}
{{ include "sentinel.selectorLabels" . }}
app.kubernetes.io/component: worker
{{- end }}

{{/*
Dashboard selector labels
*/}}
{{- define "sentinel.dashboard.selectorLabels" -}}
{{ include "sentinel.selectorLabels" . }}
app.kubernetes.io/component: dashboard
{{- end }}

{{/*
Scheduler selector labels
*/}}
{{- define "sentinel.scheduler.selectorLabels" -}}
{{ include "sentinel.selectorLabels" . }}
app.kubernetes.io/component: scheduler
{{- end }}

{{/*
Alert Manager selector labels
*/}}
{{- define "sentinel.alertManager.selectorLabels" -}}
{{ include "sentinel.selectorLabels" . }}
app.kubernetes.io/component: alert-manager
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "sentinel.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "sentinel.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Return the proper image name
*/}}
{{- define "sentinel.image" -}}
{{- $registryName := .Values.global.imageRegistry -}}
{{- $repositoryName := .repository -}}
{{- $tag := .tag | default $.Chart.AppVersion -}}
{{- if $registryName }}
{{- printf "%s/%s:%s" $registryName $repositoryName $tag -}}
{{- else }}
{{- printf "%s:%s" $repositoryName $tag -}}
{{- end }}
{{- end }}

{{/*
Return PostgreSQL host
*/}}
{{- define "sentinel.postgresql.host" -}}
{{- if .Values.postgresql.enabled }}
{{- printf "%s-postgresql" (include "sentinel.fullname" .) }}
{{- else }}
{{- .Values.externalPostgresql.host }}
{{- end }}
{{- end }}

{{/*
Return PostgreSQL port
*/}}
{{- define "sentinel.postgresql.port" -}}
{{- if .Values.postgresql.enabled }}
{{- print "5432" }}
{{- else }}
{{- .Values.externalPostgresql.port }}
{{- end }}
{{- end }}

{{/*
Return PostgreSQL database
*/}}
{{- define "sentinel.postgresql.database" -}}
{{- if .Values.postgresql.enabled }}
{{- .Values.postgresql.auth.database }}
{{- else }}
{{- .Values.externalPostgresql.database }}
{{- end }}
{{- end }}

{{/*
Return PostgreSQL username
*/}}
{{- define "sentinel.postgresql.username" -}}
{{- if .Values.postgresql.enabled }}
{{- .Values.postgresql.auth.username }}
{{- else }}
{{- .Values.externalPostgresql.username }}
{{- end }}
{{- end }}

{{/*
Return PostgreSQL secret name
*/}}
{{- define "sentinel.postgresql.secretName" -}}
{{- if .Values.postgresql.enabled }}
{{- printf "%s-postgresql" (include "sentinel.fullname" .) }}
{{- else }}
{{- printf "%s-external-postgresql" (include "sentinel.fullname" .) }}
{{- end }}
{{- end }}

{{/*
Return Redis host
*/}}
{{- define "sentinel.redis.host" -}}
{{- if .Values.redis.enabled }}
{{- printf "%s-redis-master" (include "sentinel.fullname" .) }}
{{- else }}
{{- .Values.externalRedis.host }}
{{- end }}
{{- end }}

{{/*
Return Redis port
*/}}
{{- define "sentinel.redis.port" -}}
{{- if .Values.redis.enabled }}
{{- print "6379" }}
{{- else }}
{{- .Values.externalRedis.port }}
{{- end }}
{{- end }}

{{/*
Return Redis secret name
*/}}
{{- define "sentinel.redis.secretName" -}}
{{- if .Values.redis.enabled }}
{{- printf "%s-redis" (include "sentinel.fullname" .) }}
{{- else }}
{{- printf "%s-external-redis" (include "sentinel.fullname" .) }}
{{- end }}
{{- end }}

{{/*
Common environment variables
*/}}
{{- define "sentinel.commonEnvVars" -}}
- name: SENTINEL_STORAGE_POSTGRES_HOST
  value: {{ include "sentinel.postgresql.host" . | quote }}
- name: SENTINEL_STORAGE_POSTGRES_PORT
  value: {{ include "sentinel.postgresql.port" . | quote }}
- name: SENTINEL_STORAGE_POSTGRES_DATABASE
  value: {{ include "sentinel.postgresql.database" . | quote }}
- name: SENTINEL_STORAGE_POSTGRES_USER
  value: {{ include "sentinel.postgresql.username" . | quote }}
- name: SENTINEL_STORAGE_POSTGRES_PASSWORD
  valueFrom:
    secretKeyRef:
      name: {{ include "sentinel.postgresql.secretName" . }}
      key: password
{{- if .Values.redis.enabled }}
- name: SENTINEL_REDIS_HOST
  value: {{ include "sentinel.redis.host" . | quote }}
- name: SENTINEL_REDIS_PORT
  value: {{ include "sentinel.redis.port" . | quote }}
- name: SENTINEL_REDIS_PASSWORD
  valueFrom:
    secretKeyRef:
      name: {{ include "sentinel.redis.secretName" . }}
      key: redis-password
{{- end }}
{{- with .Values.extraEnvVars }}
{{ toYaml . }}
{{- end }}
{{- end }}

{{/*
Pod security context
*/}}
{{- define "sentinel.podSecurityContext" -}}
{{- toYaml .Values.security.podSecurityContext }}
{{- end }}

{{/*
Container security context
*/}}
{{- define "sentinel.containerSecurityContext" -}}
{{- toYaml .Values.security.containerSecurityContext }}
{{- end }}
