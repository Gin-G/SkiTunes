FROM python:3.12-slim

WORKDIR /app

# Install Python requirements first so code changes don't bust the pip cache
COPY skitunes/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy only the flask app files
COPY skitunes/ .

# gunicorn, not the Flask dev server. 2 workers x 4 threads suits a small
# pod; requests are short now that results are paginated.
EXPOSE 8000
CMD ["gunicorn", "--workers", "2", "--threads", "4", "--bind", "0.0.0.0:8000", \
     "--access-logfile", "-", "--timeout", "60", "wsgi:app"]
