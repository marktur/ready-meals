MY READY MEALS - ONLINE LOOKUP PROTOTYPE

What is included:
- GitHub Pages frontend (site/index.html, manifest.webmanifest, sw.js)
- Python FastAPI backend (server/main.py and requirements.txt)
- Add or update by product name, optional exact product URL, recheck all, local storage, JSON backup.

IMPORTANT LIMITATIONS:
- This is a prototype. Search relies on a public search engine, which may block requests or return a wrong result.
- The backend extracts the cooking-information section as plain text. It does not invent or infer temperatures.
- Check the source product page and packaging before using instructions.
- Supermarket automated access and their terms must be checked before regular use.
- It is not deployed; a backend host and GitHub Pages setup are required.
- The saved collection is local to each browser and does not sync.

DEPLOY:
1. Publish the files inside site/ to a public GitHub Pages repository root (as in previous instructions).
2. Deploy server/ to a Python web hosting provider supporting FastAPI. Install dependencies from requirements.txt and start with:
   uvicorn main:app --host 0.0.0.0 --port $PORT
3. Set ALLOWED_ORIGINS to your GitHub Pages origin, e.g. https://USERNAME.github.io (no trailing slash).
4. In the web app Setup, enter the backend's HTTPS base URL and Save.
5. Try one meal first; inspect the original page and confirm the extraction.

For local testing on your laptop: install server/requirements.txt and run uvicorn main:app --reload, then serve site/ from an HTTP development server. Set ALLOWED_ORIGINS accordingly. This prototype is not production-hardened.
