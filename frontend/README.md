# Frontend

A basic static page using HTML, CSS, and JavaScript. No npm packages or build step.

## Run locally

From the repository root:

```powershell
python -m http.server 8000 --directory frontend
```

Open http://localhost:8000. To enable real requests, set `apiBaseUrl` in
`frontend/config.js` to the deployed API Gateway base URL, including the stage
if applicable. Without that URL, the normal page shows a configuration message
when you request a profile.

API Gateway must allow the frontend's origin (for local development,
`http://localhost:8000`) and the `GET` and `POST` methods through CORS.
Keep GitHub tokens, Gemini API keys, and database credentials on the backend.

## API contract

The frontend calls these planned routes:

| Action | Method | Path |
| --- | --- | --- |
| Load a profile | GET | `/profile/{username}` |
| Force refresh | POST | `/profile/{username}` |
| Compare profiles | GET | `/compare/{username}/{friend}` |

Both profile routes should return this JSON object as the HTTP response body:

```json
{
  "username": "octocat",
  "created_at": "2026-11-30T18:00:00Z",
  "summary": "Works on web applications and developer tools.",
  "languages": [
    { "Name": "Python", "Lines": 1000 },
    { "Name": "JavaScript", "Lines": 500 }
  ]
}
```

The language list also accepts lowercase `name`/`lines` keys, a language map
such as `{"Python": 1000, "JavaScript": 500}`, or a JSON string containing
either structure (for a database JSON column). Line estimates should be
nonnegative numbers. Percentages are calculated in the browser from these
values. An empty language list or map displays an empty state.

Comparison responses should use these keys. **Language and project scores each
range from 0 to 50; the overall score is their sum, from 0 to 100.** The page
shows each component out of 50 and the overall score as a percentage.

```json
{
  "overall_score": 75,
  "language_score": 40,
  "project_score": 35,
  "explanation": "Both users work with Python and build similar developer tools."
}
```

The backend owns caching, refresh cooldown enforcement, and score calculations.
Lambda errors return a non-2xx HTTP status with `{"message": "Explanation"}`
and `Content-Type: application/json`. The frontend displays the message,
including any refresh cooldown response. It also accepts an `error` string field.

The Lambda implements profile lookup and refresh, including README summary
generation. Its comparison route returns the fields above, combining language
cosine similarity with Gemini's comparison of the two saved project summaries.
The API must be deployed and `apiBaseUrl` configured before the page can use it.

## Static hosting

Upload `index.html`, `styles.css`, `config.js`, and `app.js` together to your
static host (for example, S3 with CloudFront). Use `index.html` as the index
document and update API Gateway's allowed origin for the hosted URL.
