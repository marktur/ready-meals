# My Ready Meals

My Ready Meals is a browser-based application for collecting supermarket meal names and viewing their official cooking instructions.

The repository contains two parts:

- A static Progressive Web App served by GitHub Pages.
- A FastAPI backend that retrieves and validates meal information from Waitrose and Ocado.

Live application: https://marktur.github.io/ready-meals/

## Features

- Save meals locally in the browser.
- Search saved meals by name.
- Filter saved meals by Waitrose or Ocado.
- View cooking instructions and, where confidently matched, a product photograph.
- Recheck individual meals or every saved meal.
- Remove incorrect photographs.
- Delete saved meals.
- Export all meals as JSON.
- Import a previous JSON backup.
- Install as a mobile or desktop PWA.
- Use the cached application shell offline.

## Repository contents

```text
ready-meals/
├── index.html
├── manifest.webmanifest
├── sw.js
├── README.txt
└── server/
    ├── main.py
    └── requirements.txt
```

### index.html

This is the complete frontend. It contains the HTML structure, responsive CSS, application JavaScript, tabbed interfaces, browser storage logic, filtering, export/import support, and API communication.

No frontend framework or build step is used.

### manifest.webmanifest

Defines the PWA metadata:

- Name: My Ready Meals
- Short name: Ready Meals
- Start page: ./index.html
- Display mode: standalone
- Theme and background colours

### sw.js

Caches the application shell:

- index.html
- manifest.webmanifest

The service worker activates immediately and uses a network-first fallback for same-origin GET requests. It does not cache API responses or meal data. Meal data remains in browser localStorage.

### server/main.py

A FastAPI backend exposing:

- GET /health
- POST /lookup

It supports Waitrose URLs under /ecom/products/ and Ocado URLs under /products/.

### server/requirements.txt

Python dependencies:

- FastAPI
- Uvicorn
- Requests
- Beautiful Soup 4

## How it works

1. The user enters a supermarket and meal name.
2. The frontend validates that a backend HTTPS address is configured.
3. The frontend sends a lookup request such as:

```json
{
  "store": "Waitrose",
  "name": "No.1 Beef Lasagne for 2",
  "url": "https://www.waitrose.com/ecom/products/..."
}
```

4. The backend uses the supplied product URL or searches for a matching product URL.
5. The backend reads the public product page through Jina Reader.
6. It checks that the product title sufficiently matches the requested name.
7. It extracts the cooking section.
8. It optionally extracts a photograph whose alt text matches the requested meal.
9. The backend returns:

```json
{
  "name": "Product title",
  "store": "Waitrose",
  "url": "https://...",
  "instructions": "Cooking instructions...",
  "image_url": "https://...",
  "checked": "2026-12-28T12:00:00+00:00",
  "status": "needs_review"
}
```

10. The frontend saves or replaces the meal in localStorage.

## Data storage

Meals are stored in browser localStorage under:

```text
ready-meals-lookup-v1
```

The backend address is stored separately under:

```text
ready-meals-api
```

A meal is treated as a duplicate when it has the same supermarket and URL or when its normalized name matches an existing normalized name. Normalization removes capitalization and non-alphanumeric characters.

Export and import use JSON backups. Export a backup before rechecking or importing data.

## Backend validation

The backend rejects:

- Unsupported supermarket names.
- Non-HTTPS URLs.
- Waitrose URLs outside /ecom/products/.
- Ocado URLs outside /products/.
- Product names that differ significantly from the page title.
- Product pages with no identifiable cooking section.
- Cooking sections shorter than 50 characters.
- Cooking sections longer than 6000 characters.
- Pages containing no recognizable cooking method.

Photographs are only accepted when:

- The URL is HTTPS.
- The host belongs to Waitrose, WtRecom, or Ocado.
- The URL does not look like a logo, banner, icon, or sprite.
- At least 70% of the significant words in the requested name match the image alt text.

If no confident photograph match is found, image_url is omitted or null.

## Reproducing the application locally

### 1. Clone the repository

```bash
git clone https://github.com/marktur/ready-meals.git
cd ready-meals
```

### 2. Create a Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r server/requirements.txt
```

### 3. Configure allowed frontend origins

Set ALLOWED_ORIGINS to the addresses that will serve the frontend:

```bash
export ALLOWED_ORIGINS="http://localhost:5500,http://127.0.0.1:5500"
```

Multiple origins may be comma-separated.

### 4. Start the backend

```bash
uvicorn server.main:app --reload --host 127.0.0.1 --port 8000
```

Verify it with:

```bash
curl http://127.0.0.1:8000/health
```

The response should resemble:

```json
{
  "status": "ok",
  "version": "v4-photo-validation"
}
```

### 5. Start the frontend

From the repository root:

```bash
python3 -m http.server 5500
```

Open:

```text
http://127.0.0.1:5500/index.html
```

## Jina configuration

Name-based product search requires a Jina API key:

```bash
export JINA_API_KEY="your-key"
```

Restart the backend after setting the key.

The key is used for:

- Jina Search at s.jina.ai
- Jina Reader at r.jina.ai

If Jina Reader fails or no cooking information is found, the lookup is rejected rather than guessed.

When JINA_API_KEY is not set, supplying an exact Waitrose or Ocado product URL is necessary for name search; pasted URLs can still be looked up normally.

## HTTPS requirement

The frontend only accepts a backend address beginning with:

```text
https://
```

This is intentional so that the HTTPS GitHub Pages frontend does not send API requests to an insecure HTTP service.

For local development, serve the backend through an HTTPS tunnel and enter that HTTPS address under Backend settings.

## Deploying the frontend

GitHub Pages is configured for the repository main branch and root directory.

The frontend can be deployed by:

1. Pushing index.html, manifest.webmanifest, and sw.js to main.
2. Keeping the GitHub Pages source set to main / root.
3. Waiting for GitHub to build the Pages deployment.

The frontend is available at:

```text
https://marktur.github.io/ready-meals/
```

## Deploying the backend

The repository does not include a backend hosting configuration or workflow.

A compatible deployment such as Render can use:

```text
Build command: pip install -r server/requirements.txt
Start command: uvicorn server.main:app --host 0.0.0.0 --port $PORT
Python entry point: server/main.py
```

Set these backend environment variables:

| Variable | Purpose |
|---|---|
| ALLOWED_ORIGINS | Comma-separated HTTPS frontend origins |
| JINA_API_KEY | Optional Jina search and reader authentication |

After deployment, enter the backend HTTPS address in the frontend under Backend settings.

## Reproduction checklist

To recreate the application:

1. Create a static HTML page containing the full frontend.
2. Store meals in localStorage.
3. Add search and supermarket filters.
4. Add JSON export and import.
5. Add an installable web manifest.
6. Add a service worker for application-shell caching.
7. Create a FastAPI backend.
8. Configure CORS for the frontend origin.
9. Validate Waitrose and Ocado URLs.
10. Retrieve product pages through Jina Reader.
11. Extract the cooking section.
12. Validate product-title and image-alt-text matches.
13. Deploy the frontend through GitHub Pages.
14. Deploy the backend to an HTTPS Python hosting service.
15. Enter the backend HTTPS address in the frontend settings.

## Current limitations

- No automated test suite is included.
- No Docker configuration is included.
- No backend deployment configuration is included.
- There is no explicit project license.
- Search quality depends on external Jina and supermarket pages.
- Meal instructions can become stale unless rechecked.
- The browser backup is the only built-in backup mechanism.
