{{/* Applies database migrations before the app starts. If one fails, the new
pod never becomes ready and the old release keeps serving. */}}
{{- define "skitunes.migrate" -}}
initContainers:
- name: migrate
  image: {{ .Values.webapp.container.image }}
  imagePullPolicy: {{ .Values.webapp.container.imagePullPolicy }}
  command: ["flask", "--app", "wsgi:app", "db", "upgrade"]
  env:
  - name: FLASK_DEBUG
    value: "0"
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: {{ .Values.db.name }}-app-user
        key: password
  - name: DATABASE_URL
    value: "postgresql+psycopg://{{ .Values.db.app.owner }}:$(DB_PASSWORD)@{{ .Values.db.name }}-rw:5432/{{ .Values.db.app.name }}"
{{- end }}
