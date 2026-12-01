import requests 

query = '''
query($login: String!) { 
    user(login: $login) {
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
            nodes {
                name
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