# Makefile for building and deploying to Google Cloud Run

# Define your image and project settings
PROJECT_ID := retail-461913
REGION := us-central1
SERVICE_NAME := retail-backend
REPO_NAME := retail-backend-repo
IMAGE := $(REGION)-docker.pkg.dev/$(PROJECT_ID)/$(REPO_NAME)/$(SERVICE_NAME):latest

.PHONY: build deploy

# Build the Docker image using Cloud Build and tag it
build:
	gcloud builds submit --tag="$(IMAGE)" .

# Deploy the image to Cloud Run with env vars from .env.deploy
deploy:
	gcloud run deploy $(SERVICE_NAME) \
		--image=$(IMAGE) \
		--region=$(REGION) \
		--platform=managed \
		--allow-unauthenticated \
		--port=8080 \
		--timeout=10m \
		--memory=1Gi \
		--set-env-vars="$$(cat env.deploy | paste -sd, -)"

localbuild:
	docker build -t retail-test .

localdeploy:
	docker run -p 8080:8080 --env-file env.deploy retail-test