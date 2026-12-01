import requests 
import datatier
import json
import datetime
import math
import gemini_api

query = '''
query($login: String!) { 
    user(login: $login) {
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
            nodes {
                name
                readme: object(expression: "HEAD:README.md") { ... on Blob { text }}
                languages(first: 100) {
                    edges {
                        size
                        node {
                            name
                        }
                    }
                }
            }
        }
    }
}
'''

def query_repos(username, token):
    resp = requests.post("https://api.github.com/graphql",
                            json={'query': query, 'variables': {'login': username}},
                            headers={"Authorization": f"Bearer {token}"})

    if resp.status_code != 200:
        raise Exception(f"GH API error: {str(resp.status_code)}")

    gh_user = resp.json().get('data', {}).get('user')
    if not gh_user:
        raise Exception(f"User {username} not found")

    repos = gh_user['repositories']['nodes']
    return repos


def calculate_langs_loc(repos):
    res = {}

    for repo in repos:
        for edge in repo["languages"]["edges"]:
            lang = edge["node"]["name"]
            size = edge["size"]
            res[lang] = res.get(lang, 0) + (size // 35)

    return res


def collect_readmes(repos):
    """Collect nonempty repository READMEs with labels for the summary prompt."""
    readmes = []
    for repo in repos:
        readme = repo.get("readme") or {}
        text = readme.get("text")
        if isinstance(text, str) and text.strip():
            readmes.append(f"Repository: {repo['name']}\nREADME:\n{text}")
    return readmes


def get_profile(dbConn, username, token):
    query = """
    SELECT * FROM profiles WHERE username = %s AND created_at >= (UTC_TIMESTAMP() - INTERVAL 1 DAY);
    """
    row = datatier.retrieve_one_row(dbConn, query, [username])

    # if a row exists within last hour return the "cached" profile
    if row:

        return {
            "username": row[0],
            "created_at": row[1].isoformat(),
            "summary": row[2],
            "languages": json.loads(row[3]), # retrieve as string, convert to json dict
        }

    # else we gotta assemble it 
    return assemble_profile(dbConn, username, token)

def post_profile(dbConn, username, token):
    query = """
    SELECT * FROM profiles WHERE username = %s AND created_at >= (UTC_TIMESTAMP() - INTERVAL 1 HOUR);
    """
    row = datatier.retrieve_one_row(dbConn, query, [username])

    if row:
        raise Exception("cooldown!!")

    # no row calculated within the last hour, good to assemble
    
    profile = assemble_profile(dbConn, username, token)
    return profile


def assemble_profile(dbConn, username, token):
    repos = query_repos(username, token)
    langs_loc = calculate_langs_loc(repos)

    summary = get_summary(collect_readmes(repos))

    row = datatier.retrieve_one_row(dbConn, "SELECT COUNT(*) FROM profiles WHERE username = %s", [username])

    

    if row[0] > 0:
        update_query = """
        UPDATE profiles SET created_at = UTC_TIMESTAMP(), summary = %s, languages = %s WHERE username = %s;
        """
        datatier.perform_action(dbConn, update_query, [summary, json.dumps(langs_loc), username]) # store json dict as a string in the db
    else:
        # new insert 
        insert_query = """
        INSERT INTO profiles (username, created_at, summary, languages) VALUES (%s, UTC_TIMESTAMP(), %s, %s);
        """
        datatier.perform_action(dbConn, insert_query, [username, summary, json.dumps(langs_loc)]) # store json dict as a string in the db


    return {
        "username": username,
        "created_at": datetime.datetime.utcnow().isoformat(),
        "summary": summary,
        "languages": langs_loc,
    }


def get_summary(readmes):
    """Turn a list of labeled README strings into one Gemini profile summary."""
    return gemini_api.generate_summary("\n\n".join(readmes))


def cosine_similarity(languages1, languages2):
    """Compare language-to-LOC maps on a 0-1 scale; missing data scores zero."""
    magnitude1 = math.sqrt(sum(lines ** 2 for lines in languages1.values()))
    magnitude2 = math.sqrt(sum(lines ** 2 for lines in languages2.values()))
    if magnitude1 == 0 or magnitude2 == 0:
        return 0.0

    dot_product = sum(
        lines * languages2.get(language, 0)
        for language, lines in languages1.items()
    )
    # Clamp floating-point rounding at the limits of the nonnegative LOC scale.
    return max(0.0, min(1.0, dot_product / (magnitude1 * magnitude2)))


def get_comparison(dbConn, username1, username2, token):
    """Load cached or rebuilt profiles and combine two 0-50 similarity scores."""
    profile1 = get_profile(dbConn, username1, token)
    profile2 = get_profile(dbConn, username2, token)

    language_score = cosine_similarity(profile1["languages"], profile2["languages"]) * 50
    project_comparison = gemini_api.compare_summaries(profile1["summary"], profile2["summary"])
    project_score = project_comparison["project_score"]

    return {
        "username1": username1,
        "username2": username2,
        "language_score": language_score,
        "project_score": project_score,
        "overall_score": language_score + project_score,
        "explanation": project_comparison["explanation"],
    }
