# Gemini helper

`gemini_api.py` uses the backend's existing `requests` dependency to call the
Gemini REST API. It provides:

- `ask_gemini(prompt)`: send one prompt and return the response text.
- `generate_summary(readmes_text)`: summarize combined repository README text.
- `compare_summaries(summary1, summary2)`: return a project similarity score
  from 0 to 50 and an explanation.

## Use in the Lambda backend

Deploy `gemini_api.py` beside `lambda_function.py`. Configure `GEMINI_API_KEY`
on the Lambda function that will make the request. `GEMINI_MODEL` is optional
and defaults to `gemini-3.5-flash-lite`. Select a model available to your
project that supports the configured LOW thinking level.
The function needs `requests` in its package or an attached layer and outbound
HTTPS access. Each attempt has a 10-second connection timeout and a 60-second
read timeout. Transient HTTP 500/502/503/504 errors are retried twice, with waits
of roughly 1 and 2 seconds plus jitter. Allow for up to three attempts when
setting the Lambda timeout. Other HTTP errors and network timeouts return
immediately without automatic retries.

The profile builder is connected to the Gemini summary helper:

```text
GET /profile/{user} on a cache miss, or an allowed POST refresh
    -> assemble_profile()
    -> query_repos(): GitHub repositories, language sizes, and README text
    -> get_summary(): combine nonempty READMEs with repository labels
    -> generate_summary(): Gemini generates the profile summary
    -> save the summary and language statistics in profiles
    -> return the profile to the frontend
```

The current GitHub query requests `README.md` at the root of each repository's
default HEAD and up to 100 public, owned, non-fork repositories. Missing, null,
or blank README text is skipped. If no README text is available, the helper
returns its explanatory empty message without calling Gemini. If Gemini fails,
the error propagates before the profile is written, so the existing database
record is not replaced with a placeholder or incomplete summary.

Fresh cached profiles return their saved summaries without contacting GitHub
or Gemini. A POST refresh after the one-hour cooldown rebuilds an older profile
using Gemini; profiles also rebuild when their one-day cache expires.

The string interface remains available for other callers:

```python
from gemini_api import generate_summary

# readmes_text is the combined text collected by your GitHub fetching code.
summary = generate_summary(readmes_text)
```

`operations.get_summary(readmes)` also accepts a list of already labeled README
strings and combines them for `generate_summary()`. The Gemini helper itself
does not fetch GitHub content or access RDS.

The summary uses the first 60,000 characters of supplied README text, so it
describes the supplied excerpts rather than guaranteeing coverage of every
repository. This is a character limit, not a token count or quota guarantee.
An empty README string returns an explanatory message without making an API call.
Incomplete or blocked model responses raise `GeminiError` rather than being
stored as a completed summary.

## Compare saved project summaries

`get_comparison()` handles `GET /compare/{user1}/{user2}`. It loads both profiles
through `get_profile()`, reusing profiles cached within one day and rebuilding
missing or stale profiles. It then calls the existing Gemini helper:

```python
from gemini_api import compare_summaries

project_comparison = compare_summaries(profile1["summary"], profile2["summary"])
project_score = project_comparison["project_score"]
explanation = project_comparison["explanation"]
```

The helper requests a structured JSON response, validates the score's type and
0-50 range, and requires a nonempty explanation. Invalid model responses raise
`GeminiError`. Both input summaries must be nonempty text; empty inputs raise
`ValueError` without an API call.

The prompt scores project purposes, domains, and functionality. Programming
language overlap is excluded because the backend scores it separately. The
model's score is a heuristic for comparing the supplied project descriptions.
It is not a measurement of personal compatibility.

`cosine_similarity(languages1, languages2)` compares dictionaries of estimated
lines per language on a 0-1 scale. It aligns entries by language name and treats
absent languages as zero. Proportional language mixes score 1 regardless of total
lines; portfolios with no shared languages score 0. If either dictionary is
empty or contains only zero counts, it returns 0 because language similarity
cannot be established.

The comparison operation scales that result to 0-50 and adds Gemini's project
score. Each component contributes up to 50 points, giving an overall score from
0 to 100:

```python
language_score = cosine_similarity(profile1["languages"], profile2["languages"]) * 50
overall_score = language_score + project_score
```

The route returns `username1`, `username2`, `overall_score`, `language_score`,
`project_score`, and `explanation`. Both component scores use the 0-50 scale;
the frontend displays them out of 50 and the overall score as a percentage.
For example, a cosine similarity of 0.8 and a project score of 40 give a
language score of 40 and an overall score of 80. Comparisons are calculated on
each request and are not stored in the database. Gemini failures propagate as
errors instead of returning placeholder comparison scores.

See Google's [structured output documentation](https://ai.google.dev/gemini-api/docs/structured-output).

## API error responses

`api_utils.error()` preserves the HTTP error status and returns a JSON object
with a `message` field, for example `{"message": "User missing not found"}`.
The frontend reads this field to display the backend's error details. Successful
and failed responses both include `Content-Type: application/json` and the
existing CORS header. The handler's status mappings remain 400 for missing users,
429 for refresh cooldowns, and 500 for other failures.

## Troubleshooting

The helper reports timeouts, network failures, HTTP failures, and invalid
responses with general messages. HTTP failures include the status code.
Invalid or incomplete output is rejected before it can be used as a summary
or comparison, including project scores outside the 0-50 range.

- Missing `GEMINI_API_KEY`: set the variable in the terminal running Python or
  on the deployed Lambda function.
- HTTP 400/401/403: check the key, its restrictions, project permissions, and
  selected model. Some free projects require verification in AI Studio.
- HTTP 404: check model availability for your account and the `GEMINI_MODEL` value.
- HTTP 429: check request and token quotas in AI Studio before retrying.
- HTTP 503: Google's service is temporarily overloaded or unavailable. The
  helper retries twice automatically; if it still fails, wait a few minutes
  before rerunning the command. A 503 alone does not indicate an invalid key.
- Timeout or network failure: check connectivity, the selected model, project
  quota, and service availability. The connection timeout is 10 seconds and the
  read timeout is 60 seconds. A Lambda connected to a VPC also needs an outbound
  route to the public API.

See Google's [API reference](https://ai.google.dev/api/generate-content) and
[rate-limit guide](https://ai.google.dev/gemini-api/docs/rate-limits).
